from array import array
"""Các phép đo đơn giản dùng chung khi đánh giá OCR."""
import unicodedata


def normalize_text(text):
    # Giữ chữ hoa/thường và dấu câu, chỉ chuẩn hóa Unicode và khoảng trắng.
    return " ".join(unicodedata.normalize("NFC", text).split())


def edit_distance(first, second):
    # Số phép thêm, xóa hoặc thay ít nhất; dùng được với ký tự và từ.
    previous_row = list(range(len(second) + 1))
    for i in range(1, len(first) + 1):
        current_row = [i]
        for j in range(1, len(second) + 1):
            cost = 0 if first[i - 1] == second[j - 1] else 1
            current_row.append(min(previous_row[j] + 1, current_row[j - 1] + 1,
                                   previous_row[j - 1] + cost))
        previous_row = current_row
    return previous_row[-1]


def calculate_cer(reference, prediction):
    reference, prediction = normalize_text(reference), normalize_text(prediction)
    return edit_distance(reference, prediction) / len(reference) if reference else None


def calculate_wer(reference, prediction):
    reference, prediction = normalize_text(reference).split(), normalize_text(prediction).split()
    return edit_distance(reference, prediction) / len(reference) if reference else None


def character_edits(a, b):
    # Minimum edit distance. Deterministic tie break: diagonal, deletion, insertion.
    a, b = normalize_text(a), normalize_text(b)
    matrix = [array('H', range(len(b) + 1))]
    for i, char in enumerate(a, 1):
        prev = matrix[-1]
        row = array('H', [i])
        for j, other in enumerate(b, 1):
            row.append(min(prev[j]+1, row[-1]+1, prev[j-1]+(char != other)))
        matrix.append(row)
    i, j = len(a), len(b)
    while i or j:
        if i and j and matrix[i][j] == matrix[i-1][j-1]+(a[i-1] != b[j-1]):
            i -= 1
            j -= 1
            if a[i] != b[j]:
                yield a[i], b[j]
        elif i and matrix[i][j] == matrix[i-1][j]+1:
            i -= 1
            yield a[i], ''
        else:
            j -= 1
            yield '', b[j]


def vietnamese_error_group(a, b):
    if a.isdigit() or b.isdigit():
        return 'digit'
    if not a or not b:
        return 'other'
    x, y = (unicodedata.normalize('NFD', c) for c in (a, b))
    if x[0] != y[0]:
        return 'other'
    tones = '\u0300\u0301\u0303\u0309\u0323'
    return 'tone' if (
        ''.join(c for c in x if c not in tones) == ''.join(c for c in y if c not in tones)) else 'vowel'
