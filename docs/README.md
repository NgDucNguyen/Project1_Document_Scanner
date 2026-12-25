# Tài liệu và đối chiếu hai mốc

**Cập nhật 25/12/2026.** Đây là mục lục các mốc so sánh; không phải bản báo cáo mới. Người dùng tự viết báo cáo. Kết quả hiện tại xem mục 11–13 trong ghi chú cải tiến; số liệu các mốc cũ được giữ để đối chiếu.

## Mở kết quả trước và sau

| Nội dung | Mốc trước | Mốc sau đang giữ |
| --- | --- | --- |
| Crop giữ nội dung | 1.288/1.583 hộp từ trên 8 trang; mốc 08/12 đạt 1.578/1.583 | 23/12: 1.583/1.583 trên cùng 8 trang, giữ thêm năm mã số in dọc ở lề: [phương pháp và ảnh đối chiếu](ghi_chu_cai_tien.md) |
| OCR Việt — mốc fine-tune 08/12 | Tesseract vie_best: CER 1,50%, WER 4,77% | Tesseract fine-tune: CER 1,24%, WER 3,88% trên đầu vào cũ; đây là mốc lịch sử |
| OCR Việt — mã đã push / bản cải thiện 25/12 | Sáu trang: 116 lỗi ký tự; đề thi: CER 46,01% | Sáu trang: 115 lỗi; đề thi: CER 14,50%, cùng ảnh/khung/model và nhãn tạm: [bảng chi tiết](ghi_chu_cai_tien.md#13-đối-chiếu-13-thay-đổi-chưa-commit-với-bản-đã-push--2512) |
| Scan + OCR một ảnh | [Scan màu trước đổi bộ đọc](../data/processed/pipeline/20261208_171713_006400/scan.png) | [TXT model mặc định](../data/processed/pipeline/20261208_200043_354570/text.txt), [metadata](../data/processed/pipeline/20261208_200043_354570/metadata.json) |
| Báo cáo để đối chiếu nội dung | [Bản Word trước đợt cải tiến](../artifacts/ocr/report_20261130/before.docx) | [Word đang chỉnh](bao_cao_tien_do_scanner.docx) / [Markdown đang chỉnh](bao_cao_tien_do_scanner.md) |

Crop và OCR là hai phép đo khác nhau, không cộng thành một độ chính xác. OCR dùng sáu trang của cùng một tài liệu, TXT tham chiếu chưa kiểm chứng độc lập và cùng ảnh/khung cũ để so bộ đọc. Chưa phải test độc lập hoặc đánh giá toàn scanner hiện tại. Tiêu đề THỬ vẫn có thể thành THỦ, có chữ mới bị sai. Hai báo cáo được giữ nguyên, nội dung lịch sử trong đó không tự cập nhật theo code mới.

## Những mốc cần giữ

- **Bảy trang baseline OCR:** [manifest nguồn/ảnh/nhãn/dự đoán](../artifacts/ocr/day3_20261130/prediction_manifest.json). Các thư mục pipeline được manifest trỏ đến vẫn còn.
- **Fine-tune hiện tại:** [summary.json](../artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/summary.json), [kết quả sáu trang](../artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/real_results.json); TXT từng trang ở `artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/real/Trang1/` đến `Trang6/`.
- **Dữ liệu train:** còn manifest/seed/font/hash, log, cấu hình, kết quả và 8 ảnh/nhãn minh họa. Đã bỏ lstmf/box/checkpoint và ảnh tổng hợp còn lại; muốn tái tạo phải dùng run-name mới theo README.
- **Model:** giữ bản gốc `models/tesseract_vi/`, bản mặc định `models/tesseract_vi_finetuned/`, DocAligner, FUNSD Anh và model nền để train lại tiếng Anh. Trọng số thử không được chọn đã gỡ; giữ metadata nguồn/hash và số liệu đối chứng.
- **Detect toàn SmartDoc:** giữ `full_detection_v1/`, `docaligner_t8_full/`, `docaligner_final_20261119/` trong `artifacts/scanner_dev/`; xem [bảng chính](results/scanner_comparison.csv).
- **Nguồn kiểm thử bố cục tiếp theo:** giữ kết quả FUNSD validation, RDTAG và mốc so sánh 50/57 trang. Đây là dữ liệu phát triển/lịch sử, không phải code chia vùng mới đã triển khai.

## Hướng dẫn đang dùng

- [Ghi chú cải tiến](ghi_chu_cai_tien.md): mục 8 có thuật toán/công thức/giả mã; mục 9 ghi UI/RAM; mục 11–13 ghi sửa viền, tỷ lệ lỗi đề thi và so mã trước/sau. Mục train là hồ sơ thử cục bộ, không phải model được triển khai.
- [README: cài đặt và lệnh chạy](../README.md).
- Kế hoạch hoàn thiện tuần cuối nằm ở mục 7 của [báo cáo hiện tại](bao_cao_tien_do_scanner.md).
- [Thử OCR một ảnh](guides/thu_ocr_mot_anh.md).
- [Ghi chú detect](guides/ghi_chu_detect.md), [scanner](guides/phase2_scanner.md).
- [Dữ liệu và validation](guides/phase1_data.md), [nguồn dữ liệu](guides/data_sources.md).
- [OCR Anh lịch sử để tái tạo mô hình](history/week3_ocr_report.md). `history/` chỉ còn tài liệu/bảng được các hướng dẫn hiện tại tham chiếu; bản đã xóa có trong lịch sử Git.

## Phần đã dọn

Đã xóa 2.713 file sinh ra, khoảng 590,08 MiB: lượt pipeline trung gian, bản bố cục bị thay thế, checkpoint và dữ liệu train tạo lại được, ảnh render/PDF/QA báo cáo lặp, snapshot/cache cũ và hai trọng số thử không dùng. Không xóa dữ liệu gốc, nhãn, source đang chạy, model đang dùng hoặc ảnh đang được hai báo cáo/hướng dẫn liên kết.

[Danh sách file đã xóa và lý do](../artifacts/cleanup_20261208/two_weeks_cleanup_plan.json) / [kết quả dọn](../artifacts/cleanup_20261208/two_weeks_cleanup_result.json). Không commit/push trong lượt dọn này.
