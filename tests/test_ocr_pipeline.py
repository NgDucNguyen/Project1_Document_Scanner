"""Kiểm tra cách nối scanner với OCR cho ảnh chụp và ảnh đã nắn."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np


WORKSPACE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE / "src" / "document_scanner"))
import pipeline
from scanner import content_scan, scan_image


class OcrPipelineTests(unittest.TestCase):
    def test_grid_preserves_even_page_and_resize_geometry(self):
        image = np.full((480, 400, 3), 205, np.uint8)
        image[320:] = 150
        baseline, info = pipeline.prepare_ocr_image(image)
        scan, grid = pipeline.balance_grid(image)
        same, prepared = pipeline.prepare_ocr_image(scan)
        self.assertFalse(grid['applied'])
        np.testing.assert_array_equal(same, baseline)
        image[320:] = 145
        scan, grid = pipeline.balance_grid(image)
        brighter, prepared = pipeline.prepare_ocr_image(scan)
        self.assertTrue(grid['applied'])
        self.assertEqual(prepared['T_scan_to_ocr'], info['T_scan_to_ocr'])
        self.assertGreater(brighter[-32, 32, 0], 145)
        self.assertEqual(image[-1, 0, 0], 145)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=WORKSPACE, prefix="test_ocr_")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.image_path = self.root / "input.png"
        self.image = np.full((40, 60, 3), 255, np.uint8)
        self.assertTrue(cv2.imwrite(str(self.image_path), self.image))
        # Các test nối luồng dùng ảnh trắng nhỏ; kiểm tra chất lượng thật ở test_scan_appearance.
        quality = patch.object(scan_image, "assess_document", return_value={
            "accepted": True, "reasons": [], "warnings": [], "metrics": {},
        })
        quality.start()
        self.addCleanup(quality.stop)

    def process_image(self, *args, **kwargs):
        # Existing tests exercise the retained Tesseract branch explicitly.
        kwargs.setdefault("ocr_engine", "tesseract")
        return pipeline.process_image(*args, **kwargs)

    def test_detailed_ocr_uses_separate_image_and_preserves_coordinate_transform(self):
        details = {"text": "Hello", "words": [], "lines": [], "word_count": 1,
                   "mean_word_confidence": 40.0, "low_confidence_word_count": 1,
                   "warnings": ["ocr_low_confidence_words_review"],
                   "confidence_note": "not accuracy", "coordinate_space": "OCR input",
                   "reading_order": "Tesseract"}
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document") as detector, \
                patch.object(pipeline, "recognize_image", return_value=details):
            self.process_image(self.image_path, "funsd_eng", input_type="scan")
        detector.assert_not_called()
        output = next((self.root / "output").iterdir())
        scan = cv2.imread(str(output / "scan.png"))
        np.testing.assert_array_equal(scan, self.image)
        self.assertTrue((output / "ocr_input.png").is_file())
        ocr = json.loads((output / "ocr.json").read_text(encoding="utf-8"))
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(ocr["input_image"], "ocr_input.png")
        self.assertTrue(metadata["review_recommended"])
        np.testing.assert_allclose(np.array(metadata["T_source_to_ocr"]) @ [0, 0, 1], [12, 12, 1])

    def test_scanned_input_skips_detector_and_records_configuration(self):
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document") as detect, \
                patch.object(pipeline, "recognize_image", return_value="Hello") as recognize:
            result = self.process_image(self.image_path, "eng", input_type="scan", psm=6)
        self.assertEqual(result, "Hello")
        detect.assert_not_called()
        self.assertEqual(recognize.call_args.kwargs["psm"], 6)
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["input_type"], "scan")
        self.assertEqual(metadata["scanner_status"], "already_scanned")
        self.assertEqual(metadata["psm"], 6)
        self.assertEqual((output / "text.txt").read_text(encoding="utf-8"), "Hello")
        np.testing.assert_array_equal(cv2.imread(str(output / "scan.png")), self.image)

    def test_photo_runs_detector_and_warp_before_ocr(self):
        corners = np.array([[5, 5], [55, 5], [55, 35], [5, 35]], np.float32)
        detection = {"status": "ok", "corners": corners, "warnings": []}
        matrix = np.eye(3)
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document", return_value=detection) as detect, \
                patch.object(scan_image, "build_scan", return_value=(self.image, matrix, matrix)) as warp, \
                patch.object(scan_image, "page_crop_seems_wrong", return_value=(False, {})), \
                patch.object(pipeline, "recognize_image", return_value="Hello"):
            result = self.process_image(self.image_path, "eng")
        self.assertEqual(result, "Hello")
        detect.assert_called_once()
        warp.assert_called_once()
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["input_type"], "photo")
        self.assertEqual(metadata["corners_original"], corners.tolist())
        self.assertEqual(metadata["H_source_to_warp"], matrix.tolist())

    def test_custom_model_directory_reaches_ocr_and_metadata(self):
        model_dir = self.root / "models"
        model_dir.mkdir()
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(pipeline, "recognize_image", return_value="Hello") as recognize:
            self.process_image(self.image_path, "funsd_eng", input_type="scan", tessdata_dir=model_dir)
        self.assertEqual(recognize.call_args.kwargs["tessdata_dir"], model_dir)
        self.assertEqual(recognize.call_args.args[1], "funsd_eng")
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["tessdata_dir"], str(model_dir.resolve()))

    def test_auto_requires_local_model_and_standard_can_be_forced(self):
        model_dir = self.root / "models"
        model_dir.mkdir()
        (model_dir / "funsd_eng.traineddata").touch()
        self.assertEqual(pipeline.choose_ocr_model("eng", None, "auto", model_dir), ("funsd_eng", model_dir))
        self.assertEqual(pipeline.choose_ocr_model("eng", None, "standard", model_dir), ("eng", None))
        self.assertEqual(pipeline.choose_ocr_model("vie", None, "auto", model_dir), ("vie", None))
        (model_dir / "funsd_eng.traineddata").unlink()
        with self.assertRaises(ValueError):
            pipeline.choose_ocr_model("eng", None, "auto", model_dir)
        with self.assertRaises(ValueError):
            pipeline.choose_ocr_model("eng", None, "funsd", model_dir)

    def test_funsd_model_uses_one_default_psm_and_records_it(self):
        model_dir = self.root / "models"
        model_dir.mkdir()
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(pipeline, "recognize_image", return_value="Hello") as recognize:
            self.process_image(self.image_path, "funsd_eng", input_type="scan", tessdata_dir=model_dir)
        self.assertEqual(recognize.call_args.kwargs["psm"], 11)
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["psm"], 11)

    def test_missing_corners_stops_before_ocr(self):
        detection = {"status": "no_candidate", "corners": None, "warnings": []}
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content", return_value=None), \
                patch.object(pipeline, "recognize_image") as recognize:
            with self.assertRaisesRegex(ValueError, "Không tìm được khung"):
                self.process_image(self.image_path, "eng")
        recognize.assert_not_called()
        self.assertFalse((self.root / "output").exists())

    def test_missing_corners_uses_content_crop_before_ocr(self):
        detection = {"status": "no_candidate", "corners": None, "warnings": []}
        details = {"rotation_degrees": -7.0, "box_in_rotated_image": [2, 2, 40, 30]}
        transform = np.eye(3)
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content", return_value=(self.image, transform, details)) as crop, \
                patch.object(scan_image, "build_scan") as warp, \
                patch.object(pipeline, "recognize_image", return_value="Hello"):
            self.assertEqual(self.process_image(self.image_path, "eng"), "Hello")
        crop.assert_called_once()
        warp.assert_not_called()
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["scanner_status"], "content_fallback")
        self.assertEqual(metadata["page_detector_status"], "no_candidate")
        self.assertIn("content_bounds_not_page", metadata["warnings"])
        self.assertIsNone(metadata["corners_original"])
        self.assertIsNone(metadata["H_source_to_warp"])
        self.assertEqual(metadata["content_detection"], details)

    def test_suspect_page_crop_uses_content_fallback(self):
        corners = np.array([[5, 5], [55, 5], [55, 35], [5, 35]], np.float32)
        detection = {"status": "ok", "corners": corners, "warnings": []}
        transform = np.eye(3)
        details = {"rotation_degrees": 0, "box_in_rotated_image": [0, 0, 60, 40]}
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "build_scan", return_value=(self.image, transform, transform)), \
                patch.object(scan_image, "page_crop_seems_wrong", return_value=(True, {"scan_reliable_characters": 1})), \
                patch.object(scan_image, "crop_content", return_value=(self.image, transform, details)), \
                patch.object(pipeline, "recognize_image", return_value="Text"):
            self.process_image(self.image_path, "eng")
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["scanner_status"], "content_fallback")
        self.assertEqual(metadata["page_detector_status"], "ok")
        self.assertEqual(metadata["rejected_page_corners"], corners.tolist())
        self.assertIsNone(metadata["corners_original"])
        self.assertIn("page_crop_text_mismatch", metadata["warnings"])

    def test_unicode_image_path_and_optional_reference(self):
        image_path = self.root / "ảnh tài liệu.png"
        image_path.write_bytes(self.image_path.read_bytes())
        reference = self.root / "văn bản chuẩn.txt"
        reference.write_text("Hello there\n", encoding="utf-8-sig")
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(pipeline, "recognize_image", return_value="Hello world"):
            self.process_image(image_path, "eng", input_type="scan", reference_path=reference)
        output = next((self.root / "output").iterdir())
        result = json.loads((output / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(result["reference_words"], 2)
        self.assertEqual(result["word_errors"], 1)
        self.assertEqual(result["wer"], 0.5)
        self.assertEqual(result["reference_characters"], 11)
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["reference_file"], str(reference.resolve()))

    def test_empty_reference_stops_before_ocr(self):
        reference = self.root / "empty.txt"
        reference.write_text("  \n", encoding="utf-8")
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(pipeline, "recognize_image") as recognize:
            with self.assertRaisesRegex(ValueError, "văn bản chuẩn đang rỗng"):
                self.process_image(self.image_path, "eng", input_type="scan", reference_path=reference)
        recognize.assert_not_called()
        self.assertFalse((self.root / "output").exists())

    def test_content_crop_uses_word_positions_and_real_transform(self):
        image = np.full((300, 400, 3), 255, np.uint8)
        words = [
            {"text": "First", "box": [60, 80, 100, 100], "confidence": 90},
            {"text": "second", "box": [120, 80, 180, 100], "confidence": 90},
            {"text": "third", "box": [60, 120, 100, 140], "confidence": 90},
            {"text": "x", "box": [350, 270, 360, 280], "confidence": 20},
        ]
        with patch.object(content_scan, "estimate_text_angle", return_value=0), \
                patch.object(content_scan, "recognize_word_boxes", return_value=words):
            cropped, transform, details = content_scan.crop_content(image, "eng")
        self.assertEqual(details["box_in_rotated_image"], [45, 65, 195, 155])
        self.assertEqual(details["content_box_area_ratio"], 0.1125)
        self.assertEqual(cropped.shape, (90, 150, 3))
        np.testing.assert_array_equal(transform @ [45, 65, 1], [0, 0, 1])

    def test_broad_content_crop_warns_user_to_review(self):
        detection = {"status": "no_candidate", "corners": None, "warnings": []}
        details = {"rotation_degrees": 0, "content_box_area_ratio": 0.9}
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content", return_value=(self.image, np.eye(3), details)), \
                patch.object(pipeline, "recognize_image", return_value="Text"):
            self.process_image(self.image_path, "eng")
        output = next((self.root / "output").iterdir())
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertIn("content_frame_broad", metadata["warnings"])
        self.assertTrue(metadata["review_recommended"])

    def test_content_crop_refuses_when_not_enough_words_found(self):
        with patch.object(content_scan, "recognize_word_boxes", return_value=[]):
            self.assertIsNone(content_scan.crop_content(self.image, "eng"))

    def test_content_crop_rejects_rotation_that_loses_words(self):
        image = np.full((300, 400, 3), 255, np.uint8)
        words = [{"text": text, "box": [x, 80, x + 35, 100], "confidence": 90}
                 for x, text in ((50, "one"), (100, "two"), (150, "three"))]
        with patch.object(content_scan, "estimate_text_angle", return_value=8), \
                patch.object(content_scan, "find_text_words", side_effect=[words, []]):
            _, _, details = content_scan.crop_content(image, "eng")
        self.assertEqual(details["rotation_degrees"], 0)
        self.assertEqual(details["proposed_rotation_degrees"], 8)

    def test_page_crop_check_detects_missing_text(self):
        few = [{"text": "Hi", "box": [0, 0, 10, 10], "confidence": 90}]
        many = [{"text": "Reliable", "box": [0, 0, 10, 10], "confidence": 90}] * 6
        with patch.object(content_scan, "find_text_words", side_effect=[few, many]):
            suspect, details = content_scan.page_crop_seems_wrong(self.image, self.image, "eng")
        self.assertTrue(suspect)
        self.assertEqual(details["scan_reliable_characters"], 2)
        self.assertEqual(details["source_reliable_characters"], 48)

    def test_largest_cluster_excludes_separate_surrounding_text(self):
        image = np.full((500, 700, 3), 255, np.uint8)
        main = [{"text": "main", "box": [x, y, x + 40, y + 20], "confidence": 90}
                for y in (100, 140, 180) for x in (300, 360, 420)]
        side = [{"text": "side", "box": [30, y, 70, y + 20], "confidence": 90}
                for y in (250, 290, 330)]
        with patch.object(content_scan, "estimate_text_angle", return_value=0), \
                patch.object(content_scan, "find_text_words", return_value=main + side):
            cropped, transform, details = content_scan.crop_content(image, "eng")
        self.assertEqual(details["box_in_rotated_image"], [285, 85, 475, 215])
        self.assertEqual(len(details["region_selection"]["candidates"]), 2)
        self.assertEqual(details["region_selection"]["selected"]["word_count"], 9)
        self.assertFalse(details["region_selection"]["ambiguous"])
        self.assertEqual(cropped.shape, (130, 190, 3))
        np.testing.assert_array_equal(transform @ [285, 85, 1], [0, 0, 1])

    def test_page_crop_checks_clipped_main_box_even_when_lots_of_text_remains(self):
        image = np.full((200,300,3),255,np.uint8)
        words = [{'text':'Document content line', 'confidence':90,'box':[x,20,x+30,40]}
                 for x in (5,80,140)]
        reader = lambda *args: words
        region = {'selected':{'box':[0,0,200,80]}}
        matrix = np.array([[1,0,-50],[0,1,0],[0,0,1]],dtype=float)
        with patch.object(content_scan,'select_content_region',return_value=region):
            suspect, info = content_scan.page_crop_seems_wrong(image,image,'eng',
                                                               text_reader=reader,source_to_scan=matrix)
        self.assertGreaterEqual(info['scan_reliable_characters'],40)
        self.assertTrue(suspect)
        self.assertEqual(info['clipped_boxes'],1)

    def test_page_crop_does_not_require_neighboring_paper_text(self):
        image = np.full((200,300,3),255,np.uint8)
        words = [{'text':'Document content line','confidence':90,'box':[x,20,x+30,40]}
                 for x in (80,140,200)]
        words.append({'text':'Other paper','confidence':90,'box':[5,20,35,40]})
        region = {'selected':{'box':[75,0,250,80]}}
        matrix = np.array([[1,0,-50],[0,1,0],[0,0,1]],dtype=float)
        with patch.object(content_scan,'select_content_region',return_value=region):
            suspect, info = content_scan.page_crop_seems_wrong(image,image,'eng',
                                                               text_reader=lambda *args:words,source_to_scan=matrix)
        self.assertFalse(suspect)
        self.assertEqual(info['protected_main_region_boxes'],3)

    def test_projection_does_not_ocr_the_scan_again(self):
        image = np.full((200, 300, 3), 255, np.uint8)
        words = [dict(text="Document content line", confidence=90, box=[x,20,x+30,40])
                 for x in (5,80,140)]
        calls = []
        def reader(frame, *_):
            calls.append(frame)
            return words
        with patch.object(content_scan, 'select_content_region', return_value={'selected':{'box':[0,0,200,80]}}):
            suspect, info = content_scan.page_crop_seems_wrong(
                image, image.copy(), "vie", text_reader=reader, source_to_scan=np.eye(3))
        self.assertFalse(suspect)
        self.assertIsNone(info["scan_reliable_characters"])
        self.assertEqual(len(calls), 1)
        self.assertIs(calls[0], image)

    def test_two_similar_regions_are_flagged_instead_of_merged(self):
        image = np.full((500, 700, 3), 255, np.uint8)
        words = [{"text": "word", "box": [x, y, x + 50, y + 20], "confidence": 90}
                 for x in (60, 500) for y in (100, 140, 180)]
        result = content_scan.select_content_region(image, words)
        self.assertTrue(result["ambiguous"])
        self.assertEqual(len(result["candidates"]), 2)
        self.assertLess(result["selected"]["area"], 10000)

    def test_orientation_keeps_source_coordinates_in_scan_metadata(self):
        from scanner.orientation import rotate_quarter_turn
        upright, rotation = rotate_quarter_turn(self.image, 3)
        corners = [[0, 0], [39, 0], [39, 59], [0, 59]]
        info = {"warnings": [], "corners_original": corners, "rejected_page_corners": None,
                "T_source_to_output": np.eye(3).tolist(), "H_source_to_warp": np.eye(3).tolist()}
        orientation = {"applied": True, "rotation_ccw": 270, "status": "selected"}
        with patch.object(scan_image, "orient_for_reading", return_value=(upright, rotation, orientation)), \
                patch.object(scan_image, "scan_oriented_document", return_value=(upright, info)):
            _, result = scan_image.scan_document(self.image)
        np.testing.assert_allclose(result["T_source_to_output"], rotation)
        recovered = cv2.perspectiveTransform(np.float32([result["corners_original"]]), rotation)[0]
        np.testing.assert_allclose(recovered, corners)

    def test_rapid_ocr_uses_only_saved_color_scan(self):
        info = {"scanner_status": "accepted", "warnings": [], "T_source_to_output": np.eye(3).tolist()}
        details = {"text": "Hello", "word_count": 1, "mean_word_confidence": None,
                   "low_confidence_word_count": None, "warnings": [], "confidence_note": "line scores",
                   "coordinate_space": "OCR image", "reading_order": "line order"}
        seen = []
        def recognize(path):
            seen.append(cv2.imread(str(path)))
            return details.copy()
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(scan_image, "orient_for_reading"), \
                patch.object(pipeline, "scan_document", return_value=(self.image, info)), \
                patch.object(pipeline, "recognize_rapidocr", side_effect=recognize):
            self.process_image(self.image_path, "eng", ocr_engine="rapidocr", ocr_prepare=False)
        output = next((self.root / "output").iterdir())
        np.testing.assert_array_equal(cv2.imread(str(output / "scan.png")), seen[0])
        self.assertFalse((output / 'scan_color.png').exists())
        self.assertGreater(int(seen[0].mean()), 240)
        metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["ocr_engine"], "rapidocr")
        self.assertEqual(metadata['ocr_input_image'], 'scan.png')
        self.assertNotIn('enhancement', metadata)
        self.assertEqual(metadata["ocr_model_sha256"], {})

    def test_default_rapidocr_writes_form_rows_and_keeps_raw_text(self):
        details = {"text": "Name:\nJane", "lines": [
            {"text": "Name:", "box": [0, 0, 60, 20]},
            {"text": "Jane", "box": [100, 0, 160, 20]}],
            "word_count": 2, "mean_word_confidence": None,
            "low_confidence_word_count": None, "warnings": [],
            "confidence_note": "line scores", "coordinate_space": "OCR image",
            "reading_order": "line order"}
        with patch.object(pipeline, "OUTPUT_ROOT", self.root / "output"), \
                patch.object(pipeline, "recognize_rapidocr", return_value=details), \
                patch.object(pipeline, "recognize_image") as tesseract:
            result = pipeline.process_image(self.image_path, "eng", input_type="scan", ocr_layout="form")
        tesseract.assert_not_called()
        self.assertEqual(result, "Name: Jane")
        output = next((self.root / "output").iterdir())
        self.assertEqual((output / "text_raw.txt").read_text(encoding="utf-8"), "Name:\nJane")
        ocr = json.loads((output / "ocr.json").read_text(encoding="utf-8"))
        self.assertEqual(ocr["layout"]["fields"][0]["value"], "Jane")

    def test_footer_on_same_paper_is_preserved(self):
        image = np.full((500, 700, 3), 220, np.uint8)
        main = [{"text": "main", "box": [x, y, x + 40, y + 20], "confidence": 90}
                for y in (100, 140, 180) for x in (200, 260, 320)]
        footer = [{"text": "footer", "box": [x, 260, x + 40, 280], "confidence": 90}
                  for x in (200, 260, 320)]
        result = content_scan.select_content_region(image, main + footer)
        self.assertEqual(result["selected"]["box"], [200, 100, 360, 280])
        self.assertEqual(result["selected"]["word_count"], 12)
        self.assertFalse(result["ambiguous"])

    def test_vertical_margin_text_without_ocr_box_is_preserved_only_on_same_paper(self):
        image = np.full((600, 700, 3), 240, np.uint8)
        words = [{"text": "body text", "box": [150, y, 430, y + 20], "confidence": 90}
                 for y in (100, 140, 180, 220, 260, 300)]
        strip = np.full((25, 140, 3), 240, np.uint8)
        cv2.putText(strip, "73920516", (2, 18), cv2.FONT_HERSHEY_SIMPLEX,
                    .55, (0, 0, 0), 1, cv2.LINE_AA)
        strip = cv2.rotate(strip, cv2.ROTATE_90_CLOCKWISE)
        image[280:420, 460:485] = strip
        result = content_scan.select_content_region(image, words)
        self.assertTrue(result["protected_marginal_regions"])
        self.assertGreater(result["selected"]["box"][2], 460)
        ink_y, ink_x = np.nonzero(strip[:, :, 0] < 100)
        self.assertGreaterEqual(result["selected"]["box"][3], 280 + int(ink_y.max()) + 1)
        self.assertGreaterEqual(result["selected"]["box"][2], 460 + int(ink_x.max()) + 1)
        # Cùng chữ nhưng thuộc tờ khác, ngăn bởi nền bàn tối: không được lấy.
        image[:, 440:450] = 50
        separate = content_scan.select_content_region(image, words)
        self.assertFalse(separate["protected_marginal_regions"])
        self.assertEqual(separate["selected"]["box"], [150, 100, 430, 320])

    def test_vertical_rule_is_not_treated_as_unrecognized_margin_text(self):
        image = np.full((600, 700, 3), 240, np.uint8)
        cv2.line(image, (465, 280), (465, 420), (0, 0, 0), 2)
        words = [{"text": "body text", "box": [150, y, 430, y + 20], "confidence": 90}
                 for y in (100, 140, 180, 220, 260, 300)]
        result = content_scan.select_content_region(image, words)
        self.assertFalse(result["protected_marginal_regions"])
        self.assertEqual(result["selected"]["box"], [150, 100, 430, 320])

    def test_text_on_separate_sheet_across_dark_gap_is_not_joined(self):
        image = np.full((500, 700, 3), 220, np.uint8)
        image[215:245] = 60
        main = [{"text": "main", "box": [x, y, x + 40, y + 20], "confidence": 90}
                for y in (100, 140, 180) for x in (200, 260, 320)]
        other = [{"text": "other", "box": [x, 260, x + 40, 280], "confidence": 90}
                 for x in (200, 260, 320)]
        result = content_scan.select_content_region(image, main + other)
        self.assertEqual(result["selected"]["box"], [200, 100, 360, 200])
        self.assertEqual(result["selected"]["word_count"], 9)

    def test_single_line_title_is_joined_to_main_text(self):
        image = np.full((500, 700, 3), 230, np.uint8)
        main = [{"text": "body text", "box": [200, y, 420, y + 20], "confidence": 90}
                for y in (160, 200, 240)]
        title = {"text": "DOCUMENT TITLE", "box": [240, 95, 400, 115], "confidence": 90}
        result = content_scan.select_content_region(image, main + [title])
        self.assertEqual(result["selected"]["box"], [200, 95, 420, 260])
        self.assertEqual(result["selected"]["word_count"], 4)

    def test_single_line_on_other_paper_across_dark_gap_is_not_joined(self):
        image = np.full((500, 700, 3), 230, np.uint8)
        image[120:150] = 50
        main = [{"text": "body text", "box": [200, y, 420, y + 20], "confidence": 90}
                for y in (160, 200, 240)]
        title = {"text": "OTHER PAPER", "box": [240, 95, 400, 115], "confidence": 90}
        result = content_scan.select_content_region(image, main + [title])
        self.assertEqual(result["selected"]["box"], [200, 160, 420, 260])

    def test_nearby_columns_on_light_paper_are_joined(self):
        image = np.full((500, 700, 3), 230, np.uint8)
        words = [{"text": "column text", "box": [x, y, x + 120, y + 20], "confidence": 90}
                 for x in (180, 340) for y in (100, 140, 180)]
        result = content_scan.select_content_region(image, words)
        self.assertEqual(result["selected"]["box"], [180, 100, 460, 200])
        self.assertEqual(result["selected"]["word_count"], 6)

    def test_nearby_columns_across_dark_gap_stay_separate(self):
        image = np.full((500, 700, 3), 230, np.uint8)
        image[:, 305:335] = 50
        words = [{"text": "column text", "box": [x, y, x + 120, y + 20], "confidence": 90}
                 for x in (180, 340) for y in (100, 140, 180)]
        result = content_scan.select_content_region(image, words)
        self.assertLess(result["selected"]["box"][2] - result["selected"]["box"][0], 200)
        self.assertTrue(result["ambiguous"])

    def test_short_side_sheet_is_not_joined_to_tall_main_page(self):
        image = np.full((700, 800, 3), 230, np.uint8)
        main = [{"text": "main paragraph", "box": [300, y, 580, y + 20], "confidence": 90}
                for y in range(100, 501, 40)]
        side = [{"text": "other sheet", "box": [180, y, 280, y + 20], "confidence": 90}
                for y in (260, 300, 340)]
        result = content_scan.select_content_region(image, main + side)
        self.assertEqual(result["selected"]["box"], [300, 100, 580, 520])
        self.assertEqual(result["selected"]["word_count"], len(main))

    def test_distant_footer_on_connected_paper_is_preserved(self):
        image = np.full((800, 700, 3), 230, np.uint8)
        main = [{"text": "body text", "box": [200, y, 480, y + 20], "confidence": 90}
                for y in (100, 140, 180)]
        footer = {"text": "Page 1 of 3", "box": [350, 400, 460, 420], "confidence": 90}
        result = content_scan.select_content_region(image, main + [footer])
        self.assertEqual(result["selected"]["box"], [200, 100, 480, 420])
        self.assertTrue(result["paper_join_review"])

    def test_distant_footer_on_another_paper_is_not_joined(self):
        image = np.full((800, 700, 3), 230, np.uint8)
        image[295:320] = 50
        main = [{"text": "body text", "box": [200, y, 480, y + 20], "confidence": 90}
                for y in (100, 140, 180)]
        footer = {"text": "OTHER DOCUMENT", "box": [350, 400, 460, 420], "confidence": 90}
        result = content_scan.select_content_region(image, main + [footer])
        self.assertEqual(result["selected"]["box"], [200, 100, 480, 200])
        self.assertFalse(result["paper_join_review"])

    def test_shaded_heading_between_blocks_does_not_cut_the_page(self):
        image = np.full((800, 700, 3), 230, np.uint8)
        image[270:285, 195:485] = 30
        main = [{"text": "body text", "box": [200, y, 480, y + 20], "confidence": 90}
                for y in (100, 140, 180)]
        bottom = {"text": "next section", "box": [220, 330, 460, 350], "confidence": 90}
        result = content_scan.select_content_region(image, main + [bottom])
        self.assertEqual(result["selected"]["box"], [200, 100, 480, 350])
        self.assertTrue(result["paper_join_review"])

    def test_distant_side_sheet_is_not_joined_as_footer(self):
        image = np.full((800, 700, 3), 230, np.uint8)
        main = [{"text": "body text", "box": [300, y, 550, y + 20], "confidence": 90}
                for y in (100, 140, 180)]
        side = {"text": "OTHER DOCUMENT", "box": [50, 400, 200, 420], "confidence": 90}
        result = content_scan.select_content_region(image, main + [side])
        self.assertEqual(result["selected"]["box"], [300, 100, 550, 200])

    def test_paper_supported_join_is_reported_for_review(self):
        detection = {"status": "no_candidate", "corners": None, "warnings": []}
        details = {"region_selection": {"paper_join_review": True}}
        with patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content", return_value=(self.image, np.eye(3), details)):
            _, info = scan_image.scan_document(self.image)
        self.assertIn("paper_supported_content_join_review", info["warnings"])
        self.assertTrue(info["review_recommended"])

    def test_visual_region_preserves_strokes_above_recognized_words(self):
        image = np.full((600, 800, 3), 230, np.uint8)
        # Tesseract chỉ thấy ba từ cuối; nét ảnh phải giữ cả phần đầu trang.
        for y in range(100, 501, 25):
            cv2.putText(image, "Document text line", (250, y), cv2.FONT_HERSHEY_SIMPLEX,
                        .55, (80, 60, 40), 1, cv2.LINE_AA)
        words = [{"text": "word", "box": [x, 480, x + 35, 500], "confidence": 90}
                 for x in (260, 310, 360)]
        result = content_scan.select_content_region(image, words)
        self.assertEqual(result["selected"]["source"], "text_strokes")
        self.assertLess(result["selected"]["box"][1], 110)
        self.assertGreater(result["selected"]["box"][3], 490)

    def test_scan_only_with_corners_skips_text_detection(self):
        corners = np.array([[5, 5], [55, 5], [55, 35], [5, 35]], np.float32)
        detection = {"corners": corners, "status": "uncertain", "warnings": []}
        with patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content") as crop, \
                patch.object(scan_image, "page_crop_seems_wrong") as check:
            scanned, info = scan_image.scan_document(self.image)
        crop.assert_not_called()
        check.assert_not_called()
        self.assertEqual(scanned.shape, (30, 50, 3))
        self.assertEqual(info["corners_original"], corners.tolist())
        self.assertIsNone(info["content_detection"])

    def test_scan_only_automatically_falls_back_without_page_warp(self):
        detection = {"corners": None, "status": "no_candidate", "warnings": []}
        details = {"region_selection": {"ambiguous": True}}
        with patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "build_scan") as warp, \
                patch.object(scan_image, "crop_content", return_value=(self.image, np.eye(3), details)):
            scanned, info = scan_image.scan_document(self.image)
        warp.assert_not_called()
        self.assertEqual(info["scanner_status"], "content_fallback")
        self.assertIn("competing_content_regions", info["warnings"])
        self.assertIsNone(info["H_source_to_warp"])


if __name__ == "__main__":
    unittest.main()
