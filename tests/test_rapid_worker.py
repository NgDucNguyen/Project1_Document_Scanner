"""Kiểm tra chọn worker theo phạm vi, không thay nhánh CLI hoặc model."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src/document_scanner'))
from ocr.rapid_reader import recognize_rapidocr, use_worker, _active_worker


class WorkerRoutingTests(unittest.TestCase):
    def test_scoped_worker_is_reset_even_on_error(self):
        worker = Mock()
        worker.recognize.side_effect = RuntimeError('OCR failed')
        with self.assertRaisesRegex(RuntimeError, 'OCR failed'):
            with use_worker(worker):
                recognize_rapidocr('image.png', use_cls=False)
        self.assertIsNone(_active_worker.get())
        worker.recognize.assert_called_once_with('image.png', False, 'eng', None)

    def test_vietnamese_model_validation_still_runs_before_worker(self):
        worker = Mock()
        with patch('ocr.vietnamese.check_model', side_effect=ValueError('bad hash')):
            with self.assertRaisesRegex(ValueError, 'bad hash'), use_worker(worker):
                recognize_rapidocr('image.png', language='vie')
        worker.recognize.assert_not_called()


if __name__ == '__main__':
    unittest.main()
