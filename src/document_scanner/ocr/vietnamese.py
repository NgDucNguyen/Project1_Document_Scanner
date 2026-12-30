"""RapidOCR tìm dòng; Tesseract tiếng Việt đọc crop màu đã nắn từng dòng."""
from pathlib import Path
import hashlib
import json
import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from difflib import SequenceMatcher
from queue import SimpleQueue
from functools import lru_cache
import tempfile
import unicodedata

import cv2
import numpy as np

try:
    from .recognize import recognize_image, tesseract_library, memory_line_reader
    from .metrics import edit_distance
except ImportError:
    from recognize import recognize_image, tesseract_library, memory_line_reader
    from metrics import edit_distance

ROOT = Path(__file__).resolve().parents[3]
NGRAM_PATH = ROOT / "models/vie_ngram.json"
WORD = re.compile(r"\b[^\W\d_]+\b")


def context_tokens(text):
    """Giữ vị trí ký tự, không ghép qua dấu câu, mã số hoặc xuống dòng."""
    group = []
    for match in WORD.finditer(text):
        if group:
            gap = text[group[-1].end():match.start()]
            if not gap or gap.strip(" \t"):
                yield group
                group = []
        group.append(match)
    if group:
        yield group


def accent_key(word):
    return "".join(c for c in unicodedata.normalize("NFD", word.lower())
                   if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def load_ngram(path, modified):
    data = path.read_bytes()
    model = json.loads(data)
    model["sha256"] = hashlib.sha256(data).hexdigest()
    left, right = Counter(), Counter()
    for gram, count in model["counts"].items():
        if gram.count(" ") == 1:
            a, b = gram.split()
            left[a] += count
            right[b] += count
    # Hệ số Ochiai giảm ảnh hưởng của từ phổ biến đi với nhiều từ khác.
    model["association"] = {
        gram: count / (left[gram.split()[0]] * right[gram.split()[1]]) ** .5
        for gram, count in model["counts"].items() if gram.count(" ") == 1
    }
    return model


def suggest_accents(text, model, minimum=3, ratio=5, association=.18):
    """So sánh các cụm có cùng ngữ cảnh. Không dùng gợi ý trước làm bằng chứng."""
    counts = model["counts"]
    suggestions = []
    for group in context_tokens(text):
        words = [m.group().lower() for m in group]
        for i, match in enumerate(group):
            original = match.group()
            if not original.islower() or len(original) < 2:
                continue
            left = text[max(0, match.start()-1):match.start()]
            right = text[match.end():match.end()+1]
            if left in ("@", "/", "-", ".") or right in ("@", "/", "-"):
                continue
            if right == "." and text[match.end()+1:match.end()+2].isalnum():
                continue
            choices = model["variants"].get(accent_key(original), [])
            candidates = [word for word in choices if len(word) == len(original)
                          and sum(a != b for a, b in zip(original, word)) == 1]
            if not candidates:
                continue
            windows = [(start, start+n) for n in (3, 2)
                       for start in range(max(0, i-n+1), min(i+1, len(words)-n+1))]
            evidence = []
            for candidate in [original, *candidates]:
                grams = [" ".join(words[a:i]+[candidate]+words[i+1:b]) for a,b in windows]
                hits = [counts.get(g, 0) for g in grams]
                score = sum(min(h, 50) * (3 if g.count(" ") == 2 else 1)
                            for g,h in zip(grams, hits))
                evidence.append((score, candidate, [(g,h) for g,h in zip(grams,hits) if h]))
            evidence.sort(reverse=True)
            score, best, hits = evidence[0]
            runner_up = evidence[1][0]
            if best == original or score < ratio * (runner_up + 1):
                continue
            strength = max((model["association"].get(g, 0) for g,n in hits if n >= minimum), default=0)
            if not hits or strength < association or max(n for _,n in hits) < minimum:
                continue
            suggestions.append(dict(start=match.start(), end=match.end(), original=original,
                                    proposed=best, score=score, runner_up=runner_up,
                                    association=strength, evidence=hits))
    return suggestions


def suggest_quantity_digits(text):
    """Chỉ xét cặp ] → 1 trong mẫu mua hàng lặp trên cùng trang."""
    if "+]" not in text:
        return []
    # Không suy đoán số trong ngoặc, mã hàng hoặc biểu thức khác.
    pattern = r"\bmua[ \t]+[0-9]{1,3}\+([0-9]{1,2}|\])(?=[,;.]?(?:\s|$))"
    valid, suspects = [], []
    depth = 0
    for m in re.finditer(r"\[|\]|" + pattern, text, re.IGNORECASE):
        if m[0] == "[":
            depth += 1
        elif depth:
            if m[0].endswith("]"):
                depth -= 1
        elif m[1] == "]":
            suspects.append(m)
        elif m[1]:
            valid.append(m[1])
    if len(valid) < 3 or "1" not in valid or len(suspects) < 2:
        return []
    return [dict(start=m.start(1), end=m.end(1), original="]", proposed="1",
                 method="quantity_pattern", evidence=m[0], support=len(valid))
            for m in suspects]


def review_context(text):
    # Kho nghiệp vụ có phân bố tần suất khác kho nhãn OCR ban đầu.
    jobs_path = NGRAM_PATH.with_name("vie_ngram_jobs.json")
    path = jobs_path if jobs_path.is_file() else NGRAM_PATH
    if not path.is_file():
        return {"status": "missing", "suggestions": []}
    model = load_ngram(path, path.stat().st_mtime_ns)
    threshold = .12 if path == jobs_path else .18
    suggestions = suggest_accents(text, model, association=threshold)
    suggestions.extend(suggest_quantity_digits(text))
    return {"status": "ready", "sha256": model["sha256"], "model": path.name,
            "association_threshold": threshold,
            "suggestions": sorted(suggestions, key=lambda item: item["start"])}


def apply_suggestions(text, suggestions):
    for item in sorted(suggestions, key=lambda s: s["start"], reverse=True):
        start, end = item["start"], item["end"]
        if text[start:end] != item["original"]:
            raise ValueError("Văn bản đã thay đổi, cần kiểm tra lại gợi ý.")
        text = text[:start] + item["proposed"] + text[end:]
    return text
BASE_MODEL_DIR = ROOT / "models/tesseract_vi"
BASE_MODEL_SHA256 = "b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45"
MODEL_DIR = ROOT / "models/tesseract_vi_finetuned"
MODEL_SHA256 = "ca9d2fab17876312165ea399eb280033adadbd1e11611d3694483a0ac135ac2f"
UPPERCASE_SHA256 = "ab6755bfb20cc899f5f8cddf9c1c4248e96ff0c81f7edea6d30f68ad9d943b84"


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
    # tính độ rộng khung dòng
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


def uppercase_candidate(text):
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 16 and sum(c.isupper() for c in letters) >= .95 * len(letters)


def stretch_line(core, percentiles):
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    low, high = np.percentile(gray, percentiles)
    if high <= low:
        return core
    lut = np.clip((np.arange(256) - low) * 255 / (high - low), 0, 255)
    return cv2.LUT(core, lut.astype(np.uint8))


def balance_shadow(crop, page_gray):
    """Ước lượng nền từng phần dòng, chỉ bù sáng khi có bóng rõ."""
    gray = cv2.cvtColor(crop[12:-12, 12:-12], cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if h < 12 or w < 4 * h:
        return crop, None
    levels = [round(float(np.percentile(part, 80))) for part in np.array_split(gray, 4, axis=1)]
    # Một dòng ngắn nằm trọn trong bóng có thể tối hơn cả trang.
    dark = max(levels) < 155 and page_gray >= 180
    if max(levels) - min(levels) < 50 and not dark:
        return crop, None
    size = min(25, h | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    background = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    corrected = cv2.divide(gray, np.maximum(background, 1), scale=255)
    padded = cv2.copyMakeBorder(corrected, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR), dict(background_levels=levels, kernel=size)


def projected_middle_line(image, top, bottom):
    """Tìm dải mực thứ ba nằm giữa hai khung dài cùng lề, sau khi khử nghiêng."""
    a, b = np.float32(top["polygon"]), np.float32(bottom["polygon"])
    if a.shape != (4, 2) or b.shape != (4, 2):
        return None
    width = a[1, 0] - a[0, 0]
    height = float((a[3, 1] - a[0, 1] + b[3, 1] - b[0, 1]) / 2)
    if height < 12 or width < max(.45 * image.shape[1], 8 * height):
        return None
    if np.max(np.abs(a[:2, 0] - b[:2, 0])) > .1 * width:
        return None
    gap = float(b[:, 1].mean() - a[:, 1].mean())
    if not 1.15 * height <= gap <= 2.5 * height:
        return None
    region = np.float32([a[0], a[1], b[2], b[3]])
    if not cv2.isContourConvex(region):
        return None
    strip = crop_text_line(image, region)[12:-12, 12:-12]
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    mask = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY_INV, 31, 14)
    # Đếm tỷ lệ nét trên mỗi hàng. Ba đỉnh phải cách nhau bởi hai khe rõ.
    profile = np.convolve(np.mean(mask > 0, axis=1), np.ones(3) / 3, mode="same")
    step = gap / 2
    peaks = []
    for center in (h / 2 - step, h / 2, h / 2 + step):
        lo, hi = int(center - .3 * step), int(center + .3 * step)
        if lo < 0 or hi > h or hi <= lo:
            return None
        peaks.append(lo + int(profile[lo:hi].argmax()))
    if min(profile[peaks]) < .09:
        return None
    cuts = []
    for left, right in zip(peaks, peaks[1:]):
        cut = left + int(profile[left:right].argmin())
        if profile[cut] > .35 * min(profile[left], profile[right]):
            return None
        cuts.append(cut)
    y1, y2 = cuts
    if not .7 * step <= y2 - y1 <= 1.3 * step:
        return None
    # Loại đường kẻ ngang và mảnh chữ rời, không tự ghép nội dung.
    middle = mask[y1:y2]
    if max(profile[y1:y2]) > .8 or sum(profile[y1:y2] > .07) < .25 * step:
        return None
    if any(np.mean(part > 0) < .025 for part in np.array_split(middle, 3, axis=1)):
        return None
    target = np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])
    inverse = cv2.getPerspectiveTransform(target, region)
    rect = np.float32([[0, y1], [w-1, y1], [w-1, y2], [0, y2]])
    polygon = cv2.perspectiveTransform(rect[None], inverse)[0]
    return dict(text=None, confidence=None, detection="horizontal_projection",
                polygon=polygon.tolist(), box=[*polygon.min(axis=0).tolist(), *polygon.max(axis=0).tolist()])


def recover_lines(image, lines):
    result = []
    additions = []
    next_id = max((r.get("line_id", i) for i, r in enumerate(lines)), default=-1) + 1
    for index, line in enumerate(lines):
        if index:
            candidate = projected_middle_line(image, lines[index-1], line)
            if candidate:
                polygon = np.float32(candidate["polygon"])
                # Kiểm tra cả khung ngoài cặp đang xét để tránh chèn trùng dòng.
                def overlaps(other):
                    center = np.mean(other["polygon"], axis=0)
                    return cv2.pointPolygonTest(polygon, tuple(center.tolist()), False) >= 0
                if not any(overlaps(other) for other in lines) and not any(overlaps(other) for other in additions):
                    candidate["line_id"] = next_id
                    next_id += 1
                    additions.append(candidate)
                    result.append(candidate)
        result.append(line)
    return result


def separate_middle_crop(lines, index):
    """Nếu cả hai khe đều rõ, không để dòng giữa lấy lẫn nét trên và dưới."""
    original = lines[index]["polygon"]
    if not 0 < index < len(lines) - 1:
        return original
    before, after = lines[index-1], lines[index+1]
    if any(row.get("detection") != "horizontal_projection" for row in (before, after)):
        return original
    a, b = before["polygon"], after["polygon"]
    points = [a[3], a[2], b[1], b[0]]
    if not cv2.isContourConvex(np.float32(points)):
        return original
    for top, bottom in ((0, 3), (1, 2)):
        height = original[bottom][1] - original[top][1]
        if not .5 * height <= points[bottom][1] - points[top][1] <= height:
            return original
        if not original[top][1] <= points[top][1] < points[bottom][1] <= original[bottom][1]:
            return original
    return points


def line_variants(crop, page_gray, adaptive):
    """Tạo từng phương án khi cần. Mọi phép đổi kích thước đều dùng lõi gốc."""
    base, info = prepare_line_border(crop, page_gray)
    if not adaptive:
        yield "base", base, info
        return
    core = crop[12:-12, 12:-12]
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    if gray.min() == gray.max():
        # Không có nét chữ để đo, phóng to ảnh trống chỉ làm tăng thời gian.
        yield "base", base, info
        return
    # tăng độ tương phản
    contrast = round(float(np.percentile(gray, 90) - np.percentile(gray, 5)))
    info["contrast"] = contrast

    def padded(a, pixels):
        return cv2.copyMakeBorder(a, pixels, pixels, pixels, pixels,
                                  cv2.BORDER_CONSTANT, value=(255, 255, 255))

    if contrast < 125:
        yield "stretch", padded(stretch_line(core, (2, 90)), 12), dict(info, pixels=12, method="white_border")
    else:
        yield "base", base, info

    # Otsu chỉ đo chiều cao thân chữ. Ảnh đưa vào OCR vẫn giữ màu và dấu.
    mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    stats = cv2.connectedComponentsWithStats(mask)[2][1:]
    h, w = gray.shape
    heights = [height for _, _, width, height, area in stats
               if area >= 5 and height >= max(4, .23 * h) and width < .4 * w]
    body = float(np.median(heights)) if heights else 0
    # thay đổi chiều cao thân chữ
    for target in (24, 20 if body < 19 else 32):
        if target == 20 and not (5 <= body <= 18 or contrast < 125):
            continue
        if target != 20 and body < 4:
            continue
        low, high = (.6, 2) if target == 20 else (.65, 2.5)
        scale = min(high, max(low, target / max(body, 1)))
        if w * scale > 6000:
            continue
        mode = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        resized = cv2.resize(core, None, fx=scale, fy=scale, interpolation=mode)
        border = dict(info, body_height=body, scale=scale)
        if target == 24:
            resized = stretch_line(resized, (1, 95))
            border.update(pixels=12, method="white_border")
        yield "size" + str(target), padded(resized, border["pixels"]), border


def read_variant(read, crop, border):
    details = read(crop, 7)
    psm = 7
    if not details["text"].strip():
        details = read(crop, 13)
        psm = 13
    prep = {"method": "original_color_line", "heading_retry": False, "line_border": border}
    text = details["text"].strip()
    score = details["mean_word_confidence"]
    if psm == 7 and text.isupper() and score is not None and score < 90:
        alternate = normalize_heading_crop(crop, border=border["pixels"])
        if alternate is not None:
            trial = read(alternate, 7)
            new_score = trial["mean_word_confidence"]
            prep.update(heading_retry=True, original_confidence=score, alternative_confidence=new_score)
            if (trial["text"].strip() and new_score is not None and new_score >= score + 5
                    and same_base_letters(text, trial["text"])):
                details = trial
                prep["method"] = "heading_ink_height_32"
    words = [(w["text"], w["confidence"]) for w in details.get("words", []) if w["confidence"] >= 0]
    return dict(text=details["text"].strip(), score=details["mean_word_confidence"] or 0,
                words=words, psm=psm, prep=prep)


def merge_readings(best, options):
    """Căn theo từ, chỉ xét đoạn có số từ khớp. Không bỏ hoặc chèn đầu mục."""
    words = best["text"].split()
    if len(options) == 1 or words != [w for w, _ in best["words"]]:
        return best["text"], []
    votes = [{} for _ in words]
    for option in options:
        row = option["words"]
        if option["text"].split() != [w for w, _ in row]:
            continue
        matcher = SequenceMatcher(None, words, option["text"].split(), autojunk=False)
        for _, i, j, start, end in matcher.get_opcodes():
            if j - i != end - start:
                continue
            for index in range(i, j):
                word, confidence = row[start + index - i]
                votes[index].setdefault(word, []).append(confidence)

    def value(scores):
        return max(scores) + 5 * (len(scores) - 1)

    changes = []
    for index, (word, confidence) in enumerate(best["words"]):
        if confidence >= 90 or not word.isalpha():
            continue
        scores = votes[index]
        other = max(scores, key=lambda w: value(scores[w]))
        if (other.isalpha() and value(scores[other]) > value(scores[word]) + 5
                and edit_distance(word, other) <= 2):
            changes.append(dict(index=index, original=word, replacement=other))
            words[index] = other
    result = iter(words)
    return re.sub(r"\S+", lambda _: next(result), best["text"]), changes


LIST_MARKER = re.compile(r"([1-9][0-9]?)([.)])")


def review_marker(text, best, options, crop, read):
    """Chỉ đọc lại đầu dòng khi OCR từng thấy một số thứ tự khác."""
    if len(options) < 2 or not best["words"]:
        return None
    old, score = best["words"][0]
    if not text.startswith(old + " ") or not re.fullmatch(r"[0-9]{1,2}[.)]?|[^\s]", old):
        return None
    votes = [(points, word) for row in options for word, points in row["words"][:1]
             if word != old and LIST_MARKER.fullmatch(word)]
    if not votes:
        return None
    points, marker = max(votes)
    missing_dot = old == marker[:-1]
    if not missing_dot and points < score + 5:
        return None

    # Cắt ở khe ít mực gần cuối đoạn đầu, giữ vài từ để OCR có ngữ cảnh.
    core = crop[12:-12, 12:-12]
    width = min(core.shape[1], 6 * core.shape[0])
    if width < 4:
        return None
    gray = cv2.cvtColor(core, cv2.COLOR_BGR2GRAY)
    ink = (gray < np.percentile(gray, 80) - 50).mean(axis=0)
    end = min(range(width * 3 // 4, width), key=lambda x: ink[x] + .01 * (width - x) / width)
    prefix = cv2.copyMakeBorder(core[:, :end], 12, 12, 12, 12, cv2.BORDER_CONSTANT,
                                 value=(255, 255, 255))
    confirmed = read(prefix, 7)["text"].split()[:1] == [marker]
    count = sum(word == marker for _, word in votes)
    if not confirmed and (missing_dot or count < 2):
        return None
    return dict(original=old, replacement=marker, original_score=score, score=points,
                prefix_confirmed=confirmed, votes=count, accepted=False)


def check_marker_sequence(lines):
    """So với hai mục cùng lề trên kết quả gốc, tránh sửa dây chuyền."""
    def edge(line):
        a, _, _, d = line["polygon"]
        return (a[0] + d[0]) / 2, (a[1] + d[1]) / 2, d[1] - a[1]

    anchors = []
    for line in lines:
        match = LIST_MARKER.match(line["text"])
        if match and line["text"][match.end():].startswith(" "):
            left, top, _ = edge(line)
            anchors.append((left, top, int(match[1]), match[2]))

    for line in lines:
        review = line["recognition_preparation"].get("marker_review")
        if not review:
            continue
        x, y, height = edge(line)
        marker = review["replacement"]
        for direction in (-1, 1):
            nearby = [(direction * (top - y), number, sep)
                      for left, top, number, sep in anchors
                      if abs(left - x) < .6 * height and .5 * height < direction * (top - y) < 5 * height]
            if not nearby or min(nearby)[1:] != (int(marker[:-1]) + direction, marker[-1]):
                break
        else:
            line["text"] = marker + line["text"][len(review["original"]):]
            review["accepted"] = True


def recognize_line(line, crop, page_gray, reader, directory, extra, adaptive):
    original_crop = crop
    crop, shadow = balance_shadow(crop, page_gray) if adaptive else (crop, None)
    options = []
    for name, variant, border in line_variants(crop, page_gray, adaptive):
        row = read_variant(reader(directory), variant, border)
        row["recognizer"] = "tesseract_vie_finetuned" if adaptive else "tesseract_vie_custom"
        if extra and uppercase_candidate(row["text"]):
            original = row["text"]
            trial = read_variant(reader(extra), variant, border)
            accepted = same_base_letters(original, trial["text"])
            if accepted:
                row = trial
                row["recognizer"] = "tesseract_vie_uppercase"
            row["prep"]["uppercase_review"] = dict(original=original, candidate=trial["text"],
                                                   accepted=accepted, sha256=UPPERCASE_SHA256)
        row["variant"] = name
        options.append(row)
        if len(options) == 1:
            if name == "stretch" and row["text"].isupper():
                break
            #ngưỡng lấy điểm
            if row["score"] >= 93 and all(score >= 80 for _, score in row["words"]):
                break
        elif row["score"] >= 90 and row["text"] == options[0]["text"]:
            break

    best = max(options, key=lambda r: r["score"])
    text, changes = merge_readings(best, options)
    if adaptive and len(options) > 1:
        review = review_marker(text, best, options, original_crop, reader(directory))
        if review:
            best["prep"]["marker_review"] = review
    best["prep"].update(variant=best["variant"], attempts=len(options), word_changes=changes)
    if shadow:
        best["prep"]["illumination"] = shadow
    return dict(line, text=unicodedata.normalize("NFC", text), confidence=best["score"] / 100,
                rapidocr_text_before_vie=line["text"], rapidocr_confidence_before_vie=line["confidence"],
                recognizer=best["recognizer"], recognition_psm=best["psm"],
                recognition_preparation=best["prep"])


def recognize_vietnamese_lines(image_path, lines, model_dir=None):
    check_model(model_dir)
    directory = MODEL_DIR if model_dir is None else Path(model_dir)
    extra = os.environ.get("OCR_VIE_UPPERCASE_DIR") if model_dir is None else None
    if extra:
        extra = Path(extra)
        digest = hashlib.sha256(check_model(extra).read_bytes()).hexdigest()
        if digest != UPPERCASE_SHA256:
            raise ValueError("Sai trọng số thử nghiệm chữ hoa tiếng Việt.")
    image = cv2.imdecode(np.fromfile(image_path, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Không đọc được ảnh đầu vào tiếng Việt.")
    page_gray = float(np.median(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)))

    if not lines:
        return []
    adaptive = model_dir is None
    if adaptive:
        lines = recover_lines(image, lines)
    lib = tesseract_library() if adaptive else None
    queue = SimpleQueue()
    results = [None] * len(lines)
    workers = min(4, len(lines)) if lib else 1
    for index in range(len(lines)):
        queue.put(index)
    for _ in range(workers):
        queue.put(None)

    def process_lines():
        # Mỗi luồng dùng riêng handle, nạp mô hình chữ hoa khi thực sự cần.
        with ExitStack() as stack:
            readers = {}
            if not lib:
                path = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="ocr_vie_"))) / "line.png"

            def reader(folder):
                if lib:
                    if folder not in readers:
                        readers[folder] = stack.enter_context(memory_line_reader(lib, folder))
                    return readers[folder]

                def read_file(crop, mode):
                    cv2.imencode(".png", crop)[1].tofile(path)
                    return recognize_image(path, "vie", psm=mode, tessdata_dir=folder, return_details=True)
                return read_file

            for index in iter(queue.get, None):
                line = lines[index]
                polygon = separate_middle_crop(lines, index) if adaptive else line["polygon"]
                crop = crop_text_line(image, polygon)
                result = recognize_line(line, crop, page_gray, reader, directory, extra, adaptive)
                if polygon is not line["polygon"]:
                    result["recognition_preparation"]["projection_crop"] = polygon
                result["recognition_preparation"]["backend"] = "memory" if lib else "exe"
                results[index] = result

    if workers == 1:
        process_lines()
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [pool.submit(process_lines) for _ in range(workers)]
            for job in jobs:
                job.result()
    kept = [r for r in results if r.get("detection") != "horizontal_projection"
            or (r["confidence"] >= .55 and len(r["text"].split()) >= 3)]
    if adaptive:
        check_marker_sequence(kept)
    return kept
