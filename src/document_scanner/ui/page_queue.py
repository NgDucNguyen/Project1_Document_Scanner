"""Giữ trạng thái từng trang trong RAM, không chạy detector khi chỉ đổi trang."""
import hashlib
from io import BytesIO
import zipfile

from ui.workspace import ScanWorkspace


class PageQueue:
    def __init__(self):
        self.pages = []
        self.identities = []
        self.index = 0

    def sync(self, uploads, language='vie'):
        # Kiểm tra cả lượt trước khi thay danh sách để không mất trang đang chỉnh.
        if len(uploads) > 20 or sum(len(data) for _, data in uploads) > 100*1024*1024:
            raise ValueError('Mỗi lượt tối đa 20 ảnh và tổng dung lượng 100 MB.')
        existing = dict(zip(self.identities, self.pages))
        active = self.identities[self.index] if self.pages else None
        keys, pages = [], []
        for name, data in uploads:
            key = (name, hashlib.sha256(data).hexdigest())
            if key in keys:
                continue
            page = existing.get(key)
            if page is None:
                page = ScanWorkspace(data, name, language)
                page.ui_initialized = False
                page.release_images()
            keys.append(key)
            pages.append(page)
            if sum(p.source_size[0]*p.source_size[1] for p in pages) > 80_000_000:
                raise ValueError('Tổng ảnh vượt 80 megapixel. Hãy chia thành các lượt nhỏ hơn.')
        self.pages, self.identities = pages, keys
        self.index = keys.index(active) if active in keys else min(self.index, max(0,len(pages)-1))
        self.release_inactive()

    def release_inactive(self):
        for i, page in enumerate(self.pages):
            if i != self.index:
                page.release_images()

    def archive_signature(self):
        # Không đọc lại ảnh/hash ảnh đầy đủ khi chỉ đổi trang hay kéo góc.
        files = []
        for page in self.pages:
            files.append((page.filename, page.confirmed, page.language))
            if page.confirmed:
                for name in ('scan.png', 'text.txt'):
                    path = page.folder/name
                    if path.is_file():
                        stat = path.stat()
                        files.append((str(path), stat.st_size, stat.st_mtime_ns))
        return tuple(files)

    def archive(self):
        stream = BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            texts = []
            for i, page in enumerate(self.pages, 1):
                if not page.confirmed:
                    continue
                prefix = f'page_{i:03d}'
                archive.write(page.folder/'scan.png', prefix+'/scan.png')
                if page.result is not None:
                    text = page.result['text']
                    archive.writestr(prefix+'/text.txt', text.encode('utf-8'))
                    texts.append(f'--- Trang {i}: {page.filename} ---\n{text}')
            archive.writestr('text_all.txt', '\n\n'.join(texts).encode('utf-8'))
        return stream.getvalue()
