"""Chạy từ gốc dự án: python -m streamlit run app.py"""
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import streamlit as st

# Streamlit có thể được mở từ console Windows dùng cp1252/cp1258.
# Pipeline in thông báo tiếng Việt; log không được làm hỏng lượt OCR.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, 'reconfigure'):
        stream.reconfigure(encoding='utf-8', errors='replace')

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'src/document_scanner'))
from ui.workspace import ScanWorkspace, full_quad, png_bytes, recent_results
from ui.corner_editor import corner_editor
from ui.page_queue import PageQueue
from ocr.rapid_reader import use_worker
from ocr.worker_pool import RapidWorker


@st.cache_resource
def ocr_worker():
    return RapidWorker(idle_seconds=300)


st.set_page_config(page_title='Document Scanner', page_icon='📄', layout='wide', initial_sidebar_state='collapsed')
st.html('<style>'+(ROOT/'src/document_scanner/ui/style.css').read_text(encoding='utf-8')+'</style>')

for key, value in {'upload_epoch':0, 'editor_revision':0, 'selected_corner':0, 'editor_focus':False,
                   'text_epoch':0, 'history_open':False, 'language':'vie'}.items():
    if key not in st.session_state:
        st.session_state[key] = value


def invalidate_text_widget():
    # Không giữ vô hạn các ô TXT của những phiên chỉnh cũ trong session_state.
    for key in list(st.session_state):
        if key.startswith('text_edit_'):
            del st.session_state[key]
    st.session_state.text_epoch += 1


def display_path(folder):
    return str(folder.relative_to(ROOT)) if folder.is_relative_to(ROOT) else str(folder)


def reset_workspace():
    st.session_state.pop('workspace', None)
    st.session_state.pop('upload_identity', None)
    st.session_state.pop('page_queue', None)
    st.session_state.pop('prepared_zip', None)
    st.session_state.upload_epoch += 1
    st.session_state.editor_revision += 1
    invalidate_text_widget()


def language_changed():
    st.session_state.pop('prepared_zip', None)
    queue = st.session_state.get('page_queue')
    for work in queue.pages if queue else []:
        work.set_language(st.session_state.language)
    invalidate_text_widget()


def auto_detect(work):
    try:
        with st.spinner('Đang tìm vùng tài liệu… Ảnh phức tạp có thể cần thêm thời gian.'):
            with use_worker(ocr_worker()):
                work.automatic()
        work.last_error = None
    except Exception as error:
        work.last_error = str(error)
        if hasattr(error, 'info'):
            work.scan_info = error.info
    st.session_state.editor_revision += 1
    invalidate_text_widget()


def history():
    if not st.session_state.history_open:
        return
    with st.expander('Kết quả đã lưu trên máy', expanded=st.session_state.history_open):
        entries = recent_results()
        if not entries:
            st.caption('Chưa có kết quả. Hãy tải ảnh và xác nhận khung cắt để bắt đầu.')
            return
        index = st.selectbox('Chọn lượt xử lý', range(len(entries)),
                             format_func=lambda i: entries[i][1]['app']['original_filename']+' — '+entries[i][0].name,
                             key='history_selection')
        folder, info = entries[index]
        image_col, text_col = st.columns(2)
        with image_col:
            saved_png = (folder/'scan.png').read_bytes()
            st.image(saved_png, caption='Ảnh đã xác nhận', width='stretch')
            st.download_button('Tải ảnh đã lưu', saved_png, file_name='scan.png',
                               mime='image/png', key='history_image', on_click='ignore')
        with text_col:
            if info.get('ocr_status') == 'complete' and (folder/'text.txt').is_file():
                text = (folder/'text.txt').read_text(encoding='utf-8')
                st.text_area('Văn bản đã lưu', value=text, height=320, disabled=True, key='history_text_'+folder.name)
                st.download_button('Tải TXT đã lưu', text.encode('utf-8'), file_name='text.txt',
                                   mime='text/plain', key='history_txt', on_click='ignore')
            else:
                st.caption('Lượt này mới có ảnh cắt, chưa có văn bản nhận dạng hoàn tất.')
        st.caption('Thư mục: '+display_path(folder))


brand, nav = st.columns([3,1], vertical_alignment='center')
with brand:
    st.html('<div class="brand"><span class="brand-mark">▤</span>Document Scanner</div>')
with nav:
    if st.button('Kết quả đã lưu', icon=':material/history:', width='stretch'):
        st.session_state.history_open = not st.session_state.history_open

st.html('''<div class="hero"><h1>Hình ảnh thành văn bản</h1>
<p>Cắt gọn trang tài liệu, kiểm tra khung ảnh rồi lấy nội dung.<br>Tiếng Việt và tiếng Anh, xử lý ngay trên máy của bạn.</p></div>''')
current = st.session_state.get('workspace')
stage = 3 if current and current.result else 2 if current else 1
st.html('<div class="workflow">'+''.join(
    f'<span class="{"active" if i == stage else ""}"><b>{i}</b>{label}</span>'
    for i,label in enumerate(('Tải ảnh','Kiểm tra ảnh cắt','Nhận dạng và tải xuống'),1))+'</div>')

with st.container(border=True, key='upload_panel'):
    st.markdown('### Tải ảnh tài liệu')
    st.caption('Chọn nhiều ảnh cùng lúc. JPG, PNG, WebP; tối đa 25 MB/ảnh, 20 ảnh mỗi lượt.')
    uploaded = st.file_uploader('Chọn ảnh tài liệu', type=['jpg','jpeg','png','webp'],
                                accept_multiple_files=True, label_visibility='collapsed', key='source_upload_'+str(st.session_state.upload_epoch))
    st.radio('Ngôn ngữ nhận dạng', ['vie','eng'], format_func=lambda x:'Tiếng Việt' if x=='vie' else 'English',
             horizontal=True, key='language', on_change=language_changed)
    st.html('<div class="muted-note">Kết quả chỉ được lưu khi bạn xác nhận. Các trang chưa xem được giữ dạng ảnh nén.</div>')

st.html('<div class="privacy">Xử lý local. Ảnh không được gửi đến dịch vụ OCR bên ngoài.</div>')

if uploaded:
    if 'page_queue' not in st.session_state:
        st.session_state.page_queue = PageQueue()
    queue = st.session_state.page_queue
    try:
        previous_page = queue.pages[queue.index] if queue.pages else None
        identity = tuple((file.name, getattr(file, 'file_id', id(file)), file.size if hasattr(file, 'size') else len(file.getbuffer())) for file in uploaded)
        if identity != st.session_state.get('upload_identity'):
            queue.sync([(file.name, file.getvalue()) for file in uploaded], st.session_state.language)
            st.session_state.upload_identity = identity
            st.session_state.pop('prepared_zip', None)
        queue.release_inactive()
        if queue.pages[queue.index] is not previous_page:
            st.session_state.editor_revision += 1
            st.session_state.selected_corner = 0
            invalidate_text_widget()
    except ValueError as error:
        st.error(str(error))
        st.stop()

    work = queue.pages[queue.index]
    st.session_state.workspace = work
    if not getattr(work, 'ui_initialized', False):
        # Hoàn thành khung trước khi tạo nút chuyển trang và canvas.
        # Vẽ preview ngay trong lượt này, không rerun thêm sau detect.
        auto_detect(work)
        work.ui_initialized = True

    st.markdown('**Các trang đã tải lên**')
    for start in range(0, len(queue.pages), 6):
        columns = st.columns(6)
        for i in range(start, min(start+6, len(queue.pages))):
            page = queue.pages[i]
            with columns[i-start]:
                # Thumbnail nhỏ; giữ ảnh gốc để cắt và OCR.
                st.image(page.thumbnail, width='stretch')
                status = 'OCR xong' if page.result else 'Đã xác nhận' if page.confirmed else 'Chưa xác nhận'
                if st.button(f'Trang {i+1}', key=f'page_pick_{i}', width='stretch',
                             disabled=i == queue.index,
                             type='primary' if i == queue.index else 'secondary'):
                    queue.index = i
                    st.session_state.editor_revision += 1
                    st.session_state.selected_corner = 0
                    invalidate_text_widget()
                    st.rerun()
                st.caption(page.filename+' · '+status)

    previous, position, following = st.columns([1,2,1], vertical_alignment='center')
    with position:
        st.markdown(f'**Trang {queue.index+1}/{len(queue.pages)}** · '
                    f'{sum(p.confirmed for p in queue.pages)} trang đã xác nhận')
    with previous:
        if st.button('Trang trước', disabled=queue.index == 0, width='stretch'):
            queue.index -= 1
            st.session_state.editor_revision += 1
            invalidate_text_widget()
            st.rerun()
    with following:
        if st.button('Trang tiếp', disabled=queue.index == len(queue.pages)-1, width='stretch'):
            queue.index += 1
            st.session_state.editor_revision += 1
            invalidate_text_widget()
            st.rerun()

    st.divider()
    title, change_image = st.columns([3,1], vertical_alignment='center')
    with title:
        st.subheader('Kiểm tra khung tài liệu')
        st.caption(work.filename+f' · {work.source.shape[1]} × {work.source.shape[0]} px')
    with change_image:
        st.button('Bắt đầu lượt mới', on_click=reset_workspace, width='stretch')
    if work.last_error:
        st.info('Chưa tự tìm được khung phù hợp. Bạn vẫn có thể kéo bốn góc hoặc lấy cả ảnh.')
        with st.expander('Chi tiết khi tự cắt'):
            st.text(work.last_error)
    elif work.selection_origin == 'automatic' and not work.confirmed:
        status = work.scan_info.get('scanner_status')
        check = work.scan_info.get('page_crop_check') or {}
        if status == 'content_fallback':
            st.caption('Đã cắt theo vùng chữ. Kiểm tra tiêu đề và dòng cuối trước khi xác nhận.')
        elif status == 'uncertain':
            if check.get('clipped_boxes', 0) or 'page_crop_text_mismatch' in work.scan_info.get('warnings', []):
                st.warning('Khung có thể cắt mất chữ. Kéo các góc để giữ đủ nội dung trước khi xác nhận.')
            elif check.get('method') == 'main_region_box_projection':
                st.caption(f"Khung giữ đủ {check['protected_main_region_boxes']} vùng chữ chính đã phát hiện. Kiểm tra thêm mép giấy.")
            else:
                st.caption('Đã tìm thấy bốn góc nhưng chưa xác minh đủ nội dung. Kiểm tra khung trước khi xác nhận.')
        if 'reading_orientation_review' in work.scan_info.get('warnings', []):
            st.caption('Chưa xác định chắc hướng đọc. Bạn có thể xoay ảnh trước khi xác nhận.')

    original, preview_col = st.columns(2, gap='large')
    with original:
        st.markdown('**Ảnh gốc · chỉnh bốn góc**')
        st.caption('Kéo các điểm 1–4 theo mép giấy. Chọn điểm và dùng phím mũi tên để chỉnh nhỏ.')
        value = corner_editor(work.source, work.corners, st.session_state.editor_revision,
                              st.session_state.selected_corner, st.session_state.editor_focus,
                              encoded_image=work.editor_image(), page_key=work.upload_sha256[:16])
        st.session_state.editor_focus = False
        if value and value.get('revision') == st.session_state.editor_revision:
            points = np.asarray(value['points'], np.float32)*[work.source.shape[1]-1, work.source.shape[0]-1]
            changed = work.set_selection(points)
            st.session_state.selected_corner = int(value.get('selected',0)) % 4
            st.session_state.editor_focus = True
            if changed:
                invalidate_text_widget()
                st.rerun()
        detect_col, full_col = st.columns(2)
        with detect_col:
            if st.button('Tìm lại khung', icon=':material/crop_free:', width='stretch'):
                auto_detect(work)
                st.rerun()
        with full_col:
            if st.button('Lấy cả ảnh', width='stretch'):
                work.set_selection(full_quad(work.source), rotation=0)
                st.session_state.editor_revision += 1
                invalidate_text_widget()
                st.rerun()

    with preview_col:
        st.markdown('**Ảnh sau cắt**')
        st.caption('Kiểm tra đủ tiêu đề, nội dung và chân trang trước khi xác nhận.')
        valid = True
        try:
            preview, _ = work.preview()
            st.image(work.display_preview(), width='stretch')
        except ValueError as error:
            valid = False
            st.error(str(error)+' Kéo các góc theo thứ tự quanh tài liệu, không nối chéo.')
        rotate_left, rotate_right = st.columns(2)
        with rotate_left:
            if st.button('Xoay trái 90°', width='stretch'):
                work.set_selection(work.corners, work.rotation-1)
                invalidate_text_widget()
                st.rerun()
        with rotate_right:
            if st.button('Xoay phải 90°', width='stretch'):
                work.set_selection(work.corners, work.rotation+1)
                invalidate_text_widget()
                st.rerun()
        confirm_label = ('Xác nhận & Trang tiếp' if queue.index < len(queue.pages)-1
                         else 'Hoàn tất chỉnh ảnh') if len(queue.pages)>1 else 'Xác nhận ảnh cắt'
        if st.button(confirm_label,
                     type='primary', width='stretch', disabled=not valid,
                     icon=':material/check:'):
            if not work.confirmed:
                try:
                    work.confirm()
                except OSError as error:
                    st.error(f'Chưa lưu được ảnh cắt. Hãy kiểm tra quyền ghi và thử lại. {error}')
                    st.stop()
            if queue.index < len(queue.pages)-1:
                queue.index += 1
                st.session_state.editor_revision += 1
                invalidate_text_widget()
            st.rerun()
        if work.confirmed:
            st.caption('Đã xác nhận ảnh cắt.')

    if work.confirmed:
        st.divider()
        run_col, image_download = st.columns([2,1], vertical_alignment='center')
        with run_col:
            st.subheader('Lấy nội dung văn bản')
            st.caption('Nhận dạng từ đúng ảnh cắt bạn vừa xác nhận.')
        with image_download:
            st.download_button('Tải ảnh PNG', (work.folder/'scan.png').read_bytes(),
                               file_name=Path(work.filename).stem+'_scan.png', mime='image/png',
                               width='stretch', on_click='ignore')
        if st.button('Nhận dạng lại' if work.result else 'Nhận dạng văn bản',
                     type='primary', icon=':material/text_fields:'):
            try:
                with st.spinner('Đang nhận dạng và soát dấu trên máy…' if work.language == 'vie' else 'Đang nhận dạng văn bản…'):
                    with use_worker(ocr_worker()):
                        work.recognize()
                invalidate_text_widget()
                st.rerun()
            except Exception as error:
                st.error('Chưa hoàn tất lượt OCR. Xem chi tiết bên dưới để kiểm tra kết quả lưu.')
                with st.expander('Chi tiết lỗi OCR', expanded=True):
                    st.text(str(error))
        if work.result is not None:
            edited = st.text_area('Nội dung nhận dạng', value=work.result['text'], height=420,
                                  key='text_edit_'+str(st.session_state.text_epoch))
            dirty = edited != work.result['text']
            save_col, download_col = st.columns(2)
            with save_col:
                if st.button('Lưu nội dung đã chỉnh', disabled=not dirty, width='stretch'):
                    try:
                        work.save_text(edited)
                    except OSError as error:
                        st.error(f'Chưa lưu được bản chỉnh. Hãy đóng tệp đang mở và thử lại. {error}')
                        st.stop()
                    st.rerun()
            with download_col:
                st.download_button('Tải văn bản TXT', work.result['text'].encode('utf-8'),
                                   file_name=Path(work.filename).stem+'.txt', mime='text/plain',
                                   disabled=dirty, width='stretch', on_click='ignore')
            if dirty:
                st.caption('Nội dung vừa chỉnh chưa lưu. Nhấn “Lưu nội dung đã chỉnh” trước khi tải TXT.')
            else:
                st.caption('Bạn có thể sửa ký tự trong ô văn bản rồi lưu lại trước khi tải.')
        st.caption('Đã lưu trên máy: '+display_path(work.folder))
    if len(queue.pages) > 1:
        st.divider()
        confirmed_count = sum(p.confirmed for p in queue.pages)
        st.subheader('Xử lý nhiều trang')
        st.caption(f'{confirmed_count}/{len(queue.pages)} trang đã xác nhận. '
                   'OCR chỉ xử lý trang đã xác nhận và chưa có kết quả.')
        if st.button('OCR các trang đã xác nhận', disabled=not confirmed_count, type='primary'):
            progress = st.progress(0, text='Chuẩn bị nhận dạng…')
            errors = []
            for i, page in enumerate(queue.pages):
                if page.confirmed and page.result is None:
                    try:
                        with use_worker(ocr_worker()):
                            page.recognize()
                    except Exception as error:
                        errors.append(f'Trang {i+1}: {error}')
                    finally:
                        if i != queue.index:
                            page.release_images()
                progress.progress((i+1)/len(queue.pages), text=f'Đã kiểm tra trang {i+1}/{len(queue.pages)}')
            invalidate_text_widget()
            if errors:
                st.error('Một số trang chưa nhận dạng được; có thể thử lại.')
                st.text('\n'.join(errors))
            else:
                st.rerun()
        if confirmed_count:
            signature = queue.archive_signature()
            prepared = st.session_state.get('prepared_zip')
            if prepared is not None and prepared[0] != signature:
                st.session_state.pop('prepared_zip', None)
                prepared = None
            if st.button('Chuẩn bị ZIP để tải'):
                with st.spinner('Đang tạo ZIP…'):
                    st.session_state.prepared_zip = (signature, queue.archive())
                st.rerun()
            if prepared is not None:
                st.download_button('Tải kết quả các trang (ZIP)', prepared[1],
                                   file_name='document_scanner.zip', mime='application/zip', on_click='ignore')
            st.caption('ZIP gồm ảnh đã xác nhận, TXT của trang OCR xong và text_all.txt theo thứ tự trên.')
        else:
            st.session_state.pop('prepared_zip', None)
else:
    st.session_state.pop('page_queue', None)
    # Xóa khỏi RAM khi người dùng bỏ ảnh ở uploader; không xóa lượt đã lưu trên máy.
    st.session_state.pop('workspace', None)
    st.session_state.pop('upload_identity', None)
    st.session_state.pop('prepared_zip', None)

history()
