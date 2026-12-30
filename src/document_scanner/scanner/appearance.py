"""Kiểm tra chất lượng ảnh màu và ước lượng mặt nạ giấy cho crop."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs/scan.json"
SETTINGS = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def resize_for_analysis(image, max_size):
    scale = min(1.0, max_size / max(image.shape[:2]))
    return cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image


def paper_mask(image):
    """Ước lượng vùng giấy sáng; không phải phân đoạn tài liệu bằng học sâu."""
    lightness = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)[:, :, 0]
    # Closing lấp nét chữ tối để không coi chữ là nền cần xóa.
    background = cv2.morphologyEx(lightness, cv2.MORPH_CLOSE,
                                 cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    threshold, _ = cv2.threshold(background, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Otsu có thể chia đôi một tờ giấy hơi loang sáng. Chừa khoảng sáng
    # so với vùng giấy sáng nhất để giữ cả phần giấy trong bóng nhẹ.
    cutoff = max(120, min(threshold, float(np.percentile(background, 85)) - 45))
    mask = np.where(background >= cutoff, 255, 0).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if len(stats) <= 1:
        return np.zeros_like(mask)
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mask = np.where(labels == largest, 255, 0).astype(np.uint8)
    # Chừa thêm ít pixel quanh mép, hạn chế làm mất nét sát biên giấy.
    return cv2.dilate(mask, np.ones((3, 3), np.uint8))


def assess_document(image):
    """Từ chối một số ca rõ ràng; các ngưỡng là heuristic, chưa được hiệu chuẩn."""
    config = SETTINGS["quality"]
    reasons, warnings = [], []
    height, width = image.shape[:2]
    small = resize_for_analysis(image, config["analysis_size"])
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    mask = paper_mask(small)
    paper_pixels = int(np.count_nonzero(mask))
    fraction = paper_pixels / mask.size
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT,
                               cv2.getStructuringElement(cv2.MORPH_RECT, (25, 9)))
    threshold, strokes = cv2.threshold(blackhat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    strokes[blackhat < max(6, threshold)] = 0
    strokes = cv2.bitwise_and(strokes, mask)
    _, _, stats, _ = cv2.connectedComponentsWithStats(strokes)
    count, ink_pixels = 0, 0
    for _, _, w, h, area in stats[1:]:
        if 2 <= h <= 80 and 1 <= w <= 200 and 3 <= area <= 3000 and area / (w * h) < .95:
            count += 1
            ink_pixels += int(area)
    ink_fraction = ink_pixels / max(paper_pixels, 1)
    focus = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if min(height, width) < config["min_output_side"]:
        reasons.append("document_too_small")
    if fraction < config["min_paper_fraction"]:
        reasons.append("insufficient_light_paper")
    if count < config["min_text_components"] or ink_fraction < config["min_ink_fraction"]:
        reasons.append("insufficient_text_evidence")
    if ink_fraction > config["max_ink_fraction"]:
        reasons.append("excessive_texture")
    if focus < config["min_focus"]:
        reasons.append("severely_blurred_or_low_detail")
    elif focus < config["review_focus"]:
        warnings.append("low_sharpness_review")
    return {"accepted": not reasons, "reasons": reasons, "warnings": warnings,
            "metrics": {"width": width, "height": height, "paper_fraction": round(fraction, 4),
                        "text_components": count, "ink_fraction": round(ink_fraction, 5),
                        "focus_score": round(focus, 3)},
            "policy": "light_paper_with_text_heuristic_v1"}


def balance_grid(image):
    """Ước lượng nền giấy, chỉ nâng sáng vùng tối trên bản dùng cho OCR."""
    height, width = image.shape[:2]
    small = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (400, 480),
                       interpolation=cv2.INTER_AREA)
    # P85 giảm ảnh hưởng của nét chữ tối trong mỗi ô.
    grid = np.percentile(small.reshape(12, 40, 10, 40), 85, axis=(1, 3))
    low, high = np.percentile(grid, [5, 95])
    gap = round(float(high - low), 2)
    target = float(np.median(grid))
    info = dict(gap=gap, threshold=60, target=target, applied=gap >= 60)
    if not info["applied"]:
        return image, info

    background = cv2.resize(grid.astype(np.float32), (width, height), interpolation=cv2.INTER_LINEAR)
    result = np.empty_like(image)
    # Xử lý từng dải để giới hạn bộ nhớ tạm khi ảnh điện thoại lớn.
    for start in range(0, height, 128):
        rows = slice(start, start + 128)
        bg = background[rows]
        gain = np.clip(target / np.maximum(bg, 1), 1, 1.8)
        weight = np.clip((target - bg.astype(float)) / 20, 0, 1)
        factor = (1 + (gain - 1) * weight).astype(np.float32)
        result[rows] = np.clip(image[rows] * factor[:, :, None] + .5, 0, 255)
    info["pixel_sha256"] = hashlib.sha256(result).hexdigest()
    return result, info
