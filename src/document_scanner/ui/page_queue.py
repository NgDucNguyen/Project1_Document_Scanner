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
            keys.append(key)
            pages.append(page)
            if sum(p.source.shape[0]*p.source.shape[1] for p in pages) > 80_000_000:
                raise ValueError('Tổng ảnh vượt 80 megapixel. Hãy chia thành các lượt nhỏ hơn.')
        self.pages, self.identities = pages, keys
        self.index = keys.index(active) if active in keys else min(self.index, max(0,len(pages)-1))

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
