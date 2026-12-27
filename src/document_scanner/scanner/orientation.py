"""Chọn hướng đọc 0/90/180/270 độ, không ép mọi trang thành khổ dọc."""
import cv2
import numpy as np
from time import perf_counter

from .content_scan import find_text_words


def rotate_quarter_turn(image, turns):
    """Xoay ngược chiều kim đồng hồ; trả cả phép đổi tọa độ pixel."""
    height, width = image.shape[:2]
    matrices = [np.eye(3),
                np.array([[0, 1, 0], [-1, 0, width - 1], [0, 0, 1]]),
                np.array([[-1, 0, width - 1], [0, -1, height - 1], [0, 0, 1]]),
                np.array([[0, -1, height - 1], [1, 0, 0], [0, 0, 1]])]
    return np.rot90(image, turns).copy(), matrices[turns].astype(float)


def score_orientations(analysis, reader):
    candidates = []
    for turns in range(4):
        words = reader(np.rot90(analysis, turns).copy(), "eng")
        score = 0
        for word in words:
            left, top, right, bottom = word.get("box", [0, 0, 1, 1])
            if word["confidence"] < 60 or right - left < bottom - top:
                continue
            letters = sum(c.isalpha() for c in word["text"])
            if letters >= 2:
                score += letters
        candidates.append({"rotation_ccw": turns * 90, "score": score})
    return candidates


def orient_for_reading(image, text_reader=None):
    details = {"applied": False, "rotation_ccw": 0, "method": "four_way_text_evidence",
               "note": "Điểm chữ chỉ hỗ trợ chọn hướng, không phải độ chính xác OCR."}
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if min(gray.shape) < 96 or float(gray.std()) < 5:
        details["status"] = "insufficient_detail"
        return image, np.eye(3), details
    started = perf_counter()
    candidates = []
    try:
        # Chỉ dùng vùng giữa để đo hướng. Detector và phép nắn luôn dùng ảnh gốc.
        if text_reader is not None and min(gray.shape) >= 600:
            scale = min(1., 1300 / max(gray.shape))
            small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
            h, w = small.shape[:2]
            center = small[h//4:3*h//4, w//4:3*w//4]
            if cv2.cvtColor(center, cv2.COLOR_BGR2GRAY).std() >= 10:
                trial = score_orientations(center, text_reader)
                first, second = sorted((c["score"] for c in trial), reverse=True)[:2]
                if first >= max(100, 2.5 * second):
                    candidates = trial
                else:
                    details["center_candidates"] = trial
        details["analysis_region"] = "center" if candidates else "full"
        if not candidates:
            scale = min(1., 1800 / max(gray.shape))
            analysis = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
            candidates = score_orientations(analysis, text_reader or find_text_words)
    except (FileNotFoundError, RuntimeError) as error:
        details.update(status="unavailable", error=str(error))
        return image, np.eye(3), details
    details["seconds"] = round(perf_counter() - started, 3)
    ranked = sorted(candidates, key=lambda item: item["score"], reverse=True)
    details["candidates"] = candidates
    if text_reader is not None:
        details["anchor_source"] = "configured_ocr_text_reader"
    best, runner_up = ranked[:2]
    # Không xoay theo vài chữ ngẫu nhiên hoặc khi hai hướng gần bằng nhau.
    if best["score"] < 40 or best["score"] < max(1.8 * runner_up["score"], runner_up["score"] + 25):
        details["status"] = "uncertain"
        return image, np.eye(3), details
    turns = best["rotation_ccw"] // 90
    details.update(applied=turns != 0, rotation_ccw=turns * 90, status="selected")
    rotated, matrix = rotate_quarter_turn(image, turns)
    return rotated, matrix, details
