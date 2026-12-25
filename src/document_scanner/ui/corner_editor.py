"""Canvas kéo bốn góc, dùng API component v2 có sẵn; không tải JS từ CDN."""
import base64
from pathlib import Path

import cv2
import streamlit as st

ASSETS = Path(__file__).parent

EDITOR_HTML = '''<div class="editor"><canvas tabindex="0" role="img" aria-label="Ảnh gốc với bốn góc cắt có thể kéo"></canvas>
<div class="tools"><span class="coordinates" aria-live="polite">Chọn và kéo một góc.</span><button type="button">Chọn góc tiếp</button></div></div>'''
EDITOR_CSS = '''.editor{font:14px 'Segoe UI',sans-serif;color:#344054}canvas{display:block;margin:auto;border-radius:8px;touch-action:none;background:#edf0f5;outline:none}canvas:focus-visible{outline:3px solid #bba0f9;outline-offset:3px}.tools{display:flex;justify-content:space-between;gap:10px;align-items:center;margin:12px 0 4px;min-height:34px}.coordinates{font-size:13px}button{font:inherit;color:#6d28d9;background:white;border:1px solid #d9c8f5;border-radius:7px;padding:7px 12px;cursor:pointer}button:focus-visible{outline:3px solid #bba0f9}'''

_component = st.components.v2.component('document_scanner.corner_editor', html=EDITOR_HTML,
                                       css=EDITOR_CSS, js=(ASSETS/'corner_editor.js').read_text(encoding='utf-8'))


def corner_editor(image, points, revision, selected=0, focus=False, encoded_image=None, page_key='page'):
    h, w = image.shape[:2]
    if encoded_image is None:
        scale = min(1, 1300/max(h,w))
        preview = cv2.resize(image, (round(w*scale),round(h*scale))) if scale < 1 else image
        encoded = cv2.imencode('.jpg', preview, [cv2.IMWRITE_JPEG_QUALITY,90])[1]
        encoded_image = 'data:image/jpeg;base64,'+base64.b64encode(encoded).decode('ascii')
    value = _component(key=f'crop_canvas_{page_key}_{revision}', data={
        'image':encoded_image,
        'points':(points/[w-1,h-1]).tolist(), 'size':[w,h],
        'revision':revision, 'selected':selected, 'focus':focus,
    }, on_selection_change=lambda: None)
    return value.selection
