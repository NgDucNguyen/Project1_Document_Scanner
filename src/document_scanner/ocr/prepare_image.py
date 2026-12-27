"""Chuẩn bị ảnh riêng cho OCR, không cắt/nắn lại hoặc sửa nội dung trang."""
import cv2
import numpy as np


def balance_grid(image):
    """Ước lượng nền giấy, chỉ nâng sáng vùng tối trên bản dùng cho OCR."""
    height, width = image.shape[:2]
    small = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (400, 480),
                       interpolation=cv2.INTER_AREA)
    # P85 giảm ảnh hưởng của nét chữ tối trong mỗi ô.
    grid = np.percentile(small.reshape(12, 40, 10, 40), 85, axis=(1, 3))
    low, high = np.percentile(grid, [5, 95])
    gap = round(float(high - low), 2)
    target = float(np.median(grid))
    info = dict(gap=gap, threshold=60, target=target, applied=gap >= 60)
    if not info["applied"]:
        return image, info

    background = cv2.resize(grid.astype(np.float32), (width, height), interpolation=cv2.INTER_LINEAR)
    result = np.empty_like(image)
    # Xử lý từng dải để giới hạn bộ nhớ tạm khi ảnh điện thoại lớn.
    for start in range(0, height, 128):
        rows = slice(start, start + 128)
        bg = background[rows]
        gain = np.clip(target / np.maximum(bg, 1), 1, 1.8)
        weight = np.clip((target - bg.astype(float)) / 20, 0, 1)
        factor = (1 + (gain - 1) * weight).astype(np.float32)
        result[rows] = np.clip(image[rows] * factor[:, :, None] + .5, 0, 255)
    return result, info


def prepare_ocr_image(image, use_grid=False):
    grid = None
    if use_grid:
        image, grid = balance_grid(image)
    height,width=image.shape[:2]
    # Chữ nhỏ trên ảnh thấp phân giải cần thêm pixel cho bộ đọc, không sinh chi tiết mới.
    scale=min(2.0,max(1.0,1800/max(height,width)))
    prepared=cv2.resize(image,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC) if scale>1 else image
    scale_x=prepared.shape[1]/width
    scale_y=prepared.shape[0]/height
    # Trang đã đủ lớn giữ nguyên pixel; thêm viền không cải thiện hai ảnh chụp đối chứng.
    border=12 if scale>1 else 0
    if border:
        prepared=cv2.copyMakeBorder(prepared,border,border,border,border,cv2.BORDER_CONSTANT,value=(255,255,255))
    transform=np.array([[scale_x,0,border],[0,scale_y,border],[0,0,1]],np.float64)
    info = {'applied':scale>1,'method':'upscale_small_page_and_white_border' if scale>1 else 'original_size',
                     'scale_x':scale_x,'scale_y':scale_y,
                     'border':border,'source_size':[width,height],
                     'output_size':[prepared.shape[1],prepared.shape[0]],'T_scan_to_ocr':transform.tolist(),
                     'note':'Chỉ nội suy và thêm viền; không khôi phục chữ mờ hoặc nội dung đã mất.'}
    if grid is not None:
        info['grid'] = grid
        if grid['applied']:
            info['applied'] = True
            info['method'] = 'grid' + ('_upscale_and_border' if scale > 1 else '')
            info['note'] = 'Bù sáng nền theo lưới 12 × 10 trước khi chuẩn bị kích thước OCR.'
    return prepared, info
