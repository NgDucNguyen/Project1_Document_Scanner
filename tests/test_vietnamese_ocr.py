"""Giữ dấu trên crop màu và không thay dòng lỗi bằng bản OCR thiếu dấu."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/document_scanner'))
from ocr import vietnamese
import pipeline


class VietnameseTests(unittest.TestCase):
    def test_marker_requires_matching_neighbors_in_same_column(self):
        def row(text, y, x=0):
            return dict(text=text, recognition_preparation={},
                        polygon=[[x,y],[x+300,y],[x+300,y+20],[x,y+20]])

        for previous, following, offset, expected in [
            ("7.", "9.", 0, "8."), ("6.", "9.", 0, "s"),
            ("7.", "9.", 120, "s"), ("7.", "9)", 0, "s"), ("7.", "10.", 0, "s"),
        ]:
            with self.subTest(previous=previous, following=following, offset=offset):
                middle = row("s Đánh chỉ mục 2026", 30)
                middle["recognition_preparation"]["marker_review"] = dict(
                    original="s", replacement="8.", accepted=False)
                vietnamese.check_marker_sequence([
                    row(following + " Tiếp", 60, offset), middle, row(previous + " Trước", 0)])
                self.assertEqual(middle["text"], expected + " Đánh chỉ mục 2026")

    def test_marker_needs_ocr_evidence(self):
        crop = np.full((60, 400, 3), 220, np.uint8)
        def review(old, candidate, score, prefix, repeats=1):
            best = dict(words=[(old, 70)])
            options = [best] + [dict(words=[(candidate, score)]) for _ in range(repeats)]
            return vietnamese.review_marker(old + " Nội dung", best, options, crop,
                                             lambda image, psm: dict(text=prefix))

        self.assertEqual(review("s", "8.", 91, "8. Đánh")["replacement"], "8.")
        self.assertIsNone(review("s", "8.", 74, "8. Đánh"))
        self.assertIsNone(review("s", "8.", 91, "s Đánh"))
        self.assertIsNone(review("5", "5.", 67, "5 Tạo", 2))
        self.assertIsNotNone(review("5", "5.", 67, "5. Tạo"))
        self.assertIsNotNone(review("1.", "3.", 75, "", 2))
        self.assertIsNone(review("2026", "3.", 95, "3."))

    def test_shadow_normalization_preserves_ink_and_skips_uniform_page(self):
        gray = np.tile(np.linspace(120, 235, 320, dtype=np.uint8), (40, 1))
        gray[10:30, 60:64] = 35
        crop = cv2.copyMakeBorder(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), 12, 12, 12, 12,
                                  cv2.BORDER_CONSTANT, value=(255, 255, 255))
        result, info = vietnamese.balance_shadow(crop, 205)
        self.assertIsNotNone(info)
        self.assertEqual(result.shape, crop.shape)
        self.assertGreater(result[30, 52, 0], 230)
        self.assertLess(result[30, 73, 0], 100)
        plain = np.full_like(crop, 210)
        self.assertIs(vietnamese.balance_shadow(plain, 205)[0], plain)

    def test_projection_recovers_missing_line_only_once(self):
        image = np.full((180, 650, 3), 230, np.uint8)
        def line(y, number):
            return dict(line_id=number, polygon=[[10,y-28],[635,y-28],[635,y+28],[10,y+28]])
        top, middle, bottom = line(40, 0), line(85, 1), line(130, 2)
        for y in (40, 130):
            cv2.putText(image, "DOCUMENT TEXT " * 3, (15, y+10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,0), 2)
        self.assertEqual(vietnamese.recover_lines(image, [top, bottom]), [top, bottom])
        cv2.putText(image, "SECOND LINE " * 3, (15, 95), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,0), 2)
        rows = vietnamese.recover_lines(image, [top, bottom])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["detection"], "horizontal_projection")
        self.assertLess(rows[1]["box"][1], 85)
        self.assertGreater(rows[1]["box"][3], 85)
        existing = [top, bottom, middle]
        self.assertEqual(vietnamese.recover_lines(image, existing), existing)

    def setUp(self):
        # Giả lập bộ đọc exe để kiểm tra cả trên máy không cài DLL.
        backend = patch.object(vietnamese, "tesseract_library", return_value=None)
        backend.start()
        self.addCleanup(backend.stop)

    def test_word_consensus_keeps_numbers_and_layout(self):
        first = dict(text="• thử  việc 2026", words=[("•", 90), ("thử", 76), ("việc", 99), ("2026", 40)])
        second = dict(text="• thứ việc 2025", words=[("•", 90), ("thứ", 80), ("việc", 99), ("2025", 99)])
        text, changes = vietnamese.merge_readings(first, [first, second, second])
        self.assertEqual(text, "• thứ  việc 2026")
        self.assertEqual(len(changes), 1)
        self.assertEqual(vietnamese.merge_readings(first, [first, second])[0], first["text"])

    def test_weak_word_triggers_retry_and_matching_second_read_stops(self):
        core = np.full((35, 200, 3), 255, np.uint8)
        cv2.putText(core, "TEST TEST", (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,0), 2)
        crop = cv2.copyMakeBorder(core, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=(255,255,255))
        line = dict(text=None, confidence=None)
        for minimum, expected in [(79, 2), (80, 1)]:
            def read(image, mode):
                return dict(text="test", mean_word_confidence=93, words=[dict(text="test", confidence=minimum)])
            result = vietnamese.recognize_line(line, crop, 255, lambda _: read, None, None, True)
            self.assertEqual(result["recognition_preparation"]["attempts"], expected)

    def test_uppercase_route_protects_short_titles_and_mixed_case(self):
        self.assertFalse(vietnamese.uppercase_candidate("BÁO CÁO THỬ VIỆC"))
        self.assertFalse(vietnamese.uppercase_candidate("Nội dung tài liệu tiếng Việt"))
        self.assertTrue(vietnamese.uppercase_candidate("ĐẠI HỌC BÁCH KHOA HÀ NỘI"))

    def test_uppercase_review_preserves_numbers_and_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "image.png"
            cv2.imwrite(str(path), np.full((70, 220, 3), 240, np.uint8))
            line = dict(text="", confidence=0, polygon=[[0,0],[210,0],[210,60],[0,60]])
            original = "ĐẠI HỌC BÁCH KHOA HÀ NỔI 20+3"
            fixed = original.replace("NỔI", "NỘI")
            for candidate in (fixed, fixed.replace("+", "1"), fixed.replace("KHOA", "KHA")):
                with patch.dict("os.environ", OCR_VIE_UPPERCASE_DIR=tmp), \
                        patch.object(vietnamese, "check_model", return_value=path), \
                        patch.object(vietnamese, "UPPERCASE_SHA256", vietnamese.hashlib.sha256(path.read_bytes()).hexdigest()), \
                        patch.object(vietnamese, "recognize_image", side_effect=[
                            dict(text=t, mean_word_confidence=95) for t in (original, candidate)]):
                    row = vietnamese.recognize_vietnamese_lines(path, [line])[0]
                self.assertEqual(row["text"], fixed if candidate == fixed else original)
                self.assertEqual(row["recognition_preparation"]["uppercase_review"]["accepted"], candidate == fixed)

    def test_ngram_uses_local_context_and_preserves_layout(self):
        model = {"variants": {"rang": ["rằng", "ràng"]},
                 "counts": {"rõ ràng": 12}, "association": {"rõ ràng": .7}}
        text = "• rõ rằng 365\n\nrõ\nrằng\nrõ Rằng\nrõ rằng_1"
        changes = vietnamese.suggest_accents(text, model)
        self.assertEqual(len(changes), 1)
        self.assertEqual(vietnamese.apply_suggestions(text, changes),
                         text.replace("rõ rằng 365", "rõ ràng 365"))
        model["association"]["rõ ràng"] = .01
        self.assertEqual(vietnamese.suggest_accents(text, model), [])

    def test_quantity_pattern_preserves_brackets_and_other_numbers(self):
        prefix = "Mua 20+3, mua 4+1 mua 10+2. [mua 5+] [0, 10] SKU5+] 6+] "
        text = prefix + "mua 8+] A\nMua 7+] B"
        changes = vietnamese.suggest_quantity_digits(text)
        self.assertEqual(vietnamese.apply_suggestions(text, changes),
                         prefix + "mua 8+1 A\nMua 7+1 B")

    def test_quantity_pattern_needs_repeated_evidence_on_this_page(self):
        for text in ("mua 3+] mua 4+]", "mua 1+1 mua 2+2 mua 3+3 mua 4+]",
                     "mua 1+3 mua 2+2 mua 3+3 mua 4+] mua 5+]"):
            self.assertEqual(vietnamese.suggest_quantity_digits(text), [])

    def test_context_does_not_choose_between_close_candidates(self):
        model = {"variants": {"thu": ["thủ", "thử", "thứ"]},
                 "counts": {"thử việc": 12, "thứ việc": 10},
                 "association": {"thử việc": .7, "thứ việc": .6}}
        self.assertEqual(vietnamese.suggest_accents("thủ việc", model), [])

    def test_tone_comparison_does_not_allow_new_letters_or_punctuation(self):
        self.assertTrue(vietnamese.same_base_letters('THỦ VIỆC', 'THỬ VIỆC'))
        self.assertFalse(vietnamese.same_base_letters('THỦ VIỆC', 'THƯA VIỆC'))
        self.assertFalse(vietnamese.same_base_letters('Họ tên:', 'Họ tên'))
        self.assertFalse(vietnamese.same_base_letters('Đỗ', 'Dỗ'))

    def test_blank_heading_has_no_normalized_candidate(self):
        self.assertIsNone(vietnamese.normalize_heading_crop(np.full((60, 150, 3), 255, np.uint8)))

    def test_heading_retry_changes_only_tone_with_clear_score_gain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.png'
            image=np.full((70,220,3),240,np.uint8)
            cv2.putText(image,'TEST',(15,40),cv2.FONT_HERSHEY_SIMPLEX,1,(0,0,0),2)
            cv2.imwrite(str(path),image)
            lines=[{'text':'THU','confidence':.8,'polygon':[[0,0],[210,0],[210,60],[0,60]]}]
            for candidate,score,expected in [('THỬ',93,'THỬ'),('THƯA',99,'THỦ'),('THỬ',84,'THỦ')]:
                with self.subTest(candidate=candidate,score=score), patch.object(vietnamese,'check_model'), \
                        patch.object(vietnamese,'recognize_image',side_effect=[
                            {'text':'THỦ','mean_word_confidence':82},
                            {'text':candidate,'mean_word_confidence':score}]) as reader:
                    row=vietnamese.recognize_vietnamese_lines(path,lines)[0]
                self.assertEqual(row['text'],expected)
                self.assertEqual(reader.call_count,2)
                self.assertTrue(row['recognition_preparation']['heading_retry'])
                self.assertEqual(row['recognition_psm'],7)

    def test_heading_retry_skips_confident_or_mixed_case_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.png'
            cv2.imwrite(str(path),np.full((70,220,3),240,np.uint8))
            lines=[{'text':'text','confidence':.8,'polygon':[[0,0],[210,0],[210,60],[0,60]]}]
            for text,score in [('THỬ',95),('thử việc',50)]:
                with patch.object(vietnamese,'check_model'), patch.object(vietnamese,'recognize_image',
                        return_value={'text':text,'mean_word_confidence':score}) as reader:
                    row=vietnamese.recognize_vietnamese_lines(path,lines)[0]
                self.assertEqual(reader.call_count,1)
                self.assertFalse(row['recognition_preparation']['heading_retry'])

    def test_custom_model_requires_explicit_path_and_keeps_default_hash_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); model=folder/'vie.traineddata'
            model.write_bytes(b'custom-model-for-routing-test')
            with patch.object(vietnamese,'MODEL_DIR',folder):
                with self.assertRaises(ValueError):
                    vietnamese.check_model()
                self.assertEqual(vietnamese.check_model(folder),model)
            with self.assertRaises(FileNotFoundError):
                vietnamese.check_model(folder/'missing')

    def test_custom_model_reaches_line_recognizer_without_changing_crop_or_psm(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); path=folder/'input.png'
            cv2.imencode('.png',np.full((50,150,3),255,np.uint8))[1].tofile(path)
            lines=[{'text':'Thu','confidence':.9,'polygon':[[0,0],[140,0],[140,40],[0,40]]}]
            with patch.object(vietnamese,'check_model') as check, \
                    patch.object(vietnamese,'recognize_image',return_value={'text':'THỦ','mean_word_confidence':90}) as reader:
                result=vietnamese.recognize_vietnamese_lines(path,lines,model_dir=folder)
            check.assert_called_once_with(folder)
            self.assertEqual(reader.call_args.kwargs['tessdata_dir'],folder)
            self.assertEqual(reader.call_args.kwargs['psm'],7)
            self.assertEqual(result[0]['text'],'THỦ')
            self.assertEqual(result[0]['recognizer'],'tesseract_vie_custom')

    def test_line_crop_keeps_color_and_adds_white_border(self):
        image = np.full((80, 160, 3), (220, 230, 245), np.uint8)
        cv2.circle(image, (60, 25), 2, (80, 40, 20), -1)  # Dấu nhỏ phía trên chữ.
        crop = vietnamese.crop_text_line(image, [[10, 10], [140, 10], [140, 60], [10, 60]])
        self.assertEqual(crop.shape, (74, 154, 3))
        self.assertTrue(np.all(crop[:12] == 255))
        self.assertLess(crop[20:35, 50:70, 0].min(), 100)
        self.assertFalse(np.array_equal(crop[:, :, 0], crop[:, :, 2]))

    def test_gray_background_omits_only_artificial_border_and_preserves_marks(self):
        core = np.full((24, 160, 3), (145, 150, 155), np.uint8)
        core[1:3, 30:32] = 0  # Dấu rời gần mép trên không được cắt theo biên nét.
        padded = cv2.copyMakeBorder(core, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=(255,255,255))
        actual, info = vietnamese.prepare_line_border(padded)
        np.testing.assert_array_equal(actual, core)
        self.assertEqual(info['pixels'], 0)
        self.assertEqual(info['method'], 'no_border_gray_background')

    def test_light_background_retains_existing_border(self):
        core = np.full((30, 100, 3), 240, np.uint8)
        padded = cv2.copyMakeBorder(core, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=(255,255,255))
        actual, info = vietnamese.prepare_line_border(padded)
        np.testing.assert_array_equal(actual, padded)
        self.assertEqual(info['pixels'], 12)

    def test_dark_line_on_light_page_does_not_change_existing_policy(self):
        core = np.full((30,100,3),150,np.uint8)
        padded = cv2.copyMakeBorder(core,12,12,12,12,cv2.BORDER_CONSTANT,value=(255,255,255))
        actual, info = vietnamese.prepare_line_border(padded, page_gray=200)
        np.testing.assert_array_equal(actual,padded)
        self.assertEqual(info['pixels'],12)

    def test_normalize_unpadded_short_heading_keeps_upper_and_lower_marks(self):
        core = np.full((24, 160, 3), 160, np.uint8)
        core[1:3, 40:43] = 0
        core[7:18, 35:48] = 0
        core[21:23, 40:43] = 0
        result = vietnamese.normalize_heading_crop(core, border=0)
        self.assertIsNotNone(result)
        self.assertEqual(result.shape[0], 32)
        self.assertLess(result[:5].min(), 50)
        self.assertLess(result[-5:].min(), 50)

    def test_vietnamese_nfc_and_empty_line_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'input.png'
            cv2.imencode('.png', np.full((100, 200, 3), 255, np.uint8))[1].tofile(path)
            lines = [{'text': 'Ho ten', 'confidence': .9, 'polygon': [[0,0],[190,0],[190,40],[0,40]]},
                     {'text': 'Viec', 'confidence': .9, 'polygon': [[0,50],[190,50],[190,90],[0,90]]}]
            with patch.object(vietnamese, 'check_model'), patch.object(vietnamese, 'recognize_image', side_effect=[
                    {'text': 'Thi\u0323\n', 'mean_word_confidence': 85},
                    {'text': '', 'mean_word_confidence': None},
                    {'text': '', 'mean_word_confidence': None}]) as reader:
                output = vietnamese.recognize_vietnamese_lines(path, lines)
            self.assertEqual(output[0]['text'], 'Thị')
            self.assertEqual(output[1]['text'], '')
            self.assertEqual(output[1]['rapidocr_text_before_vie'], 'Viec')
            self.assertEqual(reader.call_args_list[0].kwargs['psm'], 7)
            self.assertEqual(reader.call_args.kwargs['psm'], 13)
            self.assertEqual(output[1]['recognition_psm'], 13)

    def test_vie_pipeline_keeps_color_preparation_and_records_real_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp); image = folder / 'input.png'
            cv2.imencode('.png', np.full((100,150,3), 240, np.uint8))[1].tofile(image)
            details = {'text':'Họ tên: Đỗ Thị', 'engine':'rapidocr_detection_tesseract_vie',
                       'lines':[{'text':'Họ tên: Đỗ Thị','box':[10,10,140,40]}],
                       'words':[], 'word_count':4, 'mean_word_confidence':None,
                       'low_confidence_word_count':None,'warnings':[], 'confidence_note':'not accuracy',
                       'coordinate_space':'OCR input','reading_order':'line order'}
            with patch.object(pipeline, 'OUTPUT_ROOT', folder/'output'), \
                    patch.object(pipeline, 'recognize_rapidocr', return_value=details) as reader:
                text = pipeline.process_image(image, 'vie', input_type='scan')
            self.assertIn('Đỗ Thị', text)
            self.assertEqual(reader.call_args.kwargs['language'], 'vie')
            result = next((folder/'output').iterdir())
            metadata = json.loads((result/'metadata.json').read_text(encoding='utf-8'))
            self.assertEqual(metadata['ocr_backend'], 'rapidocr_detection_tesseract_vie')
            self.assertTrue(metadata['ocr_preparation']['applied'])


if __name__ == '__main__':
    unittest.main()
