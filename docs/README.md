# Mục lục Project 1 · Document Scanner

## Tài liệu hiện tại

- **Tuần 16** — [Báo cáo Word có hình](bao_cao_tien_do_tuan_16.docx) và [bản Markdown](bao_cao_tien_do_scanner.md).
- **Cuối kỳ** — [Báo cáo PDF](bao_cao_cuoi_ky/Bao_cao_Project_1.pdf) và [slide PowerPoint](bao_cao_cuoi_ky/Project1_Slides.pptx). Xem luồng xử lý ở mục 2.3 hoặc slide 4.
- **Chỉnh sửa LaTeX** — Mở [main.tex](bao_cao_cuoi_ky/main.tex) bằng XeLaTeX. Khi chuyển máy, dùng gói `docs/noi_bo/Project1_LaTeX.zip` hoặc chép thêm thư mục `hinh/` cạnh mã nguồn. Git không lưu các ảnh rời.
- **Chỉ trên máy dự án** — Thư mục `noi_bo/` giữ kịch bản báo cáo tuần 16, bản PDF của slide và gói LaTeX kèm 14 hình. Các đường dẫn tới dữ liệu và kết quả thử nghiệm bên dưới cũng chỉ dùng cục bộ.

## Công cụ chạy từ gốc dự án

- [Huấn luyện](../tools/training/) gồm chuẩn bị FUNSD, tinh chỉnh Tesseract và tạo N-gram. Các lệnh cũ trong mục 7 của báo cáo dùng đường dẫn mới `tools/training/finetune_vietnamese.py`, giữ nguyên tham số.
- [Quét ảnh](../tools/scanning/) gồm chạy theo lô và chỉnh góc thủ công ngoài Streamlit.
- [Đánh giá](../tools/evaluation/) gồm kiểm tra phát hiện góc, chấm IoU, kiểm tra chất lượng ảnh và chấm OCR theo vùng.

Chạy `python tools/scanning/scan.py --help` để xem tham số. Các lệnh chạy ứng dụng và xử lý một ảnh trong [README](../README.md) giữ nguyên.

## Mở nhanh khi báo cáo

| Cần trình bày | Mở tệp |
| --- | --- |
| Canny/Otsu và DocAligner | [Bảng SmartDoc](results/scanner_comparison.csv) · [Ảnh đối chiếu](../artifacts/scanner_dev/comparison/) |
| Cắt giữ nội dung | [Ảnh sau sửa](../artifacts/scanner_dev/crop_guard_20261223/after_final/) · [Giải thích thuật toán](ghi_chu_cai_tien.md) |
| Đọc nhiều cột | [Khung từng vùng](../artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/region_check.jpg) |
| Adaptive OCR | [Đo trên các khung dòng cố định](../artifacts/ocr/adaptive_lines_20261227/fast.json) · [TXT Trang 1](../artifacts/ocr/adaptive_lines_20261227/fast_Trang1.txt) |
| Bù bóng và tìm dòng thiếu trên đề CSDL | [Ảnh](../data/processed/pipeline/20261227_163941_523078/scan.png) · [TXT](../data/processed/pipeline/20261227_163941_523078/text.txt) · [Chi tiết](../data/processed/pipeline/20261227_163941_523078/ocr.json) |
| Tốc độ, xử lý 5 ảnh, ZIP | [Số liệu thử nghiệm](../artifacts/review_ui_20261224/queue_20261227.json) · [Lịch sử trên máy](../data/processed/app/) |

**Tìm hướng.** Trên cùng bốn ảnh, tổng thời gian xét bốn góc xoay giảm từ 88,44 xuống 43,64 giây khi dùng vùng giữa. Cả bốn ảnh giữ hướng cũ. Phép đo chạy một lượt cho mỗi cách, có thời gian mở worker và chưa bao gồm cắt hay OCR cuối. Nếu không đủ bằng chứng, chương trình vẫn kiểm tra toàn trang.

**Thử nhiều trang.** Luồng xử lý của ứng dụng đã xác nhận, OCR và xuất đúng thứ tự năm ảnh thật, gồm một trang xoay ngang. Tổng thời gian scan 74,89 giây và OCR 23,28 giây trong lượt này. Kiểm thử Streamlit với mười trang mô phỏng dùng bộ đọc giả để kiểm tra điều hướng và xuất ZIP. Chưa đo thao tác tải tệp trong trình duyệt thật.

## Lưu trữ và chuyển máy

- `data/raw/` giữ ảnh và nhãn gốc. `data/processed/app/` là lịch sử giao diện. `data/processed/pipeline/` giữ các lần chạy CLI và các mốc được manifest tham chiếu.
- `models/` chứa trọng số và bảng N-gram. [Gói chuyển máy](../artifacts/history/scanner_models_20261227.zip) dùng cho [cài đặt mới](../README.md#2-cài-đặt), không chứa ảnh cá nhân. Cần cài riêng Tesseract và RapidOCR.
- `artifacts/ocr/runtime/` là môi trường chạy. `artifacts/ocr/vie_finetune/` giữ dữ liệu cần cho huấn luyện lại. Không xóa toàn bộ `artifacts/`.
- `artifacts/history/ocr/` lưu các đối chiếu cũ. [Bản nén thử nghiệm](../artifacts/history/experiments_20261227.zip) chứa 2.860 tệp đã đối chiếu [SHA-256](../artifacts/history/experiments_20261227.json). Khi cần xem lại, giải nén vào thư mục riêng để tránh ghi đè. Các gói Python riêng của PhoBERT đã gỡ, không nằm trong bản nén.

## Mở kết quả trước và sau

| Nội dung | Mốc trước | Mốc sau đang giữ |
| --- | --- | --- |
| Crop giữ nội dung | 1.288/1.583 hộp từ trên 8 trang; mốc 08/12 đạt 1.578/1.583 | 23/12: 1.583/1.583 trên cùng 8 trang, giữ thêm năm mã số in dọc ở lề: [phương pháp và ảnh đối chiếu](ghi_chu_cai_tien.md) |
| OCR Việt — mốc fine-tune 08/12 | Tesseract vie_best: CER 1,50%, WER 4,77% | Tesseract fine-tune: CER 1,24%, WER 3,88% trên đầu vào cũ; đây là mốc lịch sử |
| OCR Việt — mã đã push / bản cải thiện 25/12 | Sáu trang: 116 lỗi ký tự; đề thi: CER 46,01% | Sáu trang: 115 lỗi; đề thi: CER 14,50%, cùng ảnh/khung/model và nhãn tạm: [bảng chi tiết](ghi_chu_cai_tien.md#13-đối-chiếu-13-thay-đổi-chưa-commit-với-bản-đã-push--2512) |
| Scan + OCR một ảnh | [Scan màu trước đổi bộ đọc](../data/processed/pipeline/20261208_171713_006400/scan.png) | [TXT model mặc định](../data/processed/pipeline/20261208_200043_354570/text.txt), [metadata](../data/processed/pipeline/20261208_200043_354570/metadata.json) |
| Báo cáo để đối chiếu nội dung | [Bản Word trước đợt cải tiến](../artifacts/ocr/report_20261130/before.docx) | [Word tuần 16](bao_cao_tien_do_tuan_16.docx) / [Markdown tuần 16](bao_cao_tien_do_scanner.md) |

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

## Lịch sử dọn tệp ngày 08/12/2026

Đã xóa 2.713 file sinh ra, khoảng 590,08 MiB: lượt pipeline trung gian, bản bố cục bị thay thế, checkpoint và dữ liệu train tạo lại được, ảnh render/PDF/QA báo cáo lặp, snapshot/cache cũ và hai trọng số thử không dùng. Không xóa dữ liệu gốc, nhãn, source đang chạy, model đang dùng hoặc ảnh đang được hai báo cáo/hướng dẫn liên kết.

[Danh sách file đã xóa và lý do](../artifacts/cleanup_20261208/two_weeks_cleanup_plan.json) / [kết quả dọn](../artifacts/cleanup_20261208/two_weeks_cleanup_result.json).
