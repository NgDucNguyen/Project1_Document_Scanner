"""Ảnh ở RAM khi chỉnh; chỉ lưu trong một thư mục sau khi người dùng xác nhận."""
from datetime import datetime
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import uuid
import warnings

import cv2
import numpy as np
from PIL import Image, ImageOps

from scanner.geometry import build_scan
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
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


class ScanWorkspace:
    def __init__(self, payload, filename, language='vie', output_root=None):
        self.source = decode_upload(payload)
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
        self.preview_cache = None
        self.created_at = None
        self.last_error = None
        self.selection_origin = 'full_image'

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
            self.selection_origin = origin

    def set_language(self, language):
        if language not in ('eng','vie'):
            raise ValueError('Ngôn ngữ không hợp lệ.')
        if language != self.language:
            self.language = language
            self.result = None

    def automatic(self):
        anchors = {}
        def read(frame, language=None, tessdata_dir=None):
            key = (frame.shape, hashlib.sha256(frame.tobytes()).hexdigest())
            if key not in anchors:
                anchors[key] = rapid_text_anchors(frame)
            return anchors[key]
        scanned, info = scan_document(self.source, language=self.language, check_content=True, text_reader=read)
        transform = np.asarray(info['T_source_to_output'], np.float64)
        quad = cv2.perspectiveTransform(np.float32([full_quad(scanned)]), np.linalg.inv(transform))[0]
        # Kiểm tra được nắn trước khi nhận khung tự động.
        warp_selection(self.source, quad)
        self.scan_info = info
        self.set_selection(quad, rotation=0, origin='automatic')
        # Giữ nguyên pixel/kích thước scanner đã trả về; chỉ nắn lại khi người dùng sửa góc.
        self.preview_cache = (scanned, transform)

    def preview(self):
        if self.preview_cache is None:
            image, transform = warp_selection(self.source, self.corners, self.rotation)
            self.preview_cache = (image, transform)
        return self.preview_cache

    def app_metadata(self):
        image, transform = self.preview()
        return {'original_filename':self.filename, 'original_sha256':self.upload_sha256,
                'source_coordinate_space':'Decoded image after EXIF orientation; transparent pixels composited on white.',
                'original_size':[self.source.shape[1],self.source.shape[0]],
                'corners_source':self.corners.tolist(), 'rotation_clockwise':self.rotation*90,
                'T_source_to_scan':transform.tolist(), 'scan_size':[image.shape[1],image.shape[0]],
                'confirmed_selection_sha256':self.confirmed_signature, 'language':self.language,
                'selection_origin':self.selection_origin,
                'created_at':self.created_at, 'updated_at':datetime.now().astimezone().isoformat(),
                'scanner_status':self.scan_info['scanner_status'], 'user_confirmed':self.confirmed,
                'warnings':self.scan_info.get('warnings',[])}

    def _clear_ocr(self):
        # Chỉ xóa các đầu ra OCR do ứng dụng quản lý trong thư mục lượt này.
        for name in OCR_FILES:
            (self.folder/name).unlink(missing_ok=True)

    def confirm(self):
        image, _ = self.preview()
        if self.folder is None:
            self.created_at = datetime.now().astimezone().isoformat()
            self.folder = self.output_root/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
            self.folder.mkdir(parents=True, exist_ok=False)
        self._clear_ocr()
        (self.folder/'scan.png').write_bytes(png_bytes(image))
        self.confirmed_signature = self.signature()
        self.result = None
        atomic_json(self.folder/'metadata.json', {'app':self.app_metadata(), 'ocr_status':'pending'})
        return self.folder

    def recognize(self):
        if not self.confirmed or self.folder is None:
            raise ValueError('Hãy xác nhận ảnh cắt trước khi nhận dạng.')
        # Khôi phục đúng preview đã xác nhận, kể cả khi file trên đĩa bị đổi.
        (self.folder/'scan.png').write_bytes(png_bytes(self.preview()[0]))
        self._clear_ocr()
        atomic_json(self.folder/'metadata.json', {'app':self.app_metadata(),'ocr_status':'running'})
        try:
            result = process_image(self.folder/'scan.png', self.language, input_type='scan',
                                   output_folder=self.folder, return_details=True)
            result['metadata']['app'] = self.app_metadata()
            result['metadata']['ocr_status'] = 'complete'
            atomic_json(self.folder/'metadata.json', result['metadata'])
            self.result = result
            return result
        except Exception as error:
            self.result = None
            self._clear_ocr()
            atomic_json(self.folder/'metadata.json', {'app':self.app_metadata(), 'ocr_status':'failed', 'error':str(error)})
            raise

    def save_text(self, text):
        if not self.confirmed or self.result is None:
            raise ValueError('Chưa có kết quả OCR để lưu.')
        (self.folder/'text.txt').write_text(text, encoding='utf-8')
        self.result['text'] = text
        self.result['metadata']['app']['text_edited'] = True
        self.result['metadata']['app']['updated_at'] = datetime.now().astimezone().isoformat()
        atomic_json(self.folder/'metadata.json', self.result['metadata'])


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
