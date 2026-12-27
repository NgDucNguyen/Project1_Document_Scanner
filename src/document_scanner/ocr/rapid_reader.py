"""Bộ đọc PP-OCR qua RapidOCR, chạy riêng để không đổi venv chính."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[3]
_active_worker = ContextVar('rapidocr_worker', default=None)


@contextmanager
def use_worker(worker):
    """Chỉ UI chủ động dùng worker giữ model; CLI vẫn chạy riêng như cũ."""
    token = _active_worker.set(worker)
    try:
        yield
    finally:
        _active_worker.reset(token)


def runtime_python():
    interpreter = Path(sys.executable) if importlib.util.find_spec('rapidocr') else ROOT / 'artifacts/ocr/runtime/Scripts/python.exe'
    if not interpreter.is_file():
        raise FileNotFoundError('Chưa cài môi trường RapidOCR; xem README, mục thử OCR học sâu.')
    return interpreter


def recognize_rapidocr(image_path, use_cls=True, language="eng", vie_model_dir=None):
    if language not in ("eng", "vie"):
        raise ValueError("Nhánh RapidOCR hỗ trợ cấu hình eng hoặc vie.")
    if vie_model_dir is not None and language != "vie":
        raise ValueError("Mô hình dòng Việt chỉ dùng với language=vie.")
    if language == "vie":
        try:
            from .vietnamese import check_model
        except ImportError:
            from vietnamese import check_model
        check_model(vie_model_dir)
    worker = _active_worker.get()
    if worker is not None:
        return worker.recognize(image_path, use_cls, language, vie_model_dir)
    interpreter = runtime_python()
    with tempfile.TemporaryDirectory(prefix="rapid_reader_") as temporary:
        output = Path(temporary) / "result.json"
        command = [str(interpreter), "-X", "utf8", str(Path(__file__)),
                   "--worker", str(Path(image_path).resolve()), str(output)]
        if not use_cls:
            command.append("--no-cls")
        if language == "vie":
            command += ["--lang", "vie"]
        if vie_model_dir is not None:
            command += ["--vie-tessdata-dir", str(Path(vie_model_dir).resolve())]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=240 if language == "vie" else 120,
                                env=dict(os.environ, OMP_NUM_THREADS="1", OMP_THREAD_LIMIT="1"))
        if result.returncode:
            raise RuntimeError("RapidOCR không chạy được:\n" + result.stderr[-3000:])
        return json.loads(output.read_text(encoding="utf-8"))


def rapid_text_anchors(image, language=None, tessdata_dir=None):
    """Khung dòng dùng làm bằng chứng crop, không giả thành hộp từ OCR."""
    import cv2
    with tempfile.TemporaryDirectory(prefix="rapid_anchors_") as temporary:
        path = Path(temporary) / "input.png"
        cv2.imencode(".png", image)[1].tofile(str(path))
        result = recognize_rapidocr(path, use_cls=False)
    import math
    return [{"text": line["text"], "box": [max(0, math.floor(line["box"][0])),
              max(0, math.floor(line["box"][1])), min(image.shape[1], math.ceil(line["box"][2])),
              min(image.shape[0], math.ceil(line["box"][3]))], "polygon": line["polygon"],
             "confidence": line["confidence"] * 100} for line in result["lines"]]


@lru_cache(maxsize=1)
def load_engine():
    import rapidocr
    from rapidocr import RapidOCR
    model_dir = Path(rapidocr.__file__).parent / "models"
    models = {"Det": "PP-OCRv6_det_small.onnx", "Rec": "PP-OCRv6_rec_small.onnx",
              "Cls": "ch_ppocr_mobile_v2.0_cls_mobile.onnx"}
    params = {"EngineConfig.onnxruntime.intra_op_num_threads": 1,
              "EngineConfig.onnxruntime.inter_op_num_threads": 1, "Global.log_level": "warning",
              "Global.text_score": 0.0}
    for module, name in models.items():
        path = model_dir / name
        if not path.is_file():
            raise FileNotFoundError("Thiếu mô hình thử đã chốt: " + str(path))
        params[module + ".model_path"] = str(path)
    return RapidOCR(params=params), model_dir, models


def run_worker(image_path, output, use_cls=True, language="eng", vie_model_dir=None):
    import importlib.metadata
    import numpy as np
    engine, model_dir, models = load_engine()
    # Worker dùng chung ghi nhớ tùy chọn. Bật lại bộ đọc cho ảnh Anh và bước tìm hướng.
    detect_only = language == "vie"
    result = engine(image_path, use_cls=use_cls and not detect_only, use_rec=not detect_only)
    lines = []
    if result.boxes is not None:
        for index, polygon in enumerate(result.boxes):
            polygon = np.asarray(polygon)
            lines.append({"text": None if detect_only else result.txts[index],
                          "confidence": None if detect_only else float(result.scores[index]),
                          "line_id": index,
                          "polygon": polygon.tolist(),
                          "box": [float(polygon[:, 0].min()), float(polygon[:, 1].min()),
                                  float(polygon[:, 0].max()), float(polygon[:, 1].max())]})
    if language == "vie":
        from vietnamese import recognize_vietnamese_lines
        upper = ROOT / "artifacts/ocr/vie_finetune/targeted_20261227/model"
        if vie_model_dir is None and (upper / "vie.traineddata").is_file():
            os.environ.setdefault("OCR_VIE_UPPERCASE_DIR", str(upper))
        lines = recognize_vietnamese_lines(image_path, lines, model_dir=vie_model_dir)
        models = {"Det": models["Det"]}
    warnings = [] if lines else ["ocr_empty"]
    if any(line["confidence"] < .8 for line in lines):
        warnings.append("ocr_low_confidence_lines_review")
    if language == "vie" and any(not line["text"] for line in lines):
        warnings.append("vietnamese_empty_lines_review")
    details = {"text": "\n".join(line["text"] for line in lines), "lines": lines, "words": [],
               "engine": "rapidocr", "engine_version": importlib.metadata.version("rapidocr"),
               "models": {name: hashlib.sha256((model_dir / name).read_bytes()).hexdigest() for name in models.values()},
               "word_count": sum(len(line["text"].split()) for line in lines),
               "word_count_note": "Đếm theo khoảng trắng trong TXT; mô hình trả khung dòng, không trả khung từng từ.",
               "mean_word_confidence": None, "low_confidence_word_count": None,
               "warnings": warnings, "confidence_note": "Điểm ở cấp dòng, không phải độ chính xác hay điểm từng từ.",
               "coordinate_space": "Ảnh đầu vào OCR.",
               "reading_order": "Giữ thứ tự dòng của RapidOCR; chưa khôi phục bố cục bảng/nhiều cột."}
    details["language"] = language
    if language == "vie":
        from vietnamese import check_model
        from recognize import TESSERACT_PATH
        model = check_model(vie_model_dir)
        details["models"]["vie.traineddata"] = hashlib.sha256(model.read_bytes()).hexdigest()
        details["engine"] = "rapidocr_detection_tesseract_vie"
        details["recognizer"] = ("tesseract_vie_finetuned_psm7_empty_to13" if vie_model_dir is None
                                 else "tesseract_vie_custom_psm7_empty_to13")
        details["recognizer_model_role"] = "default_finetuned" if vie_model_dir is None else "explicit_override"
        reviews = [line["recognition_preparation"]["uppercase_review"] for line in lines
                   if "uppercase_review" in line.get("recognition_preparation", {})]
        if reviews:
            details["models"]["vie_uppercase.traineddata"] = reviews[0]["sha256"]
            details["recognizer_model_role"] = "finetuned_with_uppercase_review"
            details["uppercase_review"] = {"checked": len(reviews),
                                           "accepted": sum(r["accepted"] for r in reviews)}
        details["recognizer_model_directory"] = str(model.parent.resolve())
        details["line_recognition_policy"] = (
            "PSM7; PSM13 chỉ khi rỗng. Dòng chữ hoa có điểm <90 được thử chuẩn hóa nét cao 32 px; "
            "chỉ nhận khi giữ nguyên chữ cái/số/dấu câu và điểm tăng ít nhất 5. Không dùng nhãn/ngữ cảnh.")
        details["tesseract_version"] = subprocess.run([str(TESSERACT_PATH), "--version"], capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=15).stdout.splitlines()[0]
        details["confidence_note"] = "Điểm từ Tesseract gộp theo dòng, không phải độ chính xác; không so trực tiếp với điểm RapidOCR tiếng Anh."
        details["input_policy"] = ("Cắt/nắn từng polygon dòng màu; giữ viền trắng 12 px khi nền mép sáng, "
                                   "bỏ viền khi cả trung vị mức xám trang và mép dòng <180. Không tự thêm dấu hoặc sửa chính tả.")
        if vie_model_dir is None:
            preparations = [line["recognition_preparation"] for line in lines]
            details["adaptive_ocr"] = {
                "backend": preparations[0]["backend"] if preparations else None,
                "illumination_lines": sum("illumination" in p for p in preparations),
                "recovered_lines": sum(line.get("detection") == "horizontal_projection" for line in lines),
                "extra_variants": sum(p["attempts"] - 1 for p in preparations),
                "word_changes": sum(len(p["word_changes"]) for p in preparations),
            }
            details["input_policy"] = (
                "Kiểm tra khe giữa hai dòng dài bằng phép chiếu ngang. Bù bóng cục bộ trên dòng tối "
                "hoặc có độ sáng nền không đều. Khi P90 - P5 < 125, kéo giãn tương phản và thêm viền trắng. "
                "Khi cần đọc lại, thử chiều cao thân chữ 24 px rồi 20 hoặc 32 px.")
            details["line_recognition_policy"] += (
                " Adaptive OCR dừng khi điểm dòng >=93 và từng từ >=80, hoặc dòng đã kéo giãn viết hoa. "
                "Dừng sớm nếu lượt hai trùng chữ và đạt >=90. Đối chiếu từ dưới 90 giữa các lượt.")
            details["confidence_note"] = "Điểm dòng được chọn trước khi đối chiếu từ và sửa dấu theo ngữ cảnh."
    Path(output).write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")


def serve():
    """Một yêu cầu mỗi lần; stdout chỉ dành cho phản hồi JSON của worker."""
    from contextlib import redirect_stdout
    import traceback
    for request in sys.stdin:
        try:
            args = json.loads(request)
            with redirect_stdout(sys.stderr):
                run_worker(**args)
            response = {'ok': True, 'pid': os.getpid()}
        except Exception:
            response = {'ok': False, 'error': traceback.format_exc()[-3000:]}
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Worker nội bộ; dùng pipeline.py để chạy tài liệu.")
    parser.add_argument("--worker", nargs=2, metavar=("IMAGE", "OUTPUT"))
    parser.add_argument('--serve', action='store_true')
    parser.add_argument("--no-cls", action="store_true")
    parser.add_argument("--lang", choices=["eng", "vie"], default="eng")
    parser.add_argument("--vie-tessdata-dir")
    args = parser.parse_args()
    if args.serve:
        serve()
    elif args.worker:
        run_worker(*args.worker, use_cls=not args.no_cls, language=args.lang, vie_model_dir=args.vie_tessdata_dir)
    else:
        parser.error('Cần --worker hoặc --serve.')
