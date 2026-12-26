"""Kiểm tra không mất dòng, không trộn cột và không ghép sai hàng form."""
from pathlib import Path
import sys
import unittest
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/document_scanner'))
from ocr.layout import arrange_lines, apply_layout


def line(text, x, y, width=80, height=20):
    return {'text': text, 'box': [x, y, x + width, y + height]}


class LayoutTests(unittest.TestCase):
    def test_shared_fields_follow_both_header_columns(self):
        lines = [line('School', 0, 0, 150), line('Exam', 240, 0, 150),
                 line('Department', 0, 24, 150), line('Course', 240, 24, 150),
                 line('Time', 240, 48, 150), line('Name', 120, 86, 95),
                 line('Student ID', 120, 110, 95)]
        blocks = arrange_lines(lines)['blocks']
        self.assertEqual([i for b in blocks for row in b['rows'] for i in row['line_ids']],
                         [0, 2, 1, 3, 4, 5, 6])

    def test_form_keeps_value_on_label_row_without_stealing_next_row(self):
        lines = [line('John Doe', 180, 0), line('Name:', 0, 0),
                 line('Age:', 0, 40), line('21', 180, 40)]
        result = arrange_lines(lines, 'form')
        self.assertEqual(result['selected_mode'], 'form')
        self.assertEqual(result['text'], 'Name: John Doe\nAge: 21')
        self.assertEqual([x['value'] for x in result['fields']], ['John Doe', '21'])

    def test_two_columns_are_read_down_each_column(self):
        lines = [line('L1', 0, 0), line('R1', 300, 0), line('L2', 0, 28),
                 line('R2', 300, 28), line('L3', 0, 56), line('R3', 300, 56)]
        self.assertEqual(arrange_lines(lines, 'columns')['text'], 'L1\nL2\nL3\n\nR1\nR2\nR3')

    def test_title_above_columns_stays_before_both_columns(self):
        lines = [line('Heading', 0, 0, 400), line('L1', 0, 60),
                 line('R1', 300, 60), line('L2', 0, 90), line('R2', 300, 90)]
        self.assertEqual(arrange_lines(lines, 'columns')['text'], 'Heading\n\nL1\nL2\n\nR1\nR2')

    def test_no_lost_or_duplicated_lines_and_no_character_rewriting(self):
        lines = [line('Name:', 0, 0), line('J0hn?', 160, 0),
                 line('Name:', 0, 40), line('J0hn?', 160, 40)]
        for mode in ('auto', 'form', 'columns', 'plain'):
            result = arrange_lines(lines, mode)
            ids = [i for b in result['blocks'] for r in b['rows'] for i in r['line_ids']]
            self.assertEqual(sorted(ids), list(range(len(lines))))
            self.assertEqual(Counter(''.join(result['text'].split())),
                             Counter(''.join(x['text'] for x in lines).replace(' ', '')))

    def test_plain_keeps_raw_order_and_layout_does_not_mutate_raw_lines(self):
        lines = [line('Date:', 0, 0), line('2026', 180, 0)]
        details = {'text': 'Date:\n2026', 'lines': lines, 'warnings': []}
        result = apply_layout(details, 'form')
        self.assertEqual(result['text'], 'Date: 2026')
        self.assertEqual(result['raw_text'], details['text'])
        self.assertEqual(details['text'], 'Date:\n2026')
        self.assertEqual(arrange_lines(lines, 'plain')['text'], details['text'])

    def test_adjacent_field_labels_do_not_become_values(self):
        result = arrange_lines([line('Name:', 0, 0), line('Date:', 200, 0)], 'form')
        self.assertEqual(result['fields'], [])
        result = arrange_lines([line('Name:', 0, 0), line('Date: 2026', 200, 0)], 'form')
        self.assertEqual(len(result['fields']), 1)
        self.assertEqual(result['fields'][0]['label'], 'Date:')

    def test_inline_fields_and_empty_input(self):
        result = arrange_lines([line('Name: Jane', 0, 0), line('Date: 2026', 0, 40)], 'form')
        self.assertEqual(result['selected_mode'], 'form')
        self.assertEqual(result['fields'][0]['value'], 'Jane')
        self.assertEqual(arrange_lines([])['text'], '')

    def test_auto_reads_columns_without_colon_switching_to_form(self):
        lines = [line('Left: first', 0, 0, 150), line('Right: first', 300, 0, 150),
                 line('left continuation.', 0, 28, 145), line('right continuation.', 300, 28, 145)]
        result = arrange_lines(lines)
        self.assertEqual(result['selected_mode'], 'regions')
        self.assertEqual(result['text'], 'Left: first left continuation.\n\nRight: first right continuation.')

    def test_wrapped_bullets_merge_but_new_items_stay_separate(self):
        lines = [line('- First item continues', 0, 0, 300),
                 line('on the following line.', 25, 28, 270),
                 line('+ Second item continues', 0, 56, 300),
                 line('with its own text.', 25, 84, 270),
                 line('3. Third item', 0, 112, 290)]
        result = arrange_lines(lines)
        self.assertEqual(result['text'], '- First item continues on the following line.\n\n'
                         '+ Second item continues with its own text.\n\n3. Third item')

    def test_full_stop_does_not_split_every_sentence_into_paragraphs(self):
        result = arrange_lines([line('First sentence.', 0, 0, 300),
                                line('Next sentence continues', 0, 28, 300),
                                line('on another line.', 0, 56, 250)])
        self.assertEqual(result['text'], 'First sentence. Next sentence continues on another line.')

    def test_short_wrapped_list_tail_is_not_mistaken_for_heading(self):
        result = arrange_lines([line('- Nắm quy trình vận hành và phân', 0, 0, 500),
                                line('phối ra các nhà thuốc', 20, 28, 150),
                                line('+ Đầu mục tiếp theo', 0, 56, 450)])
        self.assertEqual(result['text'], '- Nắm quy trình vận hành và phân phối ra các nhà thuốc\n\n+ Đầu mục tiếp theo')

    def test_auto_heading_spans_columns_without_interleaving(self):
        result = arrange_lines([line('Heading', 0, 0, 450), line('Left first', 0, 40, 150),
                                line('Right first', 300, 40, 150), line('left next', 0, 68, 140),
                                line('right next', 300, 68, 140)])
        self.assertEqual(result['text'], 'Heading\n\nLeft first left next\n\nRight first right next')

    def test_overlapping_slanted_line_boxes_are_not_joined_as_one_row(self):
        # Hộp bao ngang cao vì dòng nghiêng, nhưng hai dòng vẫn chồng khoảng x.
        lines = [line('First long line', 0, 0, 400, 90),
                 line('Second long line', 0, 40, 400, 90),
                 line('Third line', 0, 80, 400, 90)]
        result = arrange_lines(lines)
        self.assertEqual([row['line_ids'] for b in result['blocks'] for row in b['rows']], [[0], [1], [2]])

    def test_heading_without_full_width_whitespace_does_not_block_columns(self):
        lines = [line('Heading across both columns', 0, 0, 450, 30)]
        for y in (24, 52, 80):
            lines += [line('Left', 0, y, 180), line('Right', 230, y, 180)]
        result = arrange_lines(lines)
        ids = [i for b in result['blocks'] for row in b['rows'] for i in row['line_ids']]
        self.assertEqual(ids, [0, 1, 3, 5, 2, 4, 6])

    def test_polygon_slope_corrects_order_of_unequal_length_lines(self):
        lines = [dict(text='First', polygon=[[0, 0], [400, -40], [400, -20], [0, 20]]),
                 dict(text='Second', polygon=[[0, 30], [800, -50], [800, -30], [0, 50]])]
        result = arrange_lines(lines)
        ids = [i for b in result['blocks'] for row in b['rows'] for i in row['line_ids']]
        self.assertEqual(ids, [0, 1])

    def test_separate_bullet_markers_do_not_become_a_column(self):
        lines = [line('-', 0, 0, 8), line('First item', 60, 0, 300),
                 line('+', 0, 30, 8), line('Second item', 60, 30, 300)]
        result = arrange_lines(lines)
        self.assertEqual(len(result['blocks']), 1)
        self.assertEqual([r['line_ids'] for r in result['blocks'][0]['rows']], [[0, 1], [2, 3]])

    def test_wrapped_sentence_with_outdent_is_one_paragraph(self):
        lines = [line('Dự trù thường quy của nhà thuốc và đảm bảo tồn kho (đối với hàng để tồn)',
                      275, 400, 1044, 46),
                 line('tồn <tồn tối thiểu, cần gọi hàng khi tồn kho = 1,5 tồn an toàn',
                      182, 438, 848, 50),
                 line('Bước 2: Dự trù', 84, 486, 238, 42)]
        result = arrange_lines(lines)
        self.assertEqual(result['blocks'][0]['paragraphs'][0]['line_ids'], [0, 1])
        self.assertIn('hàng để tồn) tồn <tồn', result['text'])
        self.assertIn('\n\nBước 2:', result['text'])

    def test_letter_subheading_stays_separate_without_changing_characters(self):
        for marker in ('a›', 'a,', 'a.', 'a)'):
            with self.subTest(marker=marker):
                heading = marker + 'Công việc của kho:'
                result = arrange_lines([
                    line('1. Báo cáo làm việc tại kho', 0, 0, 400),
                    line(heading, 0, 28, 300),
                    line('Nhận hàng từ nhà cung cấp', 0, 56, 400)])
                self.assertIn('tại kho\n\n' + heading, result['text'])
                self.assertEqual([i for b in result['blocks'] for p in b['paragraphs']
                                  for i in p['line_ids']], [0, 1, 2])

    def test_lowercase_comma_expression_remains_a_continuation(self):
        result = arrange_lines([line('Xét các giá trị', 0, 0, 400),
                                line('a,b thuộc tập hợp đã cho', 0, 28, 350)])
        self.assertEqual(result['text'], 'Xét các giá trị a,b thuộc tập hợp đã cho')

    def test_short_lowercase_tail_is_joined_and_next_heading_is_separate(self):
        result = arrange_lines([line('Dựa vào các yếu tố để', 0, 0, 400),
                                line('đưa ra dự trù', 0, 28, 100),
                                line('Kho Xuất', 0, 56, 100),
                                line('Nội dung mới', 0, 84, 400)])
        self.assertIn('Dựa vào các yếu tố để đưa ra dự trù\n\nKho Xuất', result['text'])

    def test_formula_wrapping_does_not_become_a_bullet(self):
        result = arrange_lines([line('Số lượng dự trù = Tốc độ tiêu thụ', 0, 0, 400),
                                line('* 3 + số lượng duyệt gọi', 0, 28, 300)])
        self.assertEqual(result['text'], 'Số lượng dự trù = Tốc độ tiêu thụ * 3 + số lượng duyệt gọi')

    def test_paragraph_break_and_heading_and_all_line_ids(self):
        lines = [line('Heading', 0, 0, 110), line('Paragraph starts', 0, 30, 300),
                 line('and continues.', 0, 58, 280), line('New paragraph', 0, 110, 300)]
        result = arrange_lines(lines)
        self.assertEqual(result['text'], 'Heading\n\nParagraph starts and continues.\n\nNew paragraph')
        ids = [i for b in result['blocks'] for p in b['paragraphs'] for i in p['line_ids']]
        self.assertEqual(sorted(ids), list(range(len(lines))))


if __name__ == '__main__':
    unittest.main()
