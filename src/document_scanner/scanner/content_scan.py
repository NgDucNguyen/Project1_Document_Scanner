#"""Chọn vùng nội dung và thử nắn tứ giác giấy khi detector thiếu góc."""
import math
from pathlib import Path
import tempfile

import cv2
import numpy as np

from ocr.recognize import recognize_word_boxes
from .appearance import paper_mask
from .classic import order_points
from .geometry import build_scan


def refine_content_perspective(image, words, protected_boxes=None):
    """Thử nắn tứ giác giấy trong vùng nội dung đã chọn, có kiểm tra giữ chữ."""
    mask = paper_mask(image)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    height, width = image.shape[:2]
    # Đây đã là hộp chữ trong crop nội dung đã chọn. Không bỏ hộp sát mép
    # chỉ vì mặt nạ giấy sáng thiếu nó: nắn lại có thể cắt mất cả dòng cuối.
    anchors = reliable_words(words)
    if len(anchors) < 3:
        return None
    anchors = [*anchors, *({"box": box} for box in (protected_boxes or []))]
    for epsilon in (.015, .02, .03, .04):
        polygon = cv2.approxPolyDP(hull, epsilon * perimeter, True)
        if len(polygon) != 4:
            continue
        points = order_points(polygon.reshape(4, 2))
        area_fraction = cv2.contourArea(points) / (width * height)
        if not .50 <= area_fraction <= .985:
            continue
        # Khung đã gần chữ nhật thì không nắn thêm để tránh làm mờ ảnh.
        top_angle = math.degrees(math.atan2(*(points[1] - points[0])[::-1]))
        bottom_angle = math.degrees(math.atan2(*(points[2] - points[3])[::-1]))
        if abs(top_angle - bottom_angle) < 1.5:
            continue
        center = points.mean(axis=0)
        for expansion in (1.015, 1.03, 1.06):
            expanded = center + (points - center) * expansion
            expanded[:, 0] = np.clip(expanded[:, 0], 0, width - 1)
            expanded[:, 1] = np.clip(expanded[:, 1], 0, height - 1)
            expanded = expanded.astype(np.float32)
            # Kiểm tra đủ diện tích từng hộp từ, không chỉ tâm hộp.
            retained = []
            for word in anchors:
                x1, y1, x2, y2 = word["box"]
                box = np.float32([[x1, y1], [x2, y1], [x2, y2], [x1, y2]])
                intersection, _ = cv2.intersectConvexConvex(expanded, box)
                retained.append(intersection / max((x2 - x1) * (y2 - y1), 1))
            if min(retained) < .98:
                continue
            # Kiểm tra thêm nét ảnh để giữ phần chữ mà OCR chưa đọc được.
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            detail = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT,
                                      cv2.getStructuringElement(cv2.MORPH_RECT, (25, 9)))
            interior = cv2.erode(mask, np.ones((7, 7), np.uint8))
            ink = ((detail >= 12) & (interior > 0)).astype(np.uint8)
            count, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
            keep = np.zeros(count, np.uint8)
            for index, (_, _, w, h, area) in enumerate(stats[1:], 1):
                if 2 <= h <= 45 and 1 <= w <= 150 and area >= 3 and area / (w * h) < .95:
                    keep[index] = 1
            ink = keep[labels]
            inside = np.zeros_like(mask)
            cv2.fillConvexPoly(inside, np.round(expanded).astype(np.int32), 1)
            ink_retained = float(np.count_nonzero(ink & inside) / max(np.count_nonzero(ink), 1))
            if ink_retained < .97:
                continue
            try:
                scanned, matrix, _ = build_scan(image, expanded)
            except ValueError:
                continue
            return scanned, matrix, {"applied": True, "method": "content_guided_paper_quad",
                                     "quad_in_crop": expanded.tolist(), "min_word_area_retained": round(min(retained), 4),
                                     "ink_retained": round(ink_retained, 4),
                                     "top_angle_before": round(top_angle, 2),
                                     "bottom_angle_before": round(bottom_angle, 2)}
    return None


def join_same_paper_blocks(candidates, words, background, scale):
    """Giữ các đoạn gần nhau trên cùng nền giấy, không gom mọi chữ trong ảnh."""
    selected = dict(candidates[0])
    members = [0]
    line_height = float(np.median([w["box"][3] - w["box"][1] for w in words]))

    def pixels(box):
        x1, y1 = np.floor(np.array(box[:2]) * scale).astype(int)
        x2, y2 = np.ceil(np.array(box[2:]) * scale).astype(int)
        return background[max(0, y1):y2, max(0, x1):x2]

    seed = pixels(selected["box"])
    # Lấy độ sáng ở cụm chính: viền trắng do xoay không được quyết định ngưỡng.
    cutoff = max(120, float(np.percentile(seed, 10)) - 25)
    # Cùng độ sáng chưa đủ: hai tờ giấy bị ngăn bởi nền tối phải có nhãn khác.
    _, paper_labels = cv2.connectedComponents((background >= cutoff).astype(np.uint8))

    def paper_label(box):
        x1, y1 = np.floor(np.array(box[:2]) * scale).astype(int)
        x2, y2 = np.ceil(np.array(box[2:]) * scale).astype(int)
        labels = paper_labels[max(0, y1):y2, max(0, x1):x2]
        values = labels[labels > 0]
        return int(np.bincount(values).argmax()) if values.size else 0

    main_paper = paper_label(selected["box"])
    paper_joins = []
    changed = True
    while changed:
        changed = False
        for index, candidate in enumerate(candidates):
            if index in members:
                continue
            a, b = selected["box"], candidate["box"]
            overlap_x = min(a[2], b[2]) - max(a[0], b[0])
            overlap_y = min(a[3], b[3]) - max(a[1], b[1])
            vertical_gap = -overlap_y
            aligned = overlap_x >= .5 * min(a[2] - a[0], b[2] - b[0])
            candidate_center = (b[0] + b[2]) / 2
            # Chân trang xa chỉ được xét theo chiều dọc của vùng chính.
            paper_bridge = (aligned and 0 < vertical_gap <= max(4 * line_height, .30 * background.shape[0] / scale)
                            and a[0] <= candidate_center <= a[2])
            # Nối tiêu đề/chân trang hoặc cột gần nhau, phải có cầu nền sáng.
            if overlap_x >= .5 * min(a[2] - a[0], b[2] - b[0]) and 0 < -overlap_y <= 4 * line_height:
                bridge_box = [max(a[0], b[0]), min(a[3], b[3]), min(a[2], b[2]), max(a[1], b[1])]
            elif overlap_y >= .6 * max(a[3] - a[1], b[3] - b[1]) and 0 < -overlap_x <= 4 * line_height:
                bridge_box = [min(a[2], b[2]), max(a[1], b[1]), max(a[0], b[0]), min(a[3], b[3])]
            elif overlap_x > 0 and overlap_y > 0 and (
                    overlap_x >= .5 * min(a[2] - a[0], b[2] - b[0])
                    or overlap_y >= .5 * min(a[3] - a[1], b[3] - b[1])):
                bridge_box = [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]
            elif paper_bridge:
                bridge_box = [max(a[0], b[0]), min(a[3], b[3]), min(a[2], b[2]), max(a[1], b[1])]
            else:
                continue
            block, bridge = pixels(b), pixels(bridge_box)
            if not block.size or not bridge.size:
                continue
            # Vùng chữ có thể chứa hàng tiêu đề tô đậm; cầu nối vẫn phải sáng.
            if np.mean(block >= cutoff) < .70:
                continue
            near_join = vertical_gap <= 4 * line_height and np.mean(bridge >= cutoff) >= .98
            if not near_join:
                # Cho phép thanh tiêu đề/bảng tối trên cùng giấy, không nối qua
                # tờ khác chỉ vì có vài điểm nền sáng trong khoảng trống.
                if not (paper_bridge and main_paper and paper_label(b) == main_paper
                        and np.mean(bridge >= cutoff) >= .80):
                    continue
                paper_joins.append(list(b))
            selected["box"] = [min(a[0], b[0]), min(a[1], b[1]),
                               max(a[2], b[2]), max(a[3], b[3])]
            members.append(index)
            changed = True
    x1, y1, x2, y2 = selected["box"]
    # Một dòng có thể hỗ trợ nhiều cụm nét; không đếm trùng các hộp OCR.
    selected["word_count"] = sum(x1 <= (w["box"][0] + w["box"][2]) / 2 <= x2
                                 and y1 <= (w["box"][1] + w["box"][3]) / 2 <= y2 for w in words)
    if len(members) > 1:
        x1, y1, x2, y2 = selected["box"]
        selected.update(area=(x2 - x1) * (y2 - y1), source="same_paper_text_blocks")
    if paper_joins:
        selected["paper_supported_joins"] = paper_joins
    return selected, members


def marginal_text_regions(clean, background, lightness, main_box, scale):
    """Giữ cụm ký tự in dọc sát vùng chính, kể cả khi OCR chưa đọc được."""
    _, labels, stats, _ = cv2.connectedComponentsWithStats(clean)
    # Nối theo chiều dọc; đường kẻ liền không có nhiều thành phần ký tự.
    joined = cv2.dilate(clean, np.ones((11, 3), np.uint8))
    _, groups, group_stats, _ = cv2.connectedComponentsWithStats(joined)
    a, b, c, d = np.array(main_box) * scale
    seed = background[max(0, int(b)):int(d), max(0, int(a)):int(c)]
    if not seed.size:
        return []
    cutoff = max(120, float(np.percentile(seed, 10)) - 25)
    # Nền đã close rộng có thể lấp khe bàn tối hẹp giữa hai tờ giấy.
    # Dùng close nhỏ riêng cho liên thông, chỉ khép các nét mực mảnh.
    topology = cv2.morphologyEx(lightness, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    _, paper = cv2.connectedComponents((topology >= cutoff).astype(np.uint8))

    def label_at(box):
        x1, y1, x2, y2 = np.round(box).astype(int)
        values = paper[max(0, y1):y2, max(0, x1):x2]
        values = values[values > 0]
        return int(np.bincount(values).argmax()) if values.size else 0

    main_label = label_at([a, b, c, d])
    found = []
    for group, (x, y, w, h, _) in enumerate(group_stats[1:], 1):
        if h < 3 * w or w < 3:
            continue
        ids = np.unique(labels[(groups == group) & (clean > 0)])
        ids = ids[ids > 0]
        if len(ids) < 4:
            continue
        parts = stats[ids]
        mw, mh = np.median(parts[:, 2:4], axis=0)
        # Ký tự có kích thước gần nhau; loại dấu chấm, vạch dài và cụm nhiễu.
        regular = ((parts[:, 2] >= .5 * mw) & (parts[:, 2] <= 2 * mw)
                   & (parts[:, 3] >= .5 * mh) & (parts[:, 3] <= 2 * mh)
                   & (parts[:, 4] >= 3))
        if regular.mean() < .8 or not .4 <= mw / max(mh, 1) <= 2.5:
            continue
        x1, y1 = parts[:, :2].min(axis=0)
        x2, y2 = (parts[:, :2] + parts[:, 2:4]).max(axis=0)
        side_gap = min(abs(x1 - c), abs(x2 - a))
        gap_y = max(0, max(b, y1) - min(d, y2))
        # Chỉ xét sát lề vùng đã có OCR, không tự chọn cụm này làm tài liệu.
        reach = max(4 * max(mw, mh), .10 * background.shape[1])
        if side_gap > reach or gap_y > reach:
            continue
        bridge = background[max(0, int(min(b, y1))):int(max(d, y2)),
                            max(0, int(min(a, x1))):int(max(c, x2))]
        if not main_label or label_at([x1, y1, x2, y2]) != main_label:
            continue
        if not bridge.size or np.mean(bridge >= cutoff) < .80:
            continue
        found.append([int(np.floor(x1 / scale)), int(np.floor(y1 / scale)),
                      int(np.ceil(x2 / scale)), int(np.ceil(y2 / scale))])
    return found


def select_content_region(image, words):
    """Chọn một vùng lớn nhất có chữ, không bao chung mọi hộp từ."""
    reliable = reliable_words(words)
    if len(reliable) < 3:
        return None
    height, width = image.shape[:2]
    scale = min(1.0, 1200 / max(width, height))
    small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    # Black-hat lấy nét tối nhỏ trên nền sáng, kể cả nét viết tay chưa đọc được.
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT,
                               cv2.getStructuringElement(cv2.MORPH_RECT, (25, 9)))
    _, strokes = cv2.threshold(blackhat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    lightness = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)[:, :, 0]
    # Ước lượng nền quanh nét mực trước khi phân ngưỡng, tránh xóa chữ đen.
    background = cv2.morphologyEx(lightness, cv2.MORPH_CLOSE, np.ones((9, 25), np.uint8))
    _, light = cv2.threshold(background, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    light = cv2.erode(light, np.ones((7, 7), np.uint8))
    strokes = cv2.bitwise_and(strokes, light)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(strokes)
    keep = np.zeros(count, np.uint8)
    for index, (_, _, w, h, area) in enumerate(stats[1:], 1):
        # Bỏ đường viền dài, khối đặc và nhiễu quá nhỏ trước khi nối nét.
        if 2 <= h <= 45 and 1 <= w <= 150 and area >= 3 and area / (w * h) < .95:
            keep[index] = 255
    clean = keep[labels]
    joined = cv2.dilate(clean, cv2.getStructuringElement(cv2.MORPH_RECT, (31, 23)))
    _, region_labels, region_stats, _ = cv2.connectedComponentsWithStats(joined)
    candidates = []
    for index, (x, y, w, h, area) in enumerate(region_stats[1:], 1):
        if area < 1500:
            continue
        # Chỉ lấy biên của nét thật, không lấy phần nở thêm do dilation.
        ys, xs = np.nonzero((region_labels[y:y+h, x:x+w] == index) & (clean[y:y+h, x:x+w] > 0))
        if not len(xs):
            continue
        box = [max(0, int((x + xs.min()) / scale)), max(0, int((y + ys.min()) / scale)),
               min(width, int(np.ceil((x + xs.max() + 1) / scale))),
               min(height, int(np.ceil((y + ys.max() + 1) / scale)))]
        support = [word for word in reliable if box[0] <= (word['box'][0] + word['box'][2]) / 2 <= box[2]
                   and box[1] <= (word['box'][1] + word['box'][3]) / 2 <= box[3]]
        if support:
            stroke_box = list(box)
            # Dùng đủ hộp dòng khi ghép vùng để không làm rơi đầu dòng/dấu.
            box = [min(box[0], *(word["box"][0] for word in support)),
                   min(box[1], *(word["box"][1] for word in support)),
                   max(box[2], *(word["box"][2] for word in support)),
                   max(box[3], *(word["box"][3] for word in support))]
            candidates.append({"box": box, "stroke_box": stroke_box,
                               "word_count": len(support), "source": "text_strokes"})

    if not any(item["word_count"] >= 3 for item in candidates):
        # Khi ảnh không có nét rõ: gom hộp từ gần nhau, vẫn không lấy toàn ảnh.
        boxes = np.array([word["box"] for word in reliable])
        size = float(np.median(boxes[:, 3] - boxes[:, 1]))
        remaining = set(range(len(boxes)))
        while remaining:
            group = [remaining.pop()]
            for current in group:
                a = boxes[current]
                for index in list(remaining):
                    b = boxes[index]
                    gap_x = max(0, int(max(a[0], b[0]) - min(a[2], b[2])))
                    gap_y = max(0, int(max(a[1], b[1]) - min(a[3], b[3])))
                    # Hộp dài có thể là cả dòng RapidOCR: gom theo cột trước,
                    # để bước ghép vùng sau kiểm tra chiều cao hai cột.
                    if gap_x > 0 and min(a[2] - a[0], b[2] - b[0]) >= 3 * size:
                        continue
                    if gap_x <= 3 * size and gap_y <= 2 * size:
                        # Hộp gần nhau nhưng cách bởi bàn tối không thuộc cùng giấy.
                        x1, y1 = np.floor(np.minimum(a[:2], b[:2]) * scale).astype(int)
                        x2, y2 = np.ceil(np.maximum(a[2:], b[2:]) * scale).astype(int)
                        patch = background[max(0, y1):y2, max(0, x1):x2]
                        ax1, ay1, ax2, ay2 = np.round(a * scale).astype(int)
                        seed = background[max(0, ay1):ay2, max(0, ax1):ax2]
                        if not patch.size or not seed.size:
                            continue
                        cutoff = max(120, float(np.percentile(seed, 10)) - 25)
                        if np.mean(patch >= cutoff) < .95:
                            continue
                        group.append(index)
                        remaining.remove(index)
            if len(group) >= 3:
                selected = boxes[group]
                box = [int(selected[:, 0].min()), int(selected[:, 1].min()),
                       int(selected[:, 2].max()), int(selected[:, 3].max())]
                candidates.append({"box": box, "word_count": len(group), "source": "word_cluster"})
    if not any(item["word_count"] >= 3 for item in candidates):
        return None
    # Tiêu đề một dòng có thể không tạo cụm nét đủ lớn nhưng vẫn cần giữ.
    # Hộp lẻ chỉ được ghép vào vùng chính, không được tự chọn làm trang.
    for word in reliable:
        x1, y1, x2, y2 = word["box"]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if not any(c["box"][0] <= cx <= c["box"][2] and c["box"][1] <= cy <= c["box"][3]
                   for c in candidates):
            candidates.append({"box": list(word["box"]), "word_count": 1, "source": "text_anchor"})
    for candidate in candidates:
        x1, y1, x2, y2 = candidate["box"]
        candidate["area"] = (x2 - x1) * (y2 - y1)
    candidates.sort(key=lambda item: (item["word_count"] >= 3, item["area"], item["word_count"]), reverse=True)
    selected, members = join_same_paper_blocks(candidates, reliable, background, scale)
    # Nếu không ghép thêm vùng và lề sẵn có đã giữ đủ hộp OCR, giữ biên nét
    # ban đầu để vài pixel OCR nhô ra không làm đổi tứ giác nắn phối cảnh.
    margin = max(15, round(.01 * max(width, height)))
    stroke_box = selected.get("stroke_box")
    if len(members) == 1 and stroke_box is not None and max(
            abs(a - b) for a, b in zip(selected["box"], stroke_box)) <= margin:
        selected["box"] = list(stroke_box)
        x1, y1, x2, y2 = stroke_box
        selected["area"] = (x2 - x1) * (y2 - y1)
        selected["boundary_policy"] = "stroke_bounds_with_existing_margin"
    # Nét chữ dọc ở lề có thể không xuất hiện trong hộp OCR ngang.
    marginal = marginal_text_regions(clean, background, lightness, selected["box"], scale)
    if marginal:
        boxes = np.array([selected["box"], *marginal])
        selected["box"] = [int(boxes[:, 0].min()), int(boxes[:, 1].min()),
                           int(boxes[:, 2].max()), int(boxes[:, 3].max())]
        x1, y1, x2, y2 = selected["box"]
        selected["area"] = (x2 - x1) * (y2 - y1)
    competitors = [item for index, item in enumerate(candidates) if index not in members]
    return {"selection": "largest_supported_text_region", "selected": selected,
            "candidates": candidates, "reliable_words_total": len(reliable),
            "joined_blocks": [candidates[index]["box"] for index in members],
            "protected_marginal_regions": marginal,
            "paper_join_review": bool(selected.get("paper_supported_joins")),
            "ambiguous": any(item["area"] >= .8 * selected["area"] for item in competitors)}


def find_text_words(image, language, tessdata_dir=None):
    """Lấy vị trí chữ trên ảnh; file ảnh trung gian được xóa sau khi đọc."""
    with tempfile.TemporaryDirectory(prefix="scanner_text_") as folder:
        image_path = Path(folder) / "image.png"
        encoded, data = cv2.imencode(".png", image)
        if not encoded:
            raise OSError("Không tạo được ảnh tạm để tìm vùng chữ.")
        image_path.write_bytes(data.tobytes())
        return recognize_word_boxes(image_path, language, tessdata_dir)


def reliable_words(words):
    return [word for word in words if word["confidence"] >= 40
            and sum(char.isalnum() for char in word["text"]) >= 2]


def reliable_character_count(words):
    return sum(sum(char.isalnum() for char in word["text"]) for word in reliable_words(words))


def page_crop_seems_wrong(image, scanned, language, tessdata_dir=None, text_reader=None, source_to_scan=None):
    """Kiểm tra chữ vùng chính có nằm trong crop, không chỉ đếm tổng chữ còn lại."""
    reader = text_reader or find_text_words
    source_words = None
    if source_to_scan is not None:
        source_words = reader(image, language, tessdata_dir)
        region = select_content_region(image, source_words)
        if region is not None:
            x1,y1,x2,y2 = region['selected']['box']
            protected = [w for w in reliable_words(source_words)
                         if x1 <= (w['box'][0]+w['box'][2])/2 <= x2
                         and y1 <= (w['box'][1]+w['box'][3])/2 <= y2]
            if len(protected) >= 3 and reliable_character_count(protected) >= 40:
                visual_boxes = region.get('protected_marginal_regions', [])
                anchors = [*protected, *({'box': box} for box in visual_boxes)]
                h,w = scanned.shape[:2]
                frame = np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
                fractions = []
                for anchor in anchors:
                    a,b,c,d = anchor['box']
                    polygon = cv2.perspectiveTransform(np.float32([[[a,b],[c,b],[c,d],[a,d]]]),
                                                       np.asarray(source_to_scan,dtype=np.float64))[0]
                    if not np.isfinite(polygon).all():
                        fractions.append(0.0)
                        continue
                    area,_ = cv2.intersectConvexConvex(polygon,frame)
                    fractions.append(float(area/max(abs(cv2.contourArea(polygon)),1)))
                missing = sum(f < .98 for f in fractions)
                # Đã có đủ hộp nguồn để kiểm tra. Không OCR lại bản nắn chỉ để đếm chữ.
                scan_count = reliable_character_count(source_words) if scanned is image else None
                return missing > 0, {'scan_reliable_characters':scan_count,
                                     'source_reliable_characters':reliable_character_count(source_words),
                                     'protected_main_region_boxes':len(protected), 'clipped_boxes':missing,
                                     'protected_visual_regions':len(visual_boxes),
                                     'min_box_area_retained':round(min(fractions),4),
                                     'method':'main_region_box_projection',
                                     'note':'Runtime OCR anchors, not ground-truth labels; neighboring regions not included.'}
    # Chỉ kiểm tra thêm ảnh gốc khi ảnh sau cắt có rất ít chữ đáng tin cậy.
    scan_count = reliable_character_count(reader(scanned, language, tessdata_dir))
    if scan_count >= 40:
        return False, {"scan_reliable_characters": scan_count, "source_reliable_characters": None}
    if source_words is None:
        source_words = reader(image, language, tessdata_dir)
    source_count = reliable_character_count(source_words)
    suspect = source_count >= 40 and source_count >= 3 * max(scan_count, 1)
    return suspect, {"scan_reliable_characters": scan_count, "source_reliable_characters": source_count}


def estimate_text_angle(image):
    """Ước lượng độ nghiêng nhỏ từ các nét gần nằm ngang trong ảnh."""
    height, width = image.shape[:2]
    scale = min(1.0, 1200 / max(width, height))
    small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 180)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 1800, threshold=50,
                            minLineLength=50, maxLineGap=15)
    if lines is None:
        return 0.0
    angles, weights = [], []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        angle = math.degrees(math.atan2(int(y2 - y1), int(x2 - x1)))
        if angle > 90:
            angle -= 180
        if angle < -90:
            angle += 180
        if -20 <= angle <= 20:
            angles.append(angle)
            weights.append(min(math.hypot(int(x2 - x1), int(y2 - y1)), 250))
    if len(angles) < 3:
        return 0.0
    angles, weights = np.array(angles), np.array(weights)
    histogram, bins = np.histogram(angles, bins=np.arange(-20, 21), weights=weights)
    index = int(np.argmax(histogram))
    center = (bins[index] + bins[index + 1]) / 2
    nearby = np.abs(angles - center) <= 1.5
    if np.count_nonzero(nearby) < 3:
        return 0.0
    angle = float(np.average(angles[nearby], weights=weights[nearby]))
    return 0.0 if abs(angle) < 0.3 else angle


def crop_content(image, language, tessdata_dir=None, text_reader=None):
    """Chọn cụm chữ chính, rồi thử ước lượng khung giấy để nắn phối cảnh."""
    height, width = image.shape[:2]
    reader = text_reader or find_text_words
    original_words = reader(image, language, tessdata_dir)
    proposed_angle = estimate_text_angle(image)
    # Khung dòng nghiêng của OCR học sâu cho góc sát chữ hơn đường viền giấy.
    line_angles = []
    for word in reliable_words(original_words):
        if "polygon" not in word:
            continue
        polygon = np.array(word["polygon"])
        dx, dy = polygon[1] - polygon[0]
        angle = math.degrees(math.atan2(dy, dx))
        if abs(angle) <= 20 and abs(dx) >= 3 * abs(dy):
            line_angles.append(angle)
    if len(line_angles) >= 3:
        proposed_angle = float(np.median(line_angles))
    # Không giả định mọi đường ngang đều là dòng chữ: thử đọc cả ảnh gốc.
    original_score = reliable_character_count(original_words)
    angle = proposed_angle
    rotation = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    cos, sin = abs(rotation[0, 0]), abs(rotation[0, 1])
    new_width = int(math.ceil(height * sin + width * cos))
    new_height = int(math.ceil(height * cos + width * sin))
    rotation[0, 2] += (new_width - width) / 2
    rotation[1, 2] += (new_height - height) / 2
    if angle:
        rotated = cv2.warpAffine(image, rotation, (new_width, new_height),
                                 borderValue=(255, 255, 255))
        rotated_words = reader(rotated, language, tessdata_dir)
        rotated_score = reliable_character_count(rotated_words)
    else:
        rotated, rotated_words, rotated_score = image, original_words, original_score
    # Điểm chỉ là tín hiệu so sánh, không bảo đảm vị trí hoặc nội dung đều đúng.
    # Ảnh gốc có thể chứa chữ nền, nên chỉ bỏ xoay khi điểm giảm rất mạnh.
    if angle and (rotated_score < 0.15 * original_score or rotated_score == 0):
        angle = 0.0
        rotated, rotated_words = image, original_words
        new_width, new_height = width, height
        rotation = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    words = rotated_words
    region = select_content_region(rotated, words)
    if region is None:
        return None

    # Chừa lề quanh vùng chính và các đoạn gần đã qua kiểm tra nền giấy.
    left, top, right, bottom = region["selected"]["box"]
    margin = max(15, round(0.01 * max(new_width, new_height)))
    x1, y1 = max(0, left - margin), max(0, top - margin)
    x2, y2 = min(new_width, right + margin), min(new_height, bottom + margin)
    scanned = rotated[y1:y2, x1:x2]
    transform = np.vstack([rotation, [0.0, 0.0, 1.0]])
    transform = np.array([[1, 0, -x1], [0, 1, -y1], [0, 0, 1]]) @ transform
    details = {"rotation_degrees": round(angle, 2), "proposed_rotation_degrees": round(proposed_angle, 2),
               "original_reliable_characters": original_score, "rotated_reliable_characters": rotated_score,
               "box_in_rotated_image": [x1, y1, x2, y2], "detected_words": len(words),
               "margin_pixels": margin, "region_selection": region,
               "content_box_area_ratio": round(((x2 - x1) * (y2 - y1)) / (new_width * new_height), 4)}
    local_words = []
    for word in reliable_words(words):
        left, top, right, bottom = word["box"]
        if x1 <= left and right <= x2 and y1 <= top and bottom <= y2:
            local_words.append(dict(word, box=[left - x1, top - y1, right - x1, bottom - y1]))
    local_marginal = [[a-x1, b-y1, c-x1, d-y1]
                      for a,b,c,d in region.get("protected_marginal_regions", [])]
    refined = refine_content_perspective(scanned, local_words, local_marginal)
    details["perspective_refinement"] = {"applied": False}
    if refined is not None:
        result, matrix, refinement = refined
        quad = np.float32([refinement["quad_in_crop"]])
        refinement["quad_original"] = cv2.perspectiveTransform(quad, np.linalg.inv(transform))[0].tolist()
        source_points = np.array(refinement["quad_original"])
        refinement["outside_source"] = bool((source_points[:, 0] < 0).any() or (source_points[:, 0] >= width).any()
                                             or (source_points[:, 1] < 0).any() or (source_points[:, 1] >= height).any())
        refinement["H_crop_to_output"] = matrix.tolist()
        transform = matrix @ transform
        # Nắn trực tiếp ảnh gốc một lần, tránh mờ do xoay rồi nắn liên tiếp.
        scanned = cv2.warpPerspective(image, transform, (result.shape[1], result.shape[0]),
                                     borderValue=(255, 255, 255))
        details["perspective_refinement"] = refinement
    return scanned, transform, details
