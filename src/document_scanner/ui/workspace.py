"""Ảnh ở RAM khi chỉnh; chỉ lưu trong một thư mục sau khi người dùng xác nhận."""
from datetime import datetime
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile
import uuid
import warnings
from time import perf_counter, sleep
import base64

import cv2
import numpy as np
from PIL import Image, ImageOps

from scanner.geometry import build_scan
from scanner.appearance import balance_grid
from scanner.orientation import rotate_quarter_turn
from scanner.scan_image import scan_document
from ocr.rapid_reader import rapid_text_anchors
from pipeline import process_image

ROOT = Path(__file__).resolve().parents[3]
APP_OUTPUT = ROOT / 'data/processed/app'
MAX_BYTES = 25 * 1024 * 1024
MAX_PIXELS = 40_000_000
OCR_FILES = ('text.txt', 'text_raw.txt', 'ocr.json', 'ocr_input.png', 'evaluation.json')


def png_bytes(image):
    ok, encoded = cv2.imencode('.png', image)
    if not ok:
        raise OSError('Không mã hóa được ảnh PNG.')
    return encoded.tobytes()


def decode_upload(payload):
    if not payload or len(payload) > MAX_BYTES:
        raise ValueError('Chọn ảnh dung lượng không quá 25 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(payload)) as opened:
                if opened.width * opened.height > MAX_PIXELS:
                    raise ValueError('Ảnh quá lớn. Hãy giảm xuống dưới 40 megapixel.')
                if min(opened.size) < 16:
                    raise ValueError('Ảnh quá nhỏ để cắt tài liệu.')
                # Ảnh điện thoại phải áp dụng EXIF trước khi hiển thị và tính tọa độ.
                image = ImageOps.exif_transpose(opened)
                if image.mode == 'RGBA' or 'transparency' in image.info:
                    rgba = image.convert('RGBA')
                    background = Image.new('RGBA', rgba.size, 'white')
                    image = Image.alpha_composite(background, rgba)
                image = image.convert('RGB')
                return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    except (Image.DecompressionBombWarning, Image.DecompressionBombError) as error:
        raise ValueError('Ảnh quá lớn, hãy giảm kích thước trước khi tải lên.') from error
    except (OSError, SyntaxError) as error:
        raise ValueError('File không phải ảnh JPG, PNG hoặc WebP đọc được.') from error


def full_quad(image):
    h, w = image.shape[:2]
    return np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])


def warp_selection(image, corners, rotation=0):
    points = np.asarray(corners, np.float32)
    h, w = image.shape[:2]
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError('Cần bốn góc hợp lệ.')
    if rotation in (0, 1, 2, 3) and np.array_equal(points, full_quad(image)):
        # Khung trọn ảnh không cần nắn lại. Giao diện xoay theo chiều kim đồng hồ.
        return rotate_quarter_turn(image, (-rotation) % 4) if rotation else (image, np.eye(3))
    # Cho phép một ít phần ngoài ảnh cho fallback có viền trắng; không ép mất lề.
    if (points[:, 0].min() < -.2*(w-1) or points[:, 0].max() > 1.2*(w-1)
            or points[:, 1].min() < -.2*(h-1) or points[:, 1].max() > 1.2*(h-1)):
        raise ValueError('Khung vượt quá xa ảnh. Hãy kéo các góc gần lại vùng tài liệu.')
    left = max(0, math.ceil(-float(points[:, 0].min())))
    top = max(0, math.ceil(-float(points[:, 1].min())))
    right = max(0, math.ceil(float(points[:, 0].max()) - (w-1)))
    bottom = max(0, math.ceil(float(points[:, 1].max()) - (h-1)))
    padded = cv2.copyMakeBorder(image, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(255,255,255))
    scanned, _, transform = build_scan(padded, points + [left, top], rotation)
    source_to_padded = np.array([[1,0,left], [0,1,top], [0,0,1]], np.float64)
    return scanned, transform @ source_to_padded


def atomic_json(path, value):
    temporary = path.with_name('.' + uuid.uuid4().hex + '.tmp')
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        replace_with_retry(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def replace_with_retry(source, target):
    for delay in (.05, .15, .3, None):
        try:
            source.replace(target)
            return
        except PermissionError:
            if delay is None:
                raise
            sleep(delay)


def publish_ocr(staged, folder, names=('scan.png', *OCR_FILES, 'metadata.json')):
    """Publish metadata last. Restore old files and retain the new set on a lock."""
    backup = staged / 'previous'
    backup.mkdir()
    installed = []
    moved = []
    try:
        for name in names:
            target = folder / name
            incoming = staged / name
            if target.exists():
                replace_with_retry(target, backup / name)
                moved.append(name)
            if incoming.exists():
                replace_with_retry(incoming, target)
                installed.append(name)
    except OSError:
        for name in reversed(installed):
            replace_with_retry(folder / name, staged / name)
        for name in reversed(moved):
            replace_with_retry(backup / name, folder / name)
        raise


class ScanWorkspace:
    def __init__(self, payload, filename, language='vie', output_root=None):
        started = perf_counter()
        self.payload = payload
        self._source = decode_upload(payload)
        self.source_size = (self._source.shape[1], self._source.shape[0])
        h, w = self._source.shape[:2]
        scale = min(1, 160/w, 120/h)
        self.thumbnail = png_bytes(cv2.resize(self._source, (max(1, round(w*scale)), max(1, round(h*scale)))))
        self._draft_preview = None
        self._editor_image = None
        self._preview_display = None
        self.timings = {'decode_and_thumbnail_seconds': perf_counter() - started}
        self.upload_sha256 = hashlib.sha256(payload).hexdigest()
        self.filename = filename.replace('\\', '/').split('/')[-1]
        self.language = language
        self.output_root = Path(output_root) if output_root is not None else APP_OUTPUT
        self.corners = full_quad(self.source)
        self.rotation = 0
        self.scan_info = {'scanner_status':'manual', 'warnings':[]}
        self.confirmed_signature = None
        self.folder = None
        self.result = None
        self.scan_grid = None
        self._unbalanced = None
        self.preview_cache = None
        self.created_at = None
        self.last_error = None
        self.selection_origin = 'full_image'

    @property
    def source(self):
        if self._source is None:
            self._source = decode_upload(self.payload)
        return self._source

    def release_images(self):
        """Trang không xem giữ ảnh nén, không giữ mảng pixel đầy đủ."""
        if self.preview_cache is not None:
            image, transform = self.preview_cache
            self._draft_preview = (png_bytes(image), transform)
            self.preview_cache = None
        self._source = None
        self._editor_image = None
        self._preview_display = None

    def resident_image_bytes(self):
        return ((self._source.nbytes if self._source is not None else 0)
                + (self.preview_cache[0].nbytes if self.preview_cache is not None else 0))

    def editor_image(self):
        if self._editor_image is None:
            image = self.source
            scale = min(1, 1300/max(image.shape[:2]))
            if scale < 1:
                image = cv2.resize(image, None, fx=scale, fy=scale)
            encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
            self._editor_image = 'data:image/jpeg;base64,'+base64.b64encode(encoded).decode('ascii')
        return self._editor_image

    def display_preview(self):
        if self._preview_display is None:
            image = self.preview()[0]
            scale = min(1, 1600/max(image.shape[:2]))
            if scale < 1:
                image = cv2.resize(image, None, fx=scale, fy=scale)
            self._preview_display = png_bytes(image)
        return self._preview_display

    def signature(self):
        value = [np.round(self.corners, 4).tolist(), self.rotation, self.upload_sha256]
        return hashlib.sha256(json.dumps(value).encode()).hexdigest()

    @property
    def confirmed(self):
        return self.confirmed_signature == self.signature()

    def set_selection(self, points, rotation=None, origin='manual'):
        points = np.asarray(points, np.float32)
        if points.shape != (4,2) or not np.isfinite(points).all():
            raise ValueError('Cần đúng bốn góc có tọa độ hợp lệ.')
        new_rotation = self.rotation if rotation is None else int(rotation) % 4
        if not np.allclose(points, self.corners, atol=.01) or new_rotation != self.rotation:
            self.corners = points.copy()
            self.rotation = new_rotation
            self.confirmed_signature = None
            self.result = None
            self.preview_cache = None
            self._draft_preview = None
            self._preview_display = None
            self.scan_grid = self._unbalanced = None
            self.selection_origin = origin
            return True
        return False

    def set_language(self, language):
        if language not in ('eng','vie'):
            raise ValueError('Ngôn ngữ không hợp lệ.')
        if language != self.language:
            self.language = language
            self.result = self._preview_display = None
            if self._unbalanced is not None:
                # Khôi phục đúng ảnh đã nắn khi chuyển sang tiếng Anh.
                self._draft_preview = self._unbalanced
                self.preview_cache = self._unbalanced = None
                self.confirmed_signature = None
            self.scan_grid = None
            if language == 'vie' and self.confirmed:
                cold = self.preview_cache is None
                self.preview()
                if cold:
                    self.release_images()

    def automatic(self):
        started = perf_counter()
        anchors = {}
        def read(frame, language=None, tessdata_dir=None):
            key = (frame.shape, hashlib.sha256(frame.tobytes()).hexdigest())
            if key not in anchors:
                anchors[key] = rapid_text_anchors(frame)
            return anchors[key]
        scanned, info = scan_document(self.source, language=self.language, check_content=True, text_reader=read)
        if "seconds" in info.get("orientation", {}):
            self.timings["orientation_seconds"] = info["orientation"]["seconds"]
        transform = np.asarray(info['T_source_to_output'], np.float64)
        quad = cv2.perspectiveTransform(np.float32([full_quad(scanned)]), np.linalg.inv(transform))[0]
        # Kiểm tra được nắn trước khi nhận khung tự động.
        warp_selection(self.source, quad)
        self.scan_info = info
        self.set_selection(quad, rotation=0, origin='automatic')
        # Giữ nguyên pixel/kích thước scanner đã trả về; chỉ nắn lại khi người dùng sửa góc.
        self.scan_grid = self._unbalanced = None
        self.preview_cache = (scanned, transform)
        self._draft_preview = None
        self._preview_display = None
        self.timings['scan_seconds'] = perf_counter() - started

    def preview(self):
        if self.preview_cache is None:
            if self._draft_preview is not None:
                encoded, transform = self._draft_preview
                image = cv2.imdecode(np.frombuffer(encoded, np.uint8), cv2.IMREAD_COLOR)
                self._draft_preview = None
            else:
                image, transform = warp_selection(self.source, self.corners, self.rotation)
            self.preview_cache = (image, transform)
        if self.language == 'vie' and self.scan_grid is None:
            image, transform = self.preview_cache
            balanced, self.scan_grid = balance_grid(image)
            if self.scan_grid['applied']:
                self._unbalanced = (png_bytes(image), transform)
                self.preview_cache = (balanced, transform)
                self.confirmed_signature = None
        return self.preview_cache

    def app_metadata(self):
        image, transform = self.preview()
        return {'original_filename':self.filename, 'original_sha256':self.upload_sha256,
                'source_coordinate_space':'Decoded image after EXIF orientation; transparent pixels composited on white.',
                'original_size':list(self.source_size),
                'corners_source':self.corners.tolist(), 'rotation_clockwise':self.rotation*90,
                'T_source_to_scan':transform.tolist(), 'scan_size':[image.shape[1],image.shape[0]],
                'confirmed_selection_sha256':self.confirmed_signature, 'language':self.language,
                'selection_origin':self.selection_origin, 'scan_grid':self.scan_grid,
                'created_at':self.created_at, 'updated_at':datetime.now().astimezone().isoformat(),
                'scanner_status':self.scan_info['scanner_status'], 'user_confirmed':self.confirmed,
                'page_crop_check':self.scan_info.get('page_crop_check'),
                'orientation':self.scan_info.get('orientation'),
                'warnings':self.scan_info.get('warnings',[]), 'timings':dict(self.timings)}

    def confirm(self):
        image, _ = self.preview()
        if self.folder is None:
            self.created_at = datetime.now().astimezone().isoformat()
            self.folder = self.output_root/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
            self.folder.mkdir(parents=True, exist_ok=False)
        signature = self.signature()
        info = self.app_metadata()
        info.update(confirmed_selection_sha256=signature, user_confirmed=True)
        with tempfile.TemporaryDirectory(dir=self.folder) as temporary:
            staged = Path(temporary)
            (staged/'scan.png').write_bytes(png_bytes(image))
            atomic_json(staged/'metadata.json', {'app':info, 'scan_grid':self.scan_grid, 'ocr_status':'pending'})
            publish_ocr(staged, self.folder)
        self.confirmed_signature = signature
        self.result = None
        return self.folder

    def recognize(self):
        if not self.confirmed or self.folder is None:
            raise ValueError('Hãy xác nhận ảnh cắt trước khi nhận dạng.')
        staged = Path(tempfile.mkdtemp(prefix='.ocr-', dir=self.folder))
        try:
            (staged/'scan.png').write_bytes(png_bytes(self.preview()[0]))
            started = perf_counter()
            result = process_image(staged/'scan.png', self.language, input_type='scan',
                                   output_folder=staged, return_details=True, scan_grid=self.scan_grid,
                                   apply_ngram=None if self.language == 'vie' else False)
            self.timings['ocr_seconds'] = perf_counter() - started
        except Exception as error:
            if (staged/'text.txt').is_file() and (staged/'ocr.json').is_file():
                raise OSError(f'Chưa hoàn tất lưu. Kiểm tra các tệp tại {staged}. Chi tiết: {error}') from error
            shutil.rmtree(staged)
            if not (self.folder/'text.txt').exists():
                atomic_json(self.folder/'metadata.json', {'app':self.app_metadata(), 'ocr_status':'failed', 'error':str(error)})
            raise
        result['output_folder'] = str(self.folder)
        result['metadata'].update(app=self.app_metadata(), ocr_status='complete',
                                  source_image=str((self.folder/'scan.png').resolve()))
        try:
            atomic_json(staged/'metadata.json', result['metadata'])
            publish_ocr(staged, self.folder)
        except OSError as error:
            raise OSError(f'OCR đã đọc xong. Bản mới được giữ tại {staged}. Chi tiết: {error}') from error
        self.result = result
        shutil.rmtree(staged)
        return result

    def save_text(self, text):
        if not self.confirmed or self.result is None:
            raise ValueError('Chưa có kết quả OCR để lưu.')
        info = dict(self.result['metadata']['app'], text_edited=True,
                    updated_at=datetime.now().astimezone().isoformat())
        metadata = dict(self.result['metadata'], app=info)
        with tempfile.TemporaryDirectory(dir=self.folder) as temporary:
            staged = Path(temporary)
            (staged/'text.txt').write_text(text, encoding='utf-8')
            atomic_json(staged/'metadata.json', metadata)
            publish_ocr(staged, self.folder, ('text.txt', 'metadata.json'))
        self.result['text'] = text
        self.result['metadata'] = metadata


def recent_results(limit=10):
    if not APP_OUTPUT.exists():
        return []
    results = []
    for path in sorted(APP_OUTPUT.glob('*/metadata.json'), reverse=True):
        try:
            info = json.loads(path.read_text(encoding='utf-8'))
            if info.get('app',{}).get('user_confirmed') and (path.parent/'scan.png').is_file():
                results.append((path.parent, info))
        except (OSError, ValueError):
            continue
        if len(results) >= limit:
            break
    return results
