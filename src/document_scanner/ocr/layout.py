"""Sắp chữ theo hình học; không sửa chữ và không dùng nhãn dữ liệu."""
import re
import statistics


def prepare_items(lines):
    """Tọa độ đọc đã trừ độ nghiêng chung, không đổi ảnh hoặc chữ."""
    slopes = []
    for line in lines:
        points = line.get("polygon")
        if points and len(points) == 4:
            dx = points[1][0] - points[0][0]
            if dx > 10:
                slope = (points[1][1] - points[0][1]) / dx
                if abs(slope) < .3:
                    slopes.append(slope)
    slope = statistics.median(slopes) if slopes else 0
    items = []
    for index, line in enumerate(lines):
        box = line_box(line)
        items.append({"id": index, "text": line["text"], "box": box,
                      "read_y": (box[1] + box[3] - slope * (box[0] + box[2])) / 2})
    return items


def region_rows(items, height):
    """Chỉ nối các mảnh cùng hàng nằm cạnh nhau, không nối hai dòng chồng theo x."""
    rows = []
    for item in sorted(items, key=lambda x: (x["read_y"], x["box"][0])):
        candidates = []
        for index, row in enumerate(rows):
            gap = abs(item["read_y"] - statistics.median(x["read_y"] for x in row))
            separate = all(min(item["box"][2], x["box"][2])
                           - max(item["box"][0], x["box"][0]) <= 0 for x in row)
            if separate and gap <= .3 * height:
                candidates.append((gap, index))
        if candidates:
            rows[min(candidates)[1]].append(item)
        else:
            rows.append([item])
    rows.sort(key=lambda row: statistics.median(x["read_y"] for x in row))
    return [sorted(row, key=lambda x: x["box"][0]) for row in rows]


def centered_tail(left, right, height):
    """Hai cột có thể kết thúc trước một khối chung nằm giữa trang."""
    for gap, y in whitespace_cuts(left + right, 1):
        if gap < .5 * height:
            continue
        heads = [[x for x in side if x["box"][3] < y] for side in (left, right)]
        tail = [x for x in left + right if x["box"][1] > y]
        if min(map(len, heads)) < 2 or len(tail) < 2:
            continue
        centers = [statistics.median((x["box"][0]+x["box"][2])/2 for x in side) for side in heads]
        # Chỉ áp dụng khi cả khối dưới nằm giữa tâm hai cột phía trên
        # và có dòng đi qua khoảng trắng giữa hai cột đó.
        gutter = (max(x["box"][2] for x in heads[0]) + min(x["box"][0] for x in heads[1]))/2
        if (all(centers[0] < x["box"][0] and x["box"][2] < centers[1] for x in tail)
                and any(x["box"][0] - .25*height <= gutter <= x["box"][2] + .25*height for x in tail)):
            return heads[0], heads[1], tail
    return None


def split_regions(items, height, depth=0, page_top=None):
    """Tìm khe cột có nhiều dòng hai phía; cho phép tiêu đề bắc qua khe."""
    if len(items) < 4 or depth >= 12:
        return [items]
    if page_top is None:
        page_top = min(x["box"][1] for x in items)
    edges = sorted(set(x["box"][k] for x in items for k in (0, 2)))
    width = edges[-1] - edges[0]
    best = None
    for a, b in zip(edges, edges[1:]):
        position = (a + b) / 2
        left = [x for x in items if x["box"][2] < position]
        right = [x for x in items if x["box"][0] > position]
        crossing = [x for x in items if x not in left and x not in right]
        # Khe cột có thể nghiêng: dòng ngắn lấn nhẹ qua khe thuộc phía tâm của nó.
        spanning = []
        intrusions = 0
        for item in crossing:
            box = item["box"]
            if box[2] - box[0] < .65 * width:
                (left if (box[0] + box[2]) / 2 < position else right).append(item)
                intrusions += min(position - box[0], box[2] - position) / max(height, 1)
            else:
                spanning.append(item)
        crossing = spanning
        if min(len(left), len(right)) < max(2, .15 * len(items)) or len(crossing) > max(1, .12 * len(items)):
            continue
        # Cột ký hiệu đầu mục hoặc số thứ tự không phải một vùng văn bản độc lập.
        if any(statistics.median(x["box"][2] - x["box"][0] for x in side) < 2 * height
               for side in (left, right)):
            continue
        # Đo khoảng trắng giữa các dòng gần nhau theo y, không ép khe thẳng toàn trang.
        pairs = [r["box"][0] - l["box"][2] for l in left for r in right
                 if abs(l["read_y"] - r["read_y"]) < height
                 and r["box"][0] - l["box"][2] >= .25 * height]
        shared_y = min(max(x["read_y"] for x in left), max(x["read_y"] for x in right)) - max(
            min(x["read_y"] for x in left), min(x["read_y"] for x in right))
        if len(pairs) < max(2, .25 * min(len(left), len(right))) or shared_y < height:
            continue
        score = (min(len(left), len(right)) * 2 + len(pairs) - len(crossing) * 3
                 - intrusions + min(statistics.median(pairs) / height, 3))
        if best is None or score > best[0]:
            best = score, left, right, crossing
    if best:
        _, left, right, crossing = best
        if not crossing:
            at_top = min(x["box"][1] for x in items) <= page_top + height
            bands = centered_tail(left, right, height) if at_top else None
            if bands:
                return [block for band in bands for block in split_regions(band, height, depth + 1, page_top)]
            return split_regions(left, height, depth + 1, page_top) + split_regions(right, height, depth + 1, page_top)
        # Tiêu đề/chân trang bắc ngang là vùng riêng, không chặn toàn bộ khe cột.
        spanning = region_rows(crossing, height)
        remaining = left + right
        blocks = []
        for row in spanning:
            y = statistics.median(x["read_y"] for x in row)
            above = [x for x in remaining if x["read_y"] < y]
            if above:
                blocks.extend(split_regions(above, height, depth + 1, page_top))
            blocks.append(row)
            remaining = [x for x in remaining if x["read_y"] >= y]
        if remaining:
            blocks.extend(split_regions(remaining, height, depth + 1, page_top))
        return blocks
    # Không có bằng chứng hai cột: chỉ tách các dải ngang có khoảng trắng lớn.
    for gap, position in whitespace_cuts(items, 1):
        if gap >= .8 * height:
            top = [x for x in items if x["box"][3] < position]
            bottom = [x for x in items if x["box"][1] > position]
            if top and bottom:
                return split_regions(top, height, depth + 1, page_top) + split_regions(bottom, height, depth + 1, page_top)
    return [items]


def line_box(line):
    if "box" in line:
        return list(line["box"])
    points = line["polygon"]
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def short_label(text):
    # Chỉ nhận nhãn kết thúc bằng dấu hai chấm, không đoán ý nghĩa tên trường.
    return bool(re.search(r"[:：]\s*$", text)) and len(text) <= 55 and len(text.split()) <= 7


def inline_field(text):
    match = re.match(r"^([^:：]{1,50})[:：]\s*(\S.*)$", text)
    return match if match and len(match[1].split()) <= 7 else None


def collect_rows(items):
    """Các khung cùng đường cơ sở được giữ trên cùng hàng."""
    rows = []
    for item in sorted(items, key=lambda a: ((a["box"][1] + a["box"][3]) / 2, a["box"][0])):
        box = item["box"]
        height = box[3] - box[1]
        matches = []
        for row_index, row in enumerate(rows):
            top = statistics.median(x["box"][1] for x in row)
            bottom = statistics.median(x["box"][3] for x in row)
            overlap = min(bottom, box[3]) - max(top, box[1])
            center_gap = abs((top + bottom - box[1] - box[3]) / 2)
            # Không dùng hộp bao cả hàng: hộp cao bất thường không nối hai dòng.
            if overlap >= .5 * min(height, bottom - top) and center_gap <= .45 * max(height, bottom - top):
                matches.append((center_gap, row_index))
        if matches:
            rows[min(matches)[1]].append(item)
        else:
            rows.append([item])
    return [sorted(row, key=lambda x: x["box"][0]) for row in rows]


def whitespace_cuts(items, axis):
    intervals = sorted((x["box"][axis], x["box"][axis + 2]) for x in items)
    end = intervals[0][1]
    cuts = []
    for start, stop in intervals[1:]:
        if start > end:
            cuts.append((start - end, (start + end) / 2))
        end = max(end, stop)
    return sorted(cuts, reverse=True)


def split_columns(items, height, depth=0, paragraph_mode=False):
    """XY-cut: khoảng trắng đứng chia cột; khoảng ngang tách tiêu đề/đoạn."""
    if len(items) < 4 or depth >= 12:
        return [items]
    for gap, position in whitespace_cuts(items, 0):
        left = [x for x in items if x["box"][2] < position]
        right = [x for x in items if x["box"][0] > position]
        if gap >= 2 * height and len(left) >= 2 and len(right) >= 2:
            return (split_columns(left, height, depth + 1, paragraph_mode)
                    + split_columns(right, height, depth + 1, paragraph_mode))
    for gap, position in whitespace_cuts(items, 1):
        if gap >= (.8 if paragraph_mode else .65) * height:
            top = [x for x in items if x["box"][3] < position]
            bottom = [x for x in items if x["box"][1] > position]
            if top and bottom:
                return (split_columns(top, height, depth + 1, paragraph_mode)
                        + split_columns(bottom, height, depth + 1, paragraph_mode))
    return [items]


def starts_item(text):
    """Chỉ giữ dấu thực sự được OCR đọc ra, không đoán hoặc thêm dấu bị mất."""
    if re.match(r"^\s*(?:[-+•●▪◦–—*·.]\s+|(?:\d+(?:\.\d+)*[.)]|[a-zA-Z][.)])\s+)", text):
        return True
    # OCR có thể dính đầu mục vào chữ hoặc đọc dấu chấm thành dấu phẩy/›.
    # Chỉ tách khi phần sau bắt đầu viết hoa; không sửa ký tự đã nhận dạng.
    marker = re.match(r"^\s*[a-zA-Z][.,)›]\s*(\S)", text)
    return bool(marker and marker.group(1).isupper())


def group_paragraphs(rows, items, height):
    """Ghép dòng liên tiếp trong cùng vùng bằng khoảng cách, lề và dấu đầu mục."""
    width = max(x["box"][2] for x in items) - min(x["box"][0] for x in items)
    paragraphs = []
    previous = None
    for row in rows:
        members = [item for item in items if item["id"] in row["line_ids"]]
        box = [min(x["box"][0] for x in members), min(x["box"][1] for x in members),
               max(x["box"][2] for x in members), max(x["box"][3] for x in members)]
        stripped = row["text"].lstrip()
        # Dòng tiếp viết thường/ngoặc thường là phần câu xuống hàng, dù lề đổi nhẹ.
        continuation = bool(stripped) and (stripped[0].islower() or stripped[0] in "(,;)")
        formula = (previous is not None and '=' in previous[1]
                   and bool(re.match(r'^[*×÷/+−-]\s*\d', stripped)))
        continuation |= formula
        # Tiêu đề ngắn đứng riêng; không coi dòng cuối câu ngắn là tiêu đề.
        heading = (2 <= len(row["text"].split()) <= 6 and box[2] - box[0] < .35 * width
                   and not continuation and not re.search(r"[.!?;:,]$", stripped))
        if paragraphs and paragraphs[-1]["is_list"] and not starts_item(row["text"]):
            # Dòng cuối ngắn của một đầu mục vẫn thuộc đầu mục đó.
            heading = False
        new_paragraph = (previous is None or (starts_item(row["text"]) and not formula)
                         or bool(inline_field(row["text"])) or heading)
        if previous is not None:
            old_box, old_text = previous
            gap = box[1] - old_box[3]
            # Dòng ngắn có thể là tiêu đề hoặc kết thúc đoạn; không nối sang đoạn sau.
            short_end = old_box[2] - old_box[0] < .65 * width and not continuation
            indent = box[0] - old_box[0]
            hanging_list = paragraphs[-1]["is_list"] and 0 <= indent <= 3 * height
            # Hộp ngang của dòng nghiêng có thể chồng nhau dù chữ không chồng.
            changed_margin = abs(indent) > .75 * height and not (hanging_list or continuation)
            new_paragraph |= (gap > .9 * height or short_end
                              or changed_margin
                              or short_label(old_text))
        if new_paragraph:
            paragraphs.append({"text": row["text"], "line_ids": list(row["line_ids"]),
                               "is_list": starts_item(row["text"]), "box": box[:]})
        else:
            paragraph = paragraphs[-1]
            # Giữ nguyên ký tự và dấu nối; chỉ thay xuống dòng bằng khoảng trắng.
            paragraph["text"] += " " + row["text"]
            paragraph["line_ids"].extend(row["line_ids"])
            paragraph["box"] = [min(paragraph["box"][0], box[0]), min(paragraph["box"][1], box[1]),
                                max(paragraph["box"][2], box[2]), max(paragraph["box"][3], box[3])]
        previous = box, row["text"]
    return paragraphs


def arrange_lines(lines, mode="auto"):
    if mode not in ("auto", "form", "columns", "plain"):
        raise ValueError("OCR layout phải là auto, form, columns hoặc plain.")
    items = prepare_items(lines)
    if any(len(x["box"]) != 4 or x["box"][2] <= x["box"][0] or x["box"][3] <= x["box"][1]
           for x in items):
        raise ValueError("Khung dòng OCR không hợp lệ.")
    if not items:
        return {"requested_mode": mode, "selected_mode": "plain", "text": "", "blocks": [], "fields": [], "warnings": []}
    height = statistics.median(x["box"][3] - x["box"][1] for x in items)
    # Mặc định đọc theo vùng; dấu hai chấm không đủ để suy ra toàn trang là form.
    selected = "regions" if mode == "auto" else mode
    blocks = (split_regions(items, height) if selected == "regions" else
              split_columns(items, height) if selected == "columns" else [items])
    output = []; block_results = []; fields = []
    for block_id, block in enumerate(blocks):
        rows = ([[x] for x in block] if selected == "plain" else
                region_rows(block, height) if selected == "regions" else collect_rows(block))
        text_rows = []; row_results = []
        for row in rows:
            parts = []; previous = None
            for index, item in enumerate(row):
                gap = 0 if previous is None else item["box"][0] - previous["box"][2]
                paired = (selected == "form" and previous is not None and short_label(previous["text"])
                          and gap >= -height * .2 and gap <= height * 12
                          and not short_label(item["text"]) and not inline_field(item["text"]))
                if previous is not None:
                    # Các ô độc lập vẫn cách nhau; chỉ nhãn-giá trị gần nhau dùng một dấu cách.
                    parts.append(" " if paired or gap < height else "  ")
                parts.append(item["text"])
                if paired:
                    fields.append({"label": previous["text"], "value": item["text"],
                                   "line_ids": [previous["id"], item["id"]],
                                   "association": "same_row_spatial_candidate"})
                inline = inline_field(item["text"])
                if selected == "form" and inline:
                    fields.append({"label": inline[1] + ":", "value": inline[2],
                                   "line_ids": [item["id"]], "association": "inline_colon_candidate"})
                previous = item
            text = "".join(parts)
            text_rows.append(text)
            row_results.append({"text": text, "line_ids": [x["id"] for x in row]})
        box = [min(x["box"][0] for x in block), min(x["box"][1] for x in block),
               max(x["box"][2] for x in block), max(x["box"][3] for x in block)]
        paragraphs = group_paragraphs(row_results, block, height) if selected == "regions" else []
        block_results.append({"id": block_id, "box": box, "rows": row_results, "paragraphs": paragraphs})
        output.append("\n\n".join(p["text"] for p in paragraphs) if selected == "regions" else "\n".join(text_rows))
    return {"requested_mode": mode, "selected_mode": selected, "text": "\n\n".join(output),
            "blocks": block_results, "fields": fields,
            "warnings": [] if selected == "plain" else ["layout_geometry_review"],
            "note": "Chia vùng theo khe cột cục bộ, tách tiêu đề bắc ngang; thứ tự hàng hiệu chỉnh độ nghiêng polygon. Không gom hai dòng chồng theo x. Hậu xử lý khung đã OCR, chưa dò viền ô/truyện hoặc hiểu bảng, không tự sửa chữ."}


def apply_layout(recognition, mode="auto"):
    """Giữ nguyên các dòng gốc, chỉ thay cách trình bày TXT."""
    result = dict(recognition)
    result["raw_text"] = recognition["text"]
    layout = arrange_lines(recognition["lines"], mode)
    result["text"] = layout["text"]
    result["layout"] = layout
    result["reading_order"] = "Geometry layout: " + layout["selected_mode"]
    result["warnings"] = list(dict.fromkeys(recognition["warnings"] + layout["warnings"]))
    return result
