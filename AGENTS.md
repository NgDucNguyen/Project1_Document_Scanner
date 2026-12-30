# Hướng dẫn làm việc với Project 1 Document Scanner

## Đọc trước khi thay đổi

- `README.md`: cài đặt, cấu trúc và các lệnh hiện hành.
- `docs/bao_cao_tien_do_scanner.md`: báo cáo và kết quả hiện tại; bản Word `docs/bao_cao_tien_do_tuan_16.docx` phục vụ trình bày.
- Mục 7 cuối `docs/bao_cao_tien_do_scanner.md` và bản Word: kết quả, giới hạn và việc cần hoàn thiện tuần cuối; file kế hoạch 7 ngày cũ đã được bỏ.
- Chỉ đọc `docs/history/` khi cần đối chiếu lịch sử. Không lấy lệnh hoặc tên file cũ ở đó làm hướng dẫn hiện tại.
- Kiểm tra `git status` trước khi sửa, giữ nguyên thay đổi của người dùng nếu chưa rõ mục đích.

## Các quyết định đang áp dụng

- Scanner mặc định DocAligner FastViT-T8 đã huấn luyện sẵn, ONNX/OpenCV. Giữ Canny/Otsu trong classic.py để đối chứng. Dự án chưa train/fine-tune DocAligner; chưa xác minh trùng dữ liệu huấn luyện với SmartDoc.
- OCR Anh mặc định RapidOCR 3.10.0/ONNX Runtime 1.32.0, PP-OCRv6 small; Tesseract/FUNSD là đối chứng. RapidOCR cung cấp khung dòng cho hướng/crop trong pipeline; scan riêng dùng Tesseract làm bằng chứng chữ.
- OCR Việt mặc định RapidOCR tìm dòng + Tesseract LSTM fine-tune, nắn dòng màu, PSM 7, chỉ PSM 13 khi rỗng. MODEL_DIR=models/tesseract_vi_finetuned, SHA-256 ca9d2fab17876312165ea399eb280033adadbd1e11611d3694483a0ac135ac2f. Thiếu/sai model báo lỗi, không fallback. BASE_MODEL_DIR=models/tesseract_vi, check_base_model() giữ vie_best gốc để đối chứng/khởi tạo train; --vie-tessdata-dir chỉ thay bộ đọc dòng Việt khi yêu cầu rõ.
- OCR 23/12: giữ model/hash trên. Chỉ thử chuẩn hóa vùng nét cao 32 px cho dòng chữ hoa có điểm Tesseract <90; nhận dự đoán mới nếu chuỗi sau bỏ dấu giống nhau (giữ hoa/thường/số/dấu câu) và điểm tăng >=5; ghi recognition_preparation từng dòng. Không chọn PSM bằng confidence. Cùng sáu ảnh đầu vào cũ: 130 -> 129 lỗi ký tự, CER 1,2040% -> 1,1948%, chỉ sửa tiêu đề THỦ -> THỬ, không khẳng định giải quyết mọi dấu. Hai model thử cân bằng chữ hoa/mô phỏng ảnh chụp lần lượt 138/142 lỗi, không đưa vào mặc định. Bản thử sửa bộ tạo mẫu focus chưa commit đã hủy 26/12; trước khi train lại phải rà trường hợp chữ hoa. Mốc artifacts/ocr/vie_line_fix_20261223/final_model_comparison.json; 130 test đạt.
- OCR viền dòng 25/12: người dùng yêu cầu áp dụng cách đọc tốt hơn trên đề c787c0e3. prepare_line_border bỏ viền trắng nhân tạo 12 px chỉ khi trung vị gray cả trang và mép lõi dòng đều <180; còn lại giữ viền cũ. normalize_heading_crop nhận border=0/12 thực tế, không cắt vào chữ/reinject viền trắng trên nền tối. Model/hash/PSM/polygon/scanner không đổi, không chọn theo nhãn/confidence. Sáu scan hiện tại giữ nguyên mọi TXT, 115 lỗi ký tự/90 lỗi từ; đề mới bỏ chuỗi rác ở tên trường và (2 điểm), vẫn còn KHÔA/NỔI và lỗi cuối trang; CER đề 46,01%->14,50% theo bản chép nhìn ảnh do AI tạo chưa duyệt độc lập. Ngưỡng chọn/kiểm trên dev đã xem, không bảo đảm tổng quát. Pilot bỏ viền rộng (gap>32) 115->113 ký tự nhưng 90->104 từ, Trang1/5 tệ hơn nên loại. Mốc complete:true artifacts/ocr/line_border_gray_20261225/results.json; output pipeline mới data/processed/ocr_border_20261225/de_thi. Phải restart app/worker và OCR lại, lịch sử TXT cũ không tự đổi.
- Pilot dữ liệu công khai 23/12 theo yêu cầu người dùng: `ocr/finetune_public_vietnamese.py`, lượt `artifacts/ocr/vie_finetune/vie_public_pilot_20261223/`. Chọn 2.400 dòng scan + 600 chữ hoa từ shard train của ademax/ocr_scan_vi_01 và ocr_uppercase_vi; raw Parquet/revision/hash ở data/raw/ocr_vi_public. Nguồn thiếu page IDs, nên không tách crop cùng nguồn ra train/val: tất cả mẫu công khai chọn dùng train; sáu trang riêng của một tài liệu dự án làm development validation, không train. Test không tải/chấm. Nhãn nhà cung cấp chưa kiểm chứng toàn bộ. Train từ vie_best, LR .0001, mốc 200/400/3000, chọn giữa model đã xuất theo CER validation. Baseline 129 lỗi; các mốc 127/121/173. Mốc 400 CER 1,1207% nhưng lỗi dấu thanh 13->18, dấu nguyên âm 9->10: không đổi mặc định, không khẳng định sửa được dấu nhờ nguồn mới. `selection.json` tốt nhất về CER, `decision.json` ghi chưa deploy. Model 400 SHA-256 6831f849583c65345901f5b441c273ec018345b80fcde3633c2bd49d204df016. Giữ log/model/manifest/TXT cho người dùng đối chiếu; 132 test đạt. Chỉ giữ hồ sơ lịch sử; không hướng dẫn chạy file công cụ đã bỏ. Hai sửa mã/test bộ tạo mẫu đã khôi phục về bản Git, không ảnh hưởng model hoặc kết quả OCR hiện tại.
- Audit khung dòng 24/12: artifacts/ocr/line_crop_audit_20261224. Mở y 20% mọi dòng trên đầu vào cũ: 129->1288 lỗi; giới hạn theo trung điểm tâm hàng x-overlap: 134 lỗi, không áp dụng mặc định. Nhiều dấu vẫn hiện rõ, có nét dòng bên cạnh/bút gạch đè. Đặc biệt OCR input Trang5 cũ đã cắt qua dòng cuối từ bước scan; không thể cứu bằng mở ô dòng. Dùng scan hiện tại ở crop_guard_20261223/after_final/Trang5.png chạy pipeline input_type=scan với cùng model: đọc đúng “và khuyến mại hàng tháng”, Trang5 45->21 lỗi theo nhãn tạm; không phải cải thiện model. Đã chạy đủ sáu scan hiện tại, cùng model: lỗi ký tự từng trang 11/35/16/23/21/9, tổng 129->115 (CER 1,1948%->1,0651%), lỗi từ 89->90; Trang2 tăng 25->35. Chẩn đoán hoán đổi khung bằng ma trận: scan mới + khung cũ 18 lỗi, scan cũ + khung mới 34; chỉ ngoại tuyến, không triển khai/không cộng thành điểm tổng mới. Khung lệch 1–2 px và có nét dòng bên cạnh, chưa kết luận chỉ thiếu dấu. six_pages_results.json và trang2_factor_check.json complete:true. Kết quả mới data/processed/ocr_crop_audit_20261224/Trang1 đến Trang6; cùng sáu trang đã xem/nhãn tạm, không phải test độc lập, chưa kiểm lại UI. Có tám vị trí nghi nhãn lệch ảnh cần người duyệt độc lập; chưa sửa raw labels. Không dùng điểm benchmark/train trên input cũ để mô tả chất lượng toàn pipeline hiện tại.
- Fine-tune pilot: 288 train tổng hợp, 72 validation khác câu/font, normal:focus=5:1, LR=0.0001, max 200 vòng; checkpoint chọn theo lỗi train. Không train bằng sáu ảnh/TXT thật. Trên sáu trang cùng tài liệu/nhãn chưa kiểm chứng, CER/WER 1,50%/4,77% -> 1,24%/3,88%; còn THỦ/thứ và lỗi mới, không khẳng định dấu được giải quyết tổng quát. Manifest/log/summary/real TXT và 8 ví dụ giữ tại artifacts/ocr/vie_finetune/vie_focus_pilot_20261208. Dữ liệu trung gian đã compacted; muốn train/chấm lại phải tạo run-name mới, không ghi đè hoặc làm như dữ liệu đầy đủ vẫn còn.
- Giữ một ảnh scan.png màu để xem/OCR; chỉ thêm ocr_input.png nếu phóng/thêm viền. Đã bỏ hẳn tăng tương phản/làm trắng, scan_color.png mới, --no-enhance và config appearance. Giữ paper_mask/assess_document cho crop/chất lượng. Không suy ra tiết kiệm tốc độ từ kiểm tra pixel.
- Đã gỡ VietOCR/DBNet và runtime/model thử không được chọn. Giữ JSON đối chứng nhỏ; không khôi phục vào mặc định nếu chưa có phép đo mới. Bảng ký tự PP-OCR cục bộ thiếu dấu Việt; không tự chèn ký tự hoặc sửa chữ bằng ngữ cảnh.
- Bố cục 09/12: auto tìm khe cột cục bộ có tiêu đề bắc ngang; hiệu chỉnh y theo độ nghiêng polygon, không gom hai dòng chồng theo x. Đọc từng vùng rồi dùng cách ghép đoạn đã có. Không suy ra form từ dấu hai chấm. form/columns/plain để đối chiếu; giữ raw_text/ID dòng. Đây là hậu xử lý khung đã OCR, chưa chia vùng trước nhận dạng, chưa dò viền ô/truyện, bảng hoặc sửa ký tự. Cùng dự đoán Việt CER 4,31% → 1,20%, WER 6,95% → 3,84%; ba trang hai cột cũ CER 69,57/71,78/67,08% → 16,60/6,25/26,07%. Còn lỗi ảnh/chú thích, không phải test độc lập. Mốc artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209; không dùng kết quả lịch sử mô tả code hiện tại.
- Crop: đã bảo vệ tiêu đề/chân trang, ghép theo giấy liên thông, bảo vệ mọi hộp đáng tin trong refine_content_perspective, kiểm tra hộp vùng chính qua T_source_to_scan (không ép giữ giấy bên cạnh). Mốc artifacts/scanner_dev/crop_guard_20261208 giữ trước/sau: 1.288 -> 1.578/1.583 hộp từ trên 8 trang đã xem, còn 5; 10 ảnh chụp accepted/3 ROI âm rejected. Cache không đo latency, không phải test độc lập hay điểm OCR.
- Crop 23/12: năm hộp còn thiếu là mã số in dọc ở lề phải. `marginal_text_regions` gom thành phần nét dọc có kích thước giống ký tự, gần vùng chính và cùng giấy liên thông; không dùng nhãn để chọn khung. Bảo vệ vùng hình ảnh này khi kiểm tra khung và refine. Cùng 8 trang giữ 1.583/1.583 hộp; không đồng nghĩa OCR đọc được mã dọc. Mốc mới `artifacts/scanner_dev/crop_guard_20261223/after_final/`; chỉ kết luận lượt có `complete: true`. 125 kiểm thử tự động đạt sau sửa, gồm tách giấy qua khe tối và không coi đường kẻ liền là chữ.
- Chỉ giữ đủ hai mốc so sánh: bảy prediction baseline trong artifacts/ocr/day3_20261130/prediction_manifest.json và kết quả crop/fine-tune hiện tại. docs/README.md là mục lục. Dọn 08/12 xóa 2.713 file sinh ra (590,08 MiB), giữ raw/nhãn, model đang dùng, source/test, benchmark SmartDoc và ảnh liên kết từ hai báo cáo. Manifest xóa: artifacts/cleanup_20261208/two_weeks_cleanup_plan.json; file không còn không được hướng dẫn là mốc có thể chạy ngay.
- Người dùng tự viết báo cáo. Không tự chỉnh báo cáo tiến độ Markdown hoặc Word khi chưa được yêu cầu. 123 kiểm thử tự động đạt khi rà 14/12; không suy ra giao diện nhiều trang đã ổn định. Giải thích thuật toán, lý do, kết quả/giới hạn mỗi lần sửa; không hứa điểm số trước đo.

## Phân chia trách nhiệm mã nguồn

- UI/RAM 24/12: PageQueue giữ nguồn nén/thumbnail và preview PNG lossless của trang lạnh; chỉ trang đang mở giữ mảng pixel đầy đủ. Canvas key theo hash ảnh/revision, ảnh hiển thị cache nhỏ; không đổi pixel ảnh xác nhận/OCR. ZIP tạo khi bấm yêu cầu, vô hiệu khi nội dung đổi; lịch sử chỉ đọc khi mở. UI dùng RapidWorker (ocr/worker_pool.py), khóa tuần tự, context use_worker, một process/engine cache, tự đóng sau 300 giây rảnh; CLI vẫn one-shot, Tesseract vẫn khởi tạo từng dòng. Một ảnh đo eng one-shot 6,60s/cold 6,42s/warm 3,60s, JSON trùng; vie cùng chữ/polygon/hash. 1/5/10 trang giữ một nguồn decoded, mảng nguồn+preview 17,99MiB; không phải RSS/peak RAM. 137 kiểm thử đạt. Native browser kiểm thử bị chặn ở hộp file; chưa khẳng định 5–10 trang đã ổn định. Evidence artifacts/review_ui_20261224/runtime_results.json. Thuật toán/công thức/phân tích nguồn lỗi và UI ở docs/ghi_chu_cai_tien.md mục 8–9; báo cáo chính chưa sửa.

- Giao diện local: `python -m streamlit run app.py` tại http://127.0.0.1:8501. `ui/workspace.py` giữ ảnh RAM, EXIF/alpha trắng, xác nhận góc/rotation, lưu một thư mục `data/processed/app/<id>` và gọi pipeline với `input_type=scan`. `ui/corner_editor.py/.js` là component v2 kéo góc; không có CDN/npm. Không lưu bản cuối trước xác nhận; sửa khung làm mất hiệu lực xác nhận/OCR cũ, đổi ngôn ngữ chỉ làm mất hiệu lực OCR. Không xóa ghi chú riêng; chỉ cập nhật các file đầu ra do app quản lý. Không đổi model/Otsu mặc định hoặc khôi phục thử nghiệm ký tự/dấu đầu dòng khi làm UI.
- `pipeline.process_image` có `output_folder` và `return_details` tùy chọn cho app; lời gọi/CLI cũ vẫn trả chuỗi và tạo run mới như trước. Ảnh tải xuống phải cùng ảnh đã xác nhận dùng làm đầu vào OCR (chỉ cho phép resize/viền trong chuẩn bị OCR).

- Ghép đoạn 09/12: dòng tiếp viết thường/ngoặc cùng vùng không bị tách chỉ vì đổi lề hoặc dòng trước ngắn; giữ đầu mục và khoảng cách lớn. Không thay thứ tự/ký tự. Bằng chứng chín dự đoán: artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/paragraph_join_check.json; CER/WER chuẩn hóa không đổi. PNG tự xuống dòng theo bề rộng hiển thị, không đồng nghĩa ngắt đoạn trong TXT.

| File | Vai trò |
| --- | --- |
| `src/document_scanner/pipeline.py` | Luồng một ảnh từ scanner đến OCR |
| `scanner/detect.py` | Chọn phương pháp và giao diện gọi chung |
| `scanner/orientation.py` | Chọn hướng đọc trước detect/crop; lưu ma trận xoay và cảnh báo khi thiếu bằng chứng |
| `scanner/docaligner.py` | Suy luận heatmap và giải mã bốn góc |
| `scanner/classic.py` | Canny/Otsu, nhánh cạnh xám/Lab, ứng viên và chấm điểm |
| `scanner/geometry.py` | Kiểm tra góc, nắn phối cảnh, ma trận H/T |
| `scanner/content_scan.py` | Tìm/cắt vùng chữ dự phòng bằng Tesseract |
| `scanner/scan_image.py` | Scan một ảnh: detect → nắn hoặc chọn vùng chữ chính; dùng chung với pipeline OCR |
| `scanner/appearance.py`, `configs/scan.json` | Chỉ kiểm tra chất lượng ảnh màu và mặt nạ giấy phục vụ crop; không tăng cường ảnh |
| `tools/evaluation/benchmark_detection.py` | Detect toàn SmartDoc, không tạo ảnh hoặc OCR |
| `tools/evaluation/benchmark.py` | Kiểm chứng tập phát triển cố định hoặc validation còn lại |
| `tools/scanning/scan.py`, `tools/evaluation/evaluate.py` | Tạo ảnh scan theo lô và chấm train/validation |
| `ocr/`, `data/` | OCR và chuẩn bị dữ liệu |
| `ocr/rapid_reader.py` | Worker RapidOCR thử riêng; mô hình đóng gói PP-OCRv6, khung dòng và hash trọng số |

Các đường dẫn tools/ tính từ gốc dự án. Các đường dẫn `scanner/` trong bảng tính từ `src/document_scanner/`.

## Quy tắc thực nghiệm

- Nhãn chỉ dùng đánh giá ngoại tuyến, không truyền vào detector để chọn khung.
- Giữ chia tập theo tài liệu gốc. Không trộn các frame cùng tài liệu vào nhiều tập để làm đẹp điểm.
- Test chỉ lưu dự đoán; không chấm hoặc dùng kết quả test để chọn ngưỡng khi chưa có yêu cầu rõ ràng cho giai đoạn đánh giá cuối.
- Ngày 19/11/2026 người dùng đã chốt DocAligner và yêu cầu chấm test cuối. Lượt `artifacts/scanner_dev/docaligner_final_20261119/` chấm góc đã lưu, test đạt 4.201/4.202 (99,98%), mean IoU 0,988917. Không dùng điểm test này để chỉnh ngưỡng hoặc coi test vẫn chưa được xem. Classic test chưa chấm; fallback/làm rõ ảnh chưa được đánh giá toàn tập.
- So sánh trên cùng danh sách ảnh. Lưu tên phương pháp, cấu hình, hash mô hình/nguồn và trạng thái hoàn thành.
- Không bỏ ảnh thất bại khỏi mẫu số. IoU của ảnh không có khung tính 0 trong đánh giá train/val.
- Phân biệt tỷ lệ trả khung, tỷ lệ IoU ≥ 0,9, nắn thành công và chất lượng OCR. Không gọi detect 100% là chính xác 100%.
- Khi báo cáo DocAligner, luôn ghi là mô hình đã huấn luyện sẵn và nêu giới hạn trùng dữ liệu huấn luyện chưa xác minh.
- Mỗi worker OpenCV DNN dùng mạng riêng; không gọi đồng thời một đối tượng mạng từ nhiều luồng.

## Chạy và kiểm tra

Dùng `python`, không dùng `python3`. Chạy từ gốc dự án với venv đã kích hoạt; nếu cần dùng trực tiếp `.\venv\Scripts\python.exe`.

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg"
python -X utf8 src/document_scanner/scanner/scan_image.py --image "data/raw/thu_detect/anh_2.jpg"
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg" --scanner-method classic
python -X utf8 -m unittest discover -s tests
```

- Sau thay đổi detector/pipeline, chạy kiểm thử liên quan và một số ca khó phù hợp với thay đổi. Không thêm kiểm thử chỉ lặp lại cách triển khai.
- Chỉ chạy toàn bộ 24.889 ảnh khi được yêu cầu hoặc cần thiết cho một phép kiểm chứng đã thống nhất. Người dùng ưu tiên nhận lệnh để tự chạy các lượt dài.
- Mỗi lượt benchmark dùng `--run-name` mới; không ghi đè mốc cũ. Chỉ kết luận từ lượt có `complete: true`.
- Riêng CLI `scanner/scan_image.py` mặc định cập nhật một thư mục kết quả cho mỗi đường dẫn ảnh theo yêu cầu người dùng, tránh bản lặp. Chỉ dùng `--new-run` khi cần lưu mốc riêng. Không áp dụng ghi đè này cho benchmark; không xóa file ghi chú riêng trong thư mục kết quả.
- Không cần chạy lại toàn bộ dữ liệu khi chỉ sửa tài liệu hoặc sắp xếp file.

## Giữ cấu trúc và dọn file

- Báo cáo chính: `docs/bao_cao_tien_do_scanner.md` và `.docx`. Kế hoạch chỉ giữ lịch công việc, không sao chép toàn bộ báo cáo vào nhiều file.
- `docs/results/` giữ hai bảng chính: `scanner_comparison.csv` và `scanner_dev_manifest.csv`. Chỉ thêm bảng mới khi thực sự cần và giải thích vai trò.
- `docs/history/` là hồ sơ lịch sử, không phải kết quả hiện hành.
- `artifacts/scanner_dev/full_detection_v1/` và `docaligner_t8_full/` giữ hai lượt detect toàn bộ. `comparison/` giữ ảnh so sánh cần báo cáo.
- Ảnh cuối ở `data/processed/`; không chép ảnh gốc hoặc mô hình vào nhiều thư mục thử.
- Trước khi xóa hoặc chuyển thư mục, xác minh đường dẫn tuyệt đối nằm trong dự án và giữ số liệu/ảnh minh họa cần dùng. Với yêu cầu dọn file, chỉ xóa phạm vi đã được cho phép; hỏi rõ nếu phạm vi dữ liệu gốc, nhãn, trọng số hoặc kết quả duy nhất còn mơ hồ.
- Không xóa dữ liệu gốc/nhãn hoặc kết quả duy nhất cần tái hiện báo cáo chỉ để giảm số lượng file.
- Không thêm hàng loạt bản `final`, `final_v2`, `new`, `test` vào docs. Cập nhật bản chính; chỉ lưu lịch sử khi có lý do.

- Minh họa kết quả: người dùng yêu cầu chỉ xuất ảnh PNG/JPG, không tạo HTML. Mốc ảnh gốc/TXT: artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/images/.

## Git và giao tiếp

- Ảnh, dữ liệu gốc, trọng số, venv và artifacts không push lên GitHub. Kiểm tra `.gitignore` và danh sách staged trước khi push.
- Chỉ commit/push khi người dùng yêu cầu. Không force-push hoặc sửa lịch sử từ xa nếu chưa được phép.
- Cập nhật README, báo cáo và lệnh khi thay phương pháp hoặc đường dẫn. Tài liệu lịch sử ghi rõ là lịch sử.
- Giải thích bằng tiếng Việt dễ hiểu, code Python đơn giản, comment ngắn ở bước quan trọng; tránh thêm type hint không cần thiết.
- Khi người dùng yêu cầu chỉ gợi ý hoặc chỉ cho lệnh, không tự sửa code hay khởi chạy lượt dài.
- Không hứa điểm số trước khi đo; ghi rõ điều đã làm, bằng chứng và phần chưa kiểm chứng.
