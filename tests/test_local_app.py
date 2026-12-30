"""Kiểm tra hợp đồng xem trước → xác nhận → OCR, không dùng model giả để chấm độ chính xác."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src/document_scanner'))
import pipeline
from ui.workspace import ScanWorkspace, decode_upload, png_bytes, warp_selection
from ui.page_queue import PageQueue
import zipfile


def details():
    return {'text':'Hello world', 'lines':[{'text':'Hello world','box':[15,15,80,35]}],
            'words':[], 'engine':'rapidocr', 'engine_version':'test', 'models':{},
            'word_count':2, 'mean_word_confidence':None, 'low_confidence_word_count':None,
            'warnings':[], 'confidence_note':'test', 'coordinate_space':'OCR input', 'reading_order':'test'}


class LocalWorkspaceTests(unittest.TestCase):
    def test_full_selection_keeps_pixels_for_all_rotations(self):
        image = self.work.source
        for rotation in range(4):
            preview, matrix = warp_selection(image, self.work.corners, rotation)
            np.testing.assert_array_equal(preview, np.rot90(image, -rotation))
            x, y, _ = matrix @ [10, 15, 1]
            np.testing.assert_array_equal(preview[int(y), int(x)], image[15, 10])

    def test_grid_shared_by_vietnamese_preview_download_and_ocr(self):
        image = np.full((1800, 240, 3), 220, np.uint8)
        image[1200:] = 105
        work = ScanWorkspace(png_bytes(image), 'shadow.png', output_root=self.output)
        preview = work.preview()[0].copy()
        self.assertGreater(preview[-1, 0, 0], 105)
        np.testing.assert_array_equal(preview[0], image[0])
        folder = work.confirm()
        work.release_images()
        with patch.object(pipeline, 'recognize_rapidocr', return_value=details()) as read, \
             patch.object(pipeline, 'balance_grid', side_effect=AssertionError('double grid')):
            for _ in range(2):
                meta = work.recognize()['metadata']
                self.assertEqual(read.call_args.args[0].name, 'scan.png')
                self.assertTrue(meta['scan_grid']['applied'])
                self.assertEqual(meta['ocr_input_image'], 'scan.png')
                np.testing.assert_array_equal(meta['T_source_to_ocr'], np.eye(3))
                np.testing.assert_array_equal(cv2.imread(str(folder/'scan.png')), preview)
                self.assertFalse((folder/'ocr_input.png').exists())
            replay = pipeline.process_image(folder/'scan.png', 'vie', input_type='scan',
                                            output_folder=self.output/'replay', return_details=True)
            self.assertEqual(replay['metadata']['scan_grid'], meta['scan_grid'])
            self.assertIsNone(pipeline.saved_grid(folder/'scan.png', image))
            work.set_language('eng')
            self.assertFalse(work.confirmed)
            np.testing.assert_array_equal(work.preview()[0], image)
            work.confirm()
            work.recognize()
            np.testing.assert_array_equal(cv2.imread(str(folder/'scan.png')), image)

    def test_vietnamese_auto_context_with_and_without_dictionary(self):
        self.work.set_language('vie')
        folder = self.work.confirm()
        for status in ('ready', 'missing'):
            data = details()
            data['text'] = data['lines'][0]['text'] = 'thứ việc'
            change = dict(start=0, end=3, original='thứ', proposed='thử')
            ready = status == 'ready'
            context = dict(status=status, suggestions=[change] if ready else [])
            with patch.object(pipeline, 'recognize_rapidocr', return_value=data), \
                    patch.object(pipeline, 'review_context', return_value=context):
                result = self.work.recognize()
            self.assertEqual(result['text'], 'thử việc' if ready else 'thứ việc')
            self.assertEqual((folder/'text.txt').read_text(encoding='utf8'), result['text'])
            self.assertEqual(json.loads((folder/'ocr.json').read_bytes())['ngram']['applied'], ready)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.output = Path(self.temporary.name)/'app'
        self.image = np.full((80,120,3), 245, np.uint8)
        self.image[:40,:60] = (0,30,200)
        self.work = ScanWorkspace(png_bytes(self.image), 'tài liệu.png', 'eng', self.output)

    def test_preview_creates_no_files_and_ocr_requires_confirmation(self):
        self.work.preview()
        self.assertFalse(self.output.exists())
        with self.assertRaisesRegex(ValueError,'xác nhận'):
            self.work.recognize()
        self.assertFalse(self.output.exists())

    def test_automatic_preview_preserves_exact_scanner_image_and_transform(self):
        # Scanner có thể có viền/kích thước đầu ra riêng, UI không tự nắn lần hai.
        scanned=cv2.resize(self.image,(65,47))
        transform=np.array([[64/119,0,0],[0,46/79,0],[0,0,1]],np.float64)
        with patch('ui.workspace.scan_document',return_value=(scanned,{
                'scanner_status':'content_fallback','warnings':[],
                'T_source_to_output':transform.tolist()})):
            self.work.automatic()
        preview, matrix=self.work.preview()
        np.testing.assert_array_equal(preview,scanned)
        np.testing.assert_array_equal(matrix,transform)
        folder=self.work.confirm()
        saved=cv2.imdecode(np.frombuffer((folder/'scan.png').read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        np.testing.assert_array_equal(saved,scanned)
        self.work.set_selection(self.work.corners,1)
        self.assertIsNone(self.work.preview_cache)

    def test_confirmed_image_is_exact_ocr_source_and_same_output_folder(self):
        preview = self.work.preview()[0].copy()
        folder = self.work.confirm()
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['metadata.json','scan.png'])
        with patch.object(pipeline,'recognize_rapidocr',return_value=details()), \
                patch.object(pipeline,'scan_document',side_effect=AssertionError('Must not detect twice')):
            result = self.work.recognize()
        self.assertEqual(result['text'],'Hello world')
        self.assertEqual(Path(result['output_folder']),folder)
        stored = cv2.imdecode(np.frombuffer((folder/'scan.png').read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        np.testing.assert_array_equal(stored,preview)
        self.assertEqual(len(list(self.output.iterdir())),1)
        meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
        self.assertTrue(meta['app']['user_confirmed'])
        self.assertEqual(meta['app']['original_filename'],'tài liệu.png')
        self.assertEqual(meta['ocr_status'],'complete')
        self.assertEqual(meta['input_type'],'scan')

    def test_edit_after_recognition_invalidates_confirmation_and_reuses_job(self):
        folder=self.work.confirm()
        with patch.object(pipeline,'recognize_rapidocr',return_value=details()):self.work.recognize()
        new=self.work.corners.copy();new[0]+=[8,8]
        self.work.set_selection(new)
        self.assertFalse(self.work.confirmed)
        self.assertIsNone(self.work.result)
        with self.assertRaises(ValueError):self.work.recognize()
        self.assertEqual(self.work.confirm(),folder)
        self.assertFalse((folder/'text.txt').exists())
        self.assertEqual(len(list(self.output.iterdir())),1)

    def test_rotation_changes_preview_and_transform_together(self):
        image, _=self.work.preview()
        self.work.set_selection(self.work.corners,1)
        rotated, matrix=self.work.preview()
        np.testing.assert_array_equal(rotated,cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE))
        mapped=cv2.perspectiveTransform(np.float32([self.work.corners]),matrix)[0]
        self.assertAlmostEqual(mapped[0,0],rotated.shape[1]-1,places=3)
        self.assertAlmostEqual(mapped[0,1],0,places=3)

    def test_releasing_images_preserves_exact_pixels_selection_and_confirmation(self):
        self.work.set_selection(self.work.corners, 1)
        expected, transform = self.work.preview()
        expected = expected.copy()
        self.work.confirm()
        self.work.release_images()
        self.assertEqual(self.work.resident_image_bytes(), 0)
        self.assertTrue(self.work.confirmed)
        actual, restored = self.work.preview()
        np.testing.assert_array_equal(actual, expected)
        np.testing.assert_array_equal(restored, transform)

    def test_editing_cold_page_cannot_restore_stale_preview(self):
        self.work.preview()
        self.work.release_images()
        self.work.set_selection(self.work.corners, 1)
        expected = cv2.rotate(warp_selection(self.image, self.work.corners)[0], cv2.ROTATE_90_CLOCKWISE)
        np.testing.assert_array_equal(self.work.preview()[0], expected)

    def test_crossed_corners_cannot_be_saved(self):
        self.work.set_selection(self.work.corners[[0,2,1,3]])
        with self.assertRaises(ValueError):self.work.confirm()
        self.assertFalse(self.output.exists())

    def test_outside_source_quad_keeps_white_padding(self):
        points=np.float32([[-10,-8],[119,-8],[119,79],[-10,79]])
        image, matrix=warp_selection(self.image,points)
        self.assertTrue(np.all(image[0,0]==255))
        mapped=cv2.perspectiveTransform(np.float32([points]),matrix)[0]
        np.testing.assert_allclose(mapped[0],[0,0],atol=.001)

    def test_ocr_failure_keeps_scan_and_marks_result_failed(self):
        folder=self.work.confirm()
        with patch.object(pipeline,'recognize_rapidocr',side_effect=FileNotFoundError('missing model')):
            with self.assertRaises(FileNotFoundError):self.work.recognize()
        self.assertTrue((folder/'scan.png').is_file())
        self.assertFalse((folder/'text.txt').exists())
        self.assertIsNone(self.work.result)
        self.assertEqual(json.loads((folder/'metadata.json').read_text(encoding='utf-8'))['ocr_status'],'failed')

    def test_manual_text_save_does_not_change_original_ocr(self):
        folder=self.work.confirm()
        with patch.object(pipeline,'recognize_rapidocr',return_value=details()):self.work.recognize()
        self.work.save_text('Người dùng sửa lại')
        self.assertEqual((folder/'text.txt').read_text(encoding='utf-8'),'Người dùng sửa lại')
        self.assertEqual(json.loads((folder/'ocr.json').read_text(encoding='utf-8'))['text'],'Hello world')

    def test_locked_metadata_during_rerun_keeps_edit_and_new_prediction(self):
        from ui import workspace
        folder = self.work.confirm()
        replace = workspace.replace_with_retry

        def lock_existing_metadata(source, target):
            if source == folder/'metadata.json':
                raise PermissionError('file in use')
            replace(source, target)

        with patch.object(pipeline, 'recognize_rapidocr', return_value=details()):
            self.work.recognize()
            self.work.save_text('Bản đã duyệt')
            with patch.object(workspace, 'replace_with_retry', side_effect=lock_existing_metadata):
                with self.assertRaisesRegex(OSError, 'OCR đã đọc xong'):
                    self.work.recognize()
        self.assertEqual((folder/'text.txt').read_text(encoding='utf-8'), 'Bản đã duyệt')
        self.assertEqual(self.work.result['text'], 'Bản đã duyệt')
        self.assertEqual(json.loads((folder/'metadata.json').read_bytes())['ocr_status'], 'complete')
        recovery, = folder.glob('.ocr-*')
        self.assertEqual((recovery/'text.txt').read_text(encoding='utf-8'), 'Hello world')
        self.assertTrue((recovery/'ocr.json').is_file())

    def test_language_change_keeps_confirmed_crop_but_discards_old_ocr(self):
        self.work = ScanWorkspace(png_bytes(np.full_like(self.image, 220)), 'even.png', 'eng', self.output)
        self.work.confirm()
        with patch.object(pipeline,'recognize_rapidocr',return_value=details()):self.work.recognize()
        self.work.set_language('vie')
        self.assertTrue(self.work.confirmed)
        self.assertIsNone(self.work.result)

    def test_phone_exif_is_applied_before_corner_coordinates(self):
        image=Image.new('RGB',(40,80),'white');exif=image.getexif();exif[274]=6
        stream=BytesIO();image.save(stream,format='JPEG',exif=exif)
        decoded=decode_upload(stream.getvalue())
        self.assertEqual(decoded.shape[:2],(40,80))

    def test_non_image_upload_does_not_create_output(self):
        with self.assertRaises(ValueError):ScanWorkspace(b'not an image','x.png',output_root=self.output)
        self.assertFalse(self.output.exists())

    def test_transparent_png_uses_white_paper_background(self):
        image=Image.new('RGBA',(40,40),(0,0,0,0));image.putpixel((20,20),(0,0,0,255))
        stream=BytesIO();image.save(stream,format='PNG')
        decoded=decode_upload(stream.getvalue())
        self.assertTrue(np.all(decoded[0,0]==255))
        self.assertTrue(np.all(decoded[20,20]==0))


class AppSmokeTests(unittest.TestCase):
    def test_queue_only_decodes_active_page_and_archive_changes_after_text_edit(self):
        image = png_bytes(np.full((60,80,3),240,np.uint8))
        queue = PageQueue()
        with tempfile.TemporaryDirectory() as temporary, patch('ui.workspace.APP_OUTPUT',Path(temporary)):
            queue.sync([(f'{i}.png',image) for i in range(10)], 'eng')
            self.assertTrue(all(page.resident_image_bytes() == 0 for page in queue.pages))
            first = queue.pages[0]
            first.confirm()
            expected = first.preview()[0].copy()
            queue.index = 1
            queue.release_inactive()
            self.assertEqual(first.resident_image_bytes(), 0)
            np.testing.assert_array_equal(first.preview()[0], expected)
            with patch.object(pipeline,'recognize_rapidocr',return_value=details()):
                first.recognize()
            before = queue.archive_signature()
            first.save_text('A different text')
            self.assertNotEqual(before, queue.archive_signature())
            queue.release_inactive()
            self.assertEqual(first.resident_image_bytes(), 0)

    def test_multiple_upload_ui_confirms_then_moves_to_next_page(self):
        from streamlit.testing.v1 import AppTest
        payload=png_bytes(np.full((60,80,3),240,np.uint8))
        uploads=[]
        for name in ('one.png','two.png'):
            file=BytesIO(payload)
            file.name=name
            uploads.append(file)
        with tempfile.TemporaryDirectory() as temporary, \
                patch('ui.workspace.APP_OUTPUT',Path(temporary)), \
                patch('streamlit.file_uploader',return_value=uploads), \
                patch.object(ScanWorkspace,'automatic'):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            self.assertFalse(list(app.exception))
            self.assertEqual(len(app.session_state.page_queue.pages),2)
            app.run()
            next(button for button in app.button if button.label=='Xác nhận & Trang tiếp').click().run()
            self.assertFalse(list(app.exception))
            queue=app.session_state.page_queue
            self.assertEqual(queue.index,1)
            self.assertTrue(queue.pages[0].confirmed)
            self.assertFalse(queue.pages[1].confirmed)
            next(button for button in app.button if button.label=='Trang trước').click().run()
            self.assertFalse(list(app.exception))
            self.assertEqual(app.session_state.page_queue.index,0)
            self.assertTrue(app.session_state.page_queue.pages[0].confirmed)

    def test_ten_page_ui_moves_once_per_page_and_reuses_saved_ocr(self):
        from streamlit.testing.v1 import AppTest
        uploads = []
        for i in range(10):
            file = BytesIO(png_bytes(np.full((80, 100, 3), 230+i, np.uint8)))
            file.name = f"page_{i}.png"
            uploads.append(file)
        with tempfile.TemporaryDirectory() as tmp, patch("ui.workspace.APP_OUTPUT", Path(tmp)), \
                patch("streamlit.file_uploader", return_value=uploads), \
                patch.object(ScanWorkspace, "automatic") as detect, \
                patch.object(pipeline, "recognize_rapidocr", side_effect=lambda *a, **k: details()) as read, \
                patch.object(pipeline, "review_context", return_value=dict(status="missing", suggestions=[])):
            app = AppTest.from_file(str(ROOT/"app.py"), default_timeout=20).run()
            def click(label):
                next(b for b in app.button if b.label == label).click().run()
                self.assertFalse(list(app.exception))
            for i in range(9):
                click("Xác nhận & Trang tiếp")
                self.assertEqual(app.session_state.page_queue.index, i+1)
            click("Hoàn tất chỉnh ảnh")
            click("Trang trước")
            click("Trang tiếp")
            self.assertEqual(detect.call_count, 10)
            click("OCR các trang đã xác nhận")
            click("OCR các trang đã xác nhận")
            self.assertEqual(read.call_count, 10)
            self.assertEqual(sum(p.resident_image_bytes() > 0 for p in app.session_state.page_queue.pages), 1)
            click("Chuẩn bị ZIP để tải")
            with zipfile.ZipFile(BytesIO(app.session_state.prepared_zip[1])) as archive:
                self.assertEqual(len(archive.namelist()), 21)
                self.assertIsNone(archive.testzip())

    def test_multiple_pages_keep_independent_edits_and_export_in_order(self):
        image = png_bytes(np.full((60,80,3),240,np.uint8))
        queue = PageQueue()
        with tempfile.TemporaryDirectory() as temporary, patch('ui.workspace.APP_OUTPUT',Path(temporary)):
            queue.sync([('one.png',image),('two.png',image)], 'eng')
            first, second = queue.pages
            first.set_selection(first.corners, 1)
            first.confirm()
            queue.index = 1
            queue.sync([('one.png',image),('two.png',image),('three.png',image)], 'eng')
            self.assertIs(queue.pages[0],first)
            self.assertEqual(queue.index,1)
            self.assertEqual(first.rotation,1)
            self.assertEqual(second.rotation,0)
            second.confirm()
            with patch.object(pipeline,'recognize_rapidocr',return_value=details()):
                first.recognize()
                second.recognize()
            with zipfile.ZipFile(BytesIO(queue.archive())) as archive:
                self.assertIn('page_001/scan.png',archive.namelist())
                self.assertNotIn('page_003/scan.png',archive.namelist())
                text=archive.read('text_all.txt').decode('utf-8')
                self.assertLess(text.index('one.png'),text.index('two.png'))
            queue.sync([('two.png',image)], 'eng')
            self.assertIs(queue.pages[0],second)
            self.assertEqual(queue.index,0)

    def test_bad_added_page_does_not_discard_existing_work(self):
        image = png_bytes(np.full((60,80,3),240,np.uint8))
        queue = PageQueue()
        queue.sync([('one.png',image)])
        first=queue.pages[0]
        with self.assertRaises(ValueError):
            queue.sync([('one.png',image),('bad.png',b'bad image')])
        self.assertEqual(queue.pages,[first])

    def test_legacy_windows_console_cannot_break_vietnamese_pipeline_logs(self):
        script = (
            "import sys;sys.stdout.reconfigure(encoding='cp1252');"
            "from streamlit.testing.v1 import AppTest;"
            "app=AppTest.from_file('app.py',default_timeout=20).run();"
            "assert not list(app.exception);"
            "print(chr(272)+'a doc anh')"
        )
        result = subprocess.run([sys.executable,'-c',script],cwd=ROOT,capture_output=True,timeout=45)
        self.assertEqual(result.returncode,0,result.stderr.decode('utf-8',errors='replace'))
        self.assertIn('Đa doc anh',result.stdout.decode('utf-8'))

    def test_empty_app_language_and_history_work_without_models(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as temporary, patch('ui.workspace.APP_OUTPUT',Path(temporary)/'app'):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20).run()
            self.assertEqual(len(app.exception),0)
            self.assertEqual(app.radio[0].value,'vie')
            app.radio[0].set_value('eng').run()
            self.assertEqual(len(app.exception),0)
            app.button[0].click().run()
            self.assertEqual(len(app.exception),0)
            self.assertFalse((Path(temporary)/'app').exists())


if __name__=='__main__':unittest.main()
