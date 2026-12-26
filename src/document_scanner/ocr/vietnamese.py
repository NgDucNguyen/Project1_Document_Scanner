"""RapidOCR tìm dòng; Tesseract tiếng Việt đọc crop màu đã nắn từng dòng."""
from pathlib import Path
import hashlib
import tempfile
import unicodedata

import cv2
import numpy as np

try:
    from .recognize import recognize_image
except ImportError:
    from recognize import recognize_image

ROOT = Path(__file__).resolve().parents[3]
BASE_MODEL_DIR = ROOT / "models/tesseract_vi"
BASE_MODEL_SHA256 = "b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45"
MODEL_DIR = ROOT / "models/tesseract_vi_finetuned"
MODEL_SHA256 = "ca9d2fab17876312165ea399eb280033adadbd1e11611d3694483a0ac135ac2f"


def check_base_model():
    """Giữ mốc gốc cố định cho huấn luyện/đối chứng, không khởi đầu từ bản fine-tune."""
    path = BASE_MODEL_DIR / "vie.traineddata"
    if not path.is_file():
        raise FileNotFoundError("Thiếu mô hình gốc: " + str(path))
    if hashlib.sha256(path.read_bytes()).hexdigest() != BASE_MODEL_SHA256:
        raise ValueError("Hash mô hình gốc tiếng Việt không khớp.")
    return path


def check_model(model_dir=None):
    path = (MODEL_DIR if model_dir is None else Path(model_dir)) / "vie.traineddata"
    if not path.is_file():
        raise FileNotFoundError("Thiếu mô hình tiếng Việt: " + str(path) + "; xem README.")
    if model_dir is None and hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
        raise ValueError("Hash mô hình tiếng Việt không khớp bản đã thử; xem README để khôi phục.")
    return path


def crop_text_line(image, polygon):
    """Nắn theo bốn điểm dòng, tránh cắt hộp ngang lấy lẫn dòng bên cạnh."""
    points = np.asarray(polygon, np.float32)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError("Khung dòng tiếng Việt không hợp lệ.")
    width = round(max(np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[3])))
    height = round(max(np.linalg.norm(points[3] - points[0]), np.linalg.norm(points[2] - points[1])))
    if min(width, height) < 2 or abs(cv2.contourArea(points)) < 4:
        raise ValueError("Khung dòng quá nhỏ để đọc.")
    target = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    matrix = cv2.getPerspectiveTransform(points, target)
    crop = cv2.warpPerspective(image, matrix, (width, height),
                               flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    if height > width * 1.5:
        crop = np.rot90(crop).copy()
    # Viền trắng giúp đọc dòng đơn; không nhị phân hóa hoặc làm mòn dấu.
    return cv2.copyMakeBorder(crop, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=(255, 255, 255))


def prepare_line_border(crop, page_gray=None, threshold=180):
    """Nền xám không thêm khung trắng tương phản mạnh; không đổi pixel lõi."""
    core = crop[12:-12, 12:-12]
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    perimeter = np.concatenate((gray[0], gray[-1], gray[:, 0], gray[:, -1]))
    background = float(np.median(perimeter))
    # Quy tắc theo ảnh, không chọn bằng nhãn hoặc confidence của OCR.
    # Chỉ đổi với cả trang và dòng có nền tối; trang sáng giữ cách đọc cũ.
    remove = background < threshold and (page_gray is None or page_gray < threshold)
    return (core.copy() if remove else crop), {
        'method': 'no_border_gray_background' if remove else 'white_border',
        'pixels': 0 if remove else 12,
        'edge_median_gray': background,
        'page_median_gray': page_gray,
        'dark_background_threshold': threshold,
    }


def normalize_heading_crop(crop, border=12, ink_height=32):
    """Chuẩn hóa chiều cao nét chữ; ảnh OCR vẫn màu, không xuất ảnh nhị phân."""
    core = crop[border:-border, border:-border] if border else crop
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros(count, np.uint8)
    for index, (_, _, width, height, area) in enumerate(stats[1:], 1):
        if area >= 2 and not (width > .8 * core.shape[1] and height <= 2):
            keep[index] = 1
    rows, _ = np.nonzero(keep[labels])
    if not len(rows):
        return None
    # Giữ chấm/dấu rời; không lấy biên chỉ từ các hàng có nhiều nét.
    core = core[max(0, rows.min() - 2):min(len(core), rows.max() + 3)]
    scale = ink_height / len(core)
    if core.shape[1] * scale > 8192:
        return None
    core = cv2.resize(core, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return cv2.copyMakeBorder(core, border, border, border, border, cv2.BORDER_CONSTANT, value=(255, 255, 255)) if border else core


def same_base_letters(first, second):
    """Chỉ cho khác dấu thanh/dấu nguyên âm; giữ chữ cái, số, hoa/thường, dấu câu."""
    def strip_marks(text):
        decomposed = unicodedata.normalize("NFD", text)
        return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())
    return strip_marks(first) == strip_marks(second)


def recognize_vietnamese_lines(image_path, lines, model_dir=None):
    check_model(model_dir)
    directory = MODEL_DIR if model_dir is None else Path(model_dir)
    image = cv2.imdecode(np.fromfile(image_path, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Không đọc được ảnh đầu vào tiếng Việt.")
    page_gray = float(np.median(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)))
    recognized = []
    with tempfile.TemporaryDirectory(prefix="ocr_vie_") as temporary:
        path = Path(temporary) / "line.png"
        for line in lines:
            crop = crop_text_line(image, line["polygon"])
            crop, border_info = prepare_line_border(crop, page_gray=page_gray)
            cv2.imencode(".png", crop)[1].tofile(path)
            details = recognize_image(path, "vie", psm=7, tessdata_dir=directory, return_details=True)
            psm = 7
            # Chỉ thử raw-line khi dòng đơn trả rỗng; không chọn theo nhãn/confidence.
            if not details["text"].strip():
                details = recognize_image(path, "vie", psm=13, tessdata_dir=directory, return_details=True)
                psm = 13
            preparation = {"method": "original_color_line", "heading_retry": False,
                           "line_border": border_info}
            text = details["text"].strip()
            confidence = details["mean_word_confidence"]
            # Chỉ thử lại dòng chữ hoa có điểm thấp; không tăng gấp đôi OCR cả trang.
            if psm == 7 and text.isupper() and confidence is not None and confidence < 90:
                alternate = normalize_heading_crop(crop, border=border_info['pixels'])
                if alternate is not None:
                    cv2.imencode(".png", alternate)[1].tofile(path)
                    candidate = recognize_image(path, "vie", psm=7, tessdata_dir=directory, return_details=True)
                    score = candidate["mean_word_confidence"]
                    preparation.update(heading_retry=True, original_confidence=confidence,
                                       alternative_confidence=score)
                    # Không dùng từ điển/nhãn để thay từ, không nhận kết quả mất chữ.
                    if (candidate["text"].strip() and score is not None
                            and score >= confidence + 5
                            and same_base_letters(text, candidate["text"])):
                        details = candidate
                        preparation["method"] = "heading_ink_height_32"
            result = dict(line)
            result["rapidocr_text_before_vie"] = line["text"]
            result["rapidocr_confidence_before_vie"] = line["confidence"]
            result["text"] = unicodedata.normalize("NFC", details["text"].strip())
            score = details["mean_word_confidence"]
            result["confidence"] = max(0, score / 100) if score is not None else 0.0
            result["recognizer"] = "tesseract_vie_finetuned" if model_dir is None else "tesseract_vie_custom"
            result["recognition_psm"] = psm
            result["recognition_preparation"] = preparation
            recognized.append(result)
    return recognized
