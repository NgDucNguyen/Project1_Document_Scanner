"""Kiểm tra chất lượng, giữ nội dung và đầu ra ảnh màu của scanner."""
from pathlib import Path
from contextlib import redirect_stdout
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/document_scanner"))
from scanner.appearance import assess_document
from scanner import scan_image
from scanner.content_scan import refine_content_perspective


def text_page():
    image = np.full((600, 500, 3), 220, np.uint8)
    for y in range(60, 560, 40):
        cv2.putText(image, "Document text 123", (30, y), cv2.FONT_HERSHEY_SIMPLEX,
                    .7, (130, 70, 40), 2, cv2.LINE_AA)
    return image


class ScanAppearanceTests(unittest.TestCase):
    def test_blank_page_is_not_a_text_document(self):
        result = assess_document(np.full((400, 500, 3), 255, np.uint8))
        self.assertFalse(result["accepted"])
        self.assertIn("insufficient_text_evidence", result["reasons"])

    def test_readable_text_page_passes_and_heavy_blur_does_not(self):
        page = text_page()
        self.assertTrue(assess_document(page)["accepted"])
        result = assess_document(cv2.GaussianBlur(page, (0, 0), 12))
        self.assertFalse(result["accepted"])
        self.assertIn("severely_blurred_or_low_detail", result["reasons"])

    def test_dark_flat_background_is_rejected(self):
        result = assess_document(np.full((400, 500, 3), (30, 55, 80), np.uint8))
        self.assertFalse(result["accepted"])
        self.assertIn("insufficient_light_paper", result["reasons"])

    def test_rejected_quality_does_not_become_success(self):
        page = np.full((400, 500, 3), 255, np.uint8)
        corners = np.float32([[0, 0], [499, 0], [499, 399], [0, 399]])
        detection = {"corners": corners, "status": "uncertain", "warnings": []}
        with patch.object(scan_image, "detect_document", return_value=detection), \
                patch.object(scan_image, "crop_content", return_value=None):
            with self.assertRaises(scan_image.ScanRejected) as context:
                scan_image.scan_document(page)
        self.assertEqual(context.exception.info["scanner_status"], "rejected_quality")
        self.assertFalse(context.exception.info["quality"]["accepted"])

    def test_content_paper_quad_reduces_perspective_slope(self):
        page = text_page()
        source = np.float32([[0, 0], [499, 0], [499, 599], [0, 599]])
        target = np.float32([[80, 35], [500, 115], [560, 700], [40, 710]])
        matrix = cv2.getPerspectiveTransform(source, target)
        photo = cv2.warpPerspective(page, matrix, (650, 750), borderValue=(40, 45, 50))
        words = []
        for y in (180, 260, 340):
            box = np.float32([[[50, y], [200, y], [200, y + 25], [50, y + 25]]])
            projected = cv2.perspectiveTransform(box, matrix)[0]
            words.append({"text": "Document", "confidence": 90,
                          "box": [int(projected[:, 0].min()), int(projected[:, 1].min()),
                                  int(projected[:, 0].max()), int(projected[:, 1].max())]})
        refined = refine_content_perspective(photo, words)
        self.assertIsNotNone(refined)
        result, correction, info = refined
        baseline = np.float32([[[50, 250], [400, 250]]])
        before = cv2.perspectiveTransform(baseline, matrix)[0]
        after = cv2.perspectiveTransform(baseline, correction @ matrix)[0]
        before_slope = abs((before[1, 1] - before[0, 1]) / (before[1, 0] - before[0, 0]))
        after_slope = abs((after[1, 1] - after[0, 1]) / (after[1, 0] - after[0, 0]))
        self.assertLess(after_slope, before_slope / 2)
        self.assertGreaterEqual(info["min_word_area_retained"], .98)

    def test_content_refinement_skips_already_rectangular_page(self):
        page = text_page()
        words = [{"text": "word", "confidence": 90, "box": [50, y, 100, y + 20]}
                 for y in (100, 200, 300)]
        self.assertIsNone(refine_content_perspective(page, words))

    def test_refinement_does_not_cut_footer_excluded_by_bright_paper_mask(self):
        page = np.full((400, 500, 3), 255, np.uint8)
        mask = np.zeros((400, 500), np.uint8)
        cv2.fillConvexPoly(mask, np.int32([[40,25],[450,65],[480,340],[20,350]]),255)
        words = []
        for y in (110,170,230):
            cv2.putText(page, 'Document line', (100,y), cv2.FONT_HERSHEY_SIMPLEX,.6,(0,0,0),1)
            words.append({'text':'Document line','confidence':90,'box':[100,y-20,260,y+3]})
        cv2.putText(page,'Footer',(100,375),cv2.FONT_HERSHEY_SIMPLEX,.6,(0,0,0),1)
        words.append({'text':'Footer','confidence':90,'box':[100,355,260,382]})
        with patch('scanner.content_scan.paper_mask', return_value=mask):
            # Giữ crop chưa nắn thay vì xuất một khung đẹp nhưng mất chân trang.
            self.assertIsNone(refine_content_perspective(page,words))

class ScanOutputTests(unittest.TestCase):
    def setUp(self):
        workspace = Path(__file__).resolve().parents[1]
        self.temporary = tempfile.TemporaryDirectory(dir=workspace, prefix="test_scan_output_")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "photo.png"
        self.image = text_page()
        cv2.imwrite(str(self.source), self.image)
        model = self.root / "models/docaligner/fastvit_t8.onnx"
        model.parent.mkdir(parents=True)
        model.write_bytes(b"fixture; detector is mocked")

    def run_cli(self, rejected=False):
        info = {"scanner_status": "ok", "T_source_to_output": np.eye(3).tolist()}
        args = ["scan_image.py", "--image", str(self.source)]
        with patch.object(scan_image, "PROJECT_ROOT", self.root), \
                patch.object(sys, "argv", args), \
                patch.object(scan_image, "scan_document") as scan, redirect_stdout(io.StringIO()):
            if rejected:
                scan.side_effect = scan_image.ScanRejected("rejected", {"scanner_status": "rejected_quality"})
                with self.assertRaises(SystemExit) as error:
                    scan_image.main()
                self.assertEqual(error.exception.code, 1)
            else:
                scan.return_value = (self.image, info)
                scan_image.main()

    def test_repeated_command_updates_same_folder_without_deleting_notes(self):
        self.run_cli()
        folder = next((self.root / "data/processed/scan").iterdir())
        (folder / "notes.txt").write_text("user notes", encoding="utf-8")
        self.run_cli()
        self.assertEqual(len(list((self.root / "data/processed/scan").iterdir())), 1)
        self.assertEqual(len(list((self.root / "artifacts/scans").iterdir())), 1)
        self.assertTrue((folder / "scan.png").is_file())
        self.assertEqual((folder / "notes.txt").read_text(encoding="utf-8"), "user notes")

    def test_failed_repeat_removes_stale_success_image(self):
        self.run_cli()
        self.run_cli(rejected=True)
        folder = next((self.root / "data/processed/scan").iterdir())
        self.assertFalse((folder / "scan.png").exists())
        metadata_file = next((self.root / "artifacts/scans").glob("*/metadata.json"))
        result = json.loads(metadata_file.read_text(encoding="utf-8"))["results"]["docaligner"]
        self.assertEqual(result["scanner_status"], "rejected_quality")
        self.assertIsNone(result["scan_path"])

    def test_same_filename_in_different_locations_has_separate_output(self):
        other = self.root / "other" / self.source.name
        self.assertNotEqual(scan_image.output_key(self.source), scan_image.output_key(other))


if __name__ == "__main__":
    unittest.main()
