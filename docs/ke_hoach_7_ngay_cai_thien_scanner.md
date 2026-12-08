# Kế hoạch công việc tiếp theo

**Mốc hiện tại 08/12/2026:** scanner DocAligner + crop dự phòng đã sửa giữ nội dung; OCR Anh RapidOCR, OCR Việt RapidOCR tìm dòng + Tesseract fine-tune. Đã bỏ tăng cường ảnh và nhánh VietOCR. Xem [mục lục đối chiếu hai mốc](README.md) để mở kết quả.

## Đã hoàn thành và giới hạn

- Crop: 1.288 → 1.578/1.583 hộp từ giữ đủ trên 8 trang phát triển đã xem; còn 5 hộp thiếu. Không phải độ chính xác OCR hoặc kiểm thử độc lập.
- Pilot LSTM: 288 train/72 validation tổng hợp, normal:focus 5:1, LR 0,0001, max 200 vòng; không dùng ảnh/TXT sáu trang thật để train. Sáu trang cùng tài liệu: CER/WER 1,50%/4,77% → 1,24%/3,88%. Nhãn thật chưa kiểm chứng, tiêu đề THỬ vẫn sai; có lỗi mới. Người dùng đã chọn bản fine-tune làm mặc định.
- Dữ liệu/checkpoint/đầu ra trung gian đã rút gọn. Giữ manifest/log/kết quả/TXT và ví dụ; tái tạo train bằng run-name mới. Hai báo cáo người dùng đang chỉnh được giữ nguyên.

## Bảy bước tiếp theo — chưa triển khai

| Ngày | Công việc | Bằng chứng cần có |
| --- | --- | --- |
| 1 | Tách phát hiện khung khỏi nhận dạng, ghi tọa độ dòng/vùng | Ảnh có khung và JSON; chưa đổi bộ đọc hoặc tự sửa chữ |
| 2 | Chia vùng/cột bằng khoảng trắng và hình học trước OCR | Trang một cột, hai cột, tiêu đề và vùng chưa rõ; không lấy nhãn để quyết định |
| 3 | OCR dòng trong từng vùng, đưa tọa độ về ảnh scan | Không thiếu/lặp dòng, không cắt dấu ở biên, giữ đầu ra thô |
| 4 | Gom đoạn, giữ gạch đầu dòng và thụt lề | Đối chiếu cùng ảnh; phân biệt dấu câu với ký hiệu đầu mục, không tự chèn ký hiệu bị bỏ sót |
| 5 | Chấm riêng nhận chữ và thứ tự đọc | CER/WER cùng danh sách; kiểm tra đảo dòng, trộn cột, mất đoạn và lỗi mới |
| 6 | Thử tài liệu Anh/Việt độc lập, ảnh không có giấy | Nhãn được rà; giữ ảnh thất bại trong mẫu số, đo thời gian thật không cache |
| 7 | Chốt phương án và chuẩn bị bằng chứng | Bảng trước/sau, ảnh, TXT và lỗi còn lại. Người dùng tự viết báo cáo |

Mỗi thay đổi cần nêu thuật toán, lý do và kết quả/giới hạn. Chỉ chạy toàn SmartDoc khi được yêu cầu hoặc đã thống nhất cần đo; không thay ngưỡng theo test đã mở. Giữ Canny/Otsu làm đối chứng.
