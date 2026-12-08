# Kế hoạch 7 ngày cải thiện scanner

## Phạm vi chốt ngày 08/12/2026

- Sửa crop: ghép cụm cùng giấy bằng liên thông nền sáng, giữ tiêu đề/chân trang và kiểm tra hộp chữ vùng chính qua ma trận nắn. Cùng 8 trang phát triển đã xem: giữ đủ 1.288 → 1.578/1.583 hộp; còn 5 hộp thiếu. Không phải độ chính xác OCR/test độc lập. Bằng chứng cục bộ: `artifacts/scanner_dev/crop_guard_20261208/review_spatial.html`.
- Bỏ hoàn toàn tăng tương phản/làm trắng. `scan.png` là ảnh màu dùng chung xem/OCR; chỉ thêm `ocr_input.png` khi phóng/thêm viền. Giữ kiểm tra chất lượng/mặt nạ giấy; chưa đo tiết kiệm thời gian.
- Bỏ thay đổi bố cục và công cụ chấm toàn trang chưa commit để làm lại sau; bố cục trở về bản đã commit. Giữ ý tưởng: phát hiện/chia vùng trước nhận dạng, OCR từng vùng và ghép các dòng thành đoạn. Chưa triển khai; chưa có kết quả để kết luận cải thiện chữ/dấu.
- Người dùng tự viết báo cáo; không tự cập nhật Word/MD báo cáo. Mỗi lần sửa cần nêu thuật toán, mục đích, kết quả và giới hạn.

Các mục bên dưới là lịch sử kế hoạch trước cập nhật này.

**Cập nhật 19/11/2026.** DocAligner là scanner chính để tiếp tục kiểm thử; giữ Canny/Otsu làm đối chứng và Tesseract/FUNSD cho OCR tiếng Anh.

Báo cáo đầy đủ, phương pháp, số liệu và ảnh minh họa nằm trong [bản Markdown](bao_cao_tien_do_scanner.md) hoặc [bản Word](bao_cao_tien_do_scanner.docx). File này chỉ theo dõi công việc.

## Tiến độ

| Ngày | Công việc | Trạng thái |
| --- | --- | --- |
| 1 | Chốt tập phát triển, lưu cấu hình và kết quả mốc | Đã làm: 200 ảnh validation, cân bằng 5 nền |
| 2 | Phân tích lỗi Canny/Otsu/contour | Đã làm: thiếu khung tốt ngay từ bước tạo ứng viên |
| 3 | Cải thiện khung, mép ngoài và từ chối khung yếu | Đã làm: thêm cạnh xám/Lab, ngưỡng từ chối và cảnh báo |
| 4 | Thử DBNet cho vùng chữ dự phòng | Đã làm: bản thử mất nội dung, giữ Tesseract; mã thử không dùng đã gỡ |
| Bổ sung | Chạy toàn SmartDoc, thử mô hình bốn góc DocAligner | Đã làm: đủ 24.889 ảnh cho cả hai phương pháp |
| 5 | Kiểm thử ảnh mới, tiếng Việt và ảnh không có giấy | Đang làm: thử hai ảnh viết tay, dùng chung scanner với pipeline, nắn vùng chữ dự phòng và làm rõ ảnh; chưa đủ tập đánh giá/ảnh âm tính |
| 6 | Tổng hợp lỗi và chốt cấu hình sau kiểm thử thực tế | Đã chốt detector DocAligner và chấm test cuối: 4.201/4.202 đạt IoU ≥ 0,9; toàn luồng trên ảnh mới vẫn cần kiểm thử |
| 7 | Báo cáo và demo pipeline | Đã cập nhật báo cáo MD/Word về scan riêng, dự phòng và làm rõ ảnh; chưa hoàn tất đánh giá ngày 5 |

## Việc cần làm ở ngày 5

Đã có kiểm tra chất lượng theo quy tắc, thư mục scan ổn định cho từng ảnh và mốc minh họa trước/sau. Đã kiểm tra bổ sung 23 mẫu: giữ 864/1.583 hộp từ trên 8 trang FUNSD, phát hiện crop dự phòng bỏ khối chữ cùng trang. Hai ảnh tiếng Anh có TXT cải thiện CER/WER sau tăng cường; 6 ROI âm từ một ảnh bị từ chối. Ưu tiên sửa giữ nội dung, rồi kiểm thử độc lập; chưa coi toàn luồng scan đã hoàn thiện.

1. Chuẩn bị tập riêng gồm ảnh tiếng Việt, tiếng Anh, giấy gần màu nền, bóng đổ, góc nghiêng và ảnh không có giấy. Không lấy lại frame SmartDoc để gọi là ảnh mới.
2. Lập danh sách nguồn ảnh; thống nhất cách xử lý sách, nhiều trang và tài liệu bị che trước khi chấm.
3. Gán bốn góc cho ảnh có trang giấy; ảnh không có tài liệu ghi nhãn âm tính. Giữ nhãn ngoài luồng dự đoán.
4. Chạy DocAligner và classic trên cùng danh sách, lưu góc và ảnh sau nắn. Kiểm tra mất lề, tiêu đề, chân trang và dấu tiếng Việt.
5. Tổng hợp IoU, tỷ lệ bỏ sót, tỷ lệ nhận nhầm trên ảnh âm tính và thời gian chạy. Với mẫu có TXT chuẩn, đo thêm CER/WER sau pipeline.

Chưa xác minh dữ liệu huấn luyện sẵn của DocAligner có trùng SmartDoc. Vì vậy không dùng điểm SmartDoc cao để thay cho kiểm thử độc lập này.

## Kết quả và quy tắc theo dõi

**Bổ sung 22/11/2026:** đã sửa giữ mục 3 ở `anh_thu.png`, thêm chọn hướng đọc và thử `--ocr-engine rapidocr` trên ba ảnh chụp cùng trang mới. Cả ba đã xuất scan/TXT; OCR vẫn có từ sai/dòng yếu, chưa có TXT chuẩn để chấm. Hai ảnh cũ có nhãn giữ CER 0% và 1,06% trong kiểm tra lại bằng Tesseract. Đã chọn RapidOCR làm mặc định sau phép đo FUNSD; chưa đo lại toàn bộ scanner. Xem mục 4.1 báo cáo và README để chạy luồng thử.

**Đầu vào đã chốt sau đối chiếu:** RapidOCR đọc bản màu sau cắt/nắn (`scan_color.png` → `ocr_input.png` nếu cần phóng), không đọc `scan.png` tăng cường. Đã thử cả hai bản trên cùng ba ảnh; bản tăng cường gây phân mảnh dòng, rõ nhất ảnh …5232 (18 → 48). Chưa có TXT nên chưa tính CER/WER. Việc tiếp theo là chuẩn bị nhãn đúng cho trang này và thêm tài liệu độc lập; không dùng đoạn mẫu `english_01.txt` khác nội dung làm nhãn.

- [Bảng so sánh chính](results/scanner_comparison.csv).
- [Danh sách 200 ảnh phát triển](results/scanner_dev_manifest.csv).
- Ảnh so sánh cục bộ: `artifacts/scanner_dev/comparison/`.
- Dùng tên lượt chạy mới, giữ kết quả mốc; không chạy lại toàn bộ chỉ vì sửa tài liệu.
- Xem [README](../README.md) để lấy lệnh hiện hành và [AGENTS.md](../AGENTS.md) để biết quy tắc làm việc trong dự án.
- [Nhật ký thử nghiệm trước khi dọn cấu trúc](history/scanner_experiments_2026-11-17.md) chỉ để đối chiếu lịch sử.

## Bổ sung OCR tiếng Việt ngày 22 tháng 11

Đã bổ sung --lang vie: RapidOCR tìm dòng + Tesseract vie_best đọc từng dòng màu đã nắn. Theo dõi sáu ảnh Trang1–Trang6 như một tài liệu phát triển; chưa có TXT chuẩn toàn trang. Việc tiếp theo: đối chiếu nội dung và crop, gán nhãn độc lập rồi đo CER/WER có dấu. Tiếng Anh vẫn dùng RapidOCR. Lệnh ở README.
