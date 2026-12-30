# Project 1 — Document Scanner

**Nguyễn Đức Nguyên · MSSV 202416305 · Đại học Bách khoa Hà Nội**

Ảnh chụp → DocAligner → nắn bốn góc nếu có; nếu thiếu góc thì chọn vùng chữ chính để cắt dự phòng. Có thể chạy scanner riêng hoặc nối tiếp OCR tiếng Anh bằng RapidOCR; giữ Tesseract/FUNSD để đối chứng. **Canny/Otsu được giữ để đối chứng.** Pipeline có OCR còn kiểm tra dấu hiệu mất chữ sau nắn.

**Bắt đầu từ [mục lục dự án](docs/README.md)** để mở báo cáo, ảnh đối chiếu, kết quả OCR và hướng dẫn chuyển máy. Chạy giao diện từ gốc dự án bằng `python -m streamlit run app.py`.

## Giao diện Streamlit local

### Nhận dạng tiếng Việt tự động

Trong Streamlit, bấm **Nhận dạng văn bản**. Tesseract đọc từng dòng và kiểm tra chữ hoa nếu có trọng số bổ sung. Sau khi ghép bố cục, ứng dụng tự sửa dấu bằng N-gram nếu có bảng đếm. Nếu thiếu bảng, ứng dụng giữ nguyên văn bản OCR. Trong `ocr.json`, trường `ngram.applied` cho biết có áp dụng bước này hay không và `text_before_ngram` lưu bản trước khi sửa nếu đã áp dụng. Có thể chỉnh văn bản trước khi tải TXT. Lịch sử cũ giữ nguyên.

**Adaptive OCR mặc định cho tiếng Việt** dùng chung trên Streamlit và CLI. Khởi động lại Streamlit rồi bấm **Nhận dạng lại**. CLI và giao diện cùng tự soát dấu khi có bảng đếm. Dùng `--no-apply-ngram` để bỏ qua hoặc `--apply-ngram` để yêu cầu có bảng đếm. Khi chỉ định mô hình đối chứng, mặc định tắt sửa dấu.

1. RapidOCR tìm khung dòng. Giữa hai dòng dài cùng lề, hệ thống đếm điểm mực theo từng hàng sau khi khử nghiêng. Nếu có ba dải mực cách nhau bởi hai khe rõ, hệ thống thử đọc dải giữa chưa có khung. Chỉ giữ dòng mới có ít nhất ba từ và điểm trung bình từ 55/100. Nếu cả hai phía của một dòng có khe vừa phát hiện, dùng các khe để hạn chế lấy lẫn nét chữ.
2. Chia dòng thành bốn phần, đo mức sáng nền P80. Nếu chênh lệch từ 50/255 hoặc cả dòng tối trên trang sáng, dùng phép đóng hình thái học để ước lượng nền rồi chia ảnh xám cho nền và nhân 255. Nếu P90 − P5 dưới 125, kéo giãn tương phản dòng. Ảnh PNG đã xác nhận giữ nguyên.
3. Giữ kết quả khi điểm trung bình đạt 93 và mọi từ đạt 80, hoặc dòng đã kéo giãn được đọc thành chữ hoa. Với dòng còn lại, dùng Otsu để đo chiều cao thân chữ và thử tối đa hai biến thể ở 24 px rồi 20 hoặc 32 px. Dừng nếu lần hai trùng chữ và đạt 90.
4. Chọn dòng có điểm cao nhất. Với từ dưới 90, so sánh các vị trí khớp nhau, cộng 5 điểm mỗi lần lặp. Chỉ thay từ toàn chữ cái khi hơn 5 điểm và cách tối đa hai phép sửa. Sau đó ghép bố cục và xử lý N-gram.

Trong `ocr.json`, `adaptive_ocr.illumination_lines` đếm dòng được bù sáng, `recovered_lines` đếm dòng bổ sung. Kiểm tra các dòng có `detection = horizontal_projection` để phát hiện nhận nhầm. Cách này chỉ tìm một dòng nằm giữa hai khung phù hợp, chưa xử lý dòng mất ở đầu hay cuối trang.

Trong `ocr.json`, xem `adaptive_ocr` và `lines[].recognition_preparation`. Với `libtesseract-5.dll` tương thích cạnh `tesseract.exe`, tối đa bốn luồng đọc trực tiếp trong RAM, mỗi luồng tái sử dụng mô hình và giải phóng khi xong trang. Nếu thiếu DLL, chương trình dùng cùng mô hình qua exe, chậm hơn.

Trên 6 trang báo cáo, 1 đề thi và 600 dòng công khai, [bản thử Adaptive](artifacts/ocr/adaptive_lines_20261227/fast.json) giảm từ 835 xuống 670 lỗi ký tự và từ 658 xuống 536 lỗi từ so với bản chỉ có chữ hoa và N-gram. Bộ này đã dùng phát triển, nhãn đề thi chưa được duyệt độc lập. Thời gian đo trên khung dòng có sẵn không bao gồm scanner và tìm dòng.

### Đọc lại dòng chữ hoa tiếng Việt

Streamlit và CLI tự dùng `models/tesseract_vi_uppercase/vie.traineddata` khi có tệp. Biến `OCR_VIE_UPPERCASE_DIR` có thể chỉ định vị trí khác của cùng trọng số. Khi chỉ định `--vie-tessdata-dir`, dùng bộ đọc đối chứng với mô hình chỉ định và tắt Adaptive OCR. Trọng số được kiểm tra SHA-256 trước khi dùng.

Sau lần đọc chính, dòng có ít nhất 16 chữ cái và từ 95% chữ hoa được đọc lại bằng Tesseract đã học thêm. Chỉ nhận thay đổi dấu nếu chữ cơ sở, số và dấu câu giữ nguyên sau chuẩn hóa khoảng trắng. Xem `recognition_preparation.uppercase_review` của từng dòng trong `ocr.json`. Tính năng này chạy trước ghép bố cục và gợi ý N-gram.

Đã so 48 cấu hình trên 400 dòng phát triển và rà lại tiêu đề. Trên 200 dòng khác từ hai nguồn train, loại trùng văn bản với mẫu phát triển và kho huấn luyện thử, lỗi ký tự ở 100 dòng thường giữ mức 65, ở 100 dòng chữ hoa giảm từ 170 xuống 132. Trong nhóm chữ hoa có 35 dòng tốt hơn và 5 dòng kém hơn. Quy tắc cũ 20 chữ không kiểm tra chữ cơ sở đạt 127 lỗi, nhưng có thể đổi cả chữ và dấu câu. Chưa tách được theo tài liệu gốc. [Kết quả trên máy](artifacts/ocr/vie_finetune/targeted_20261227/fresh_scores.json).

### Gợi ý dấu tiếng Việt bằng N-gram · 27/12/2026

Khi bật soát ngữ cảnh tiếng Việt, một quy tắc riêng kiểm tra số lượng sau từ “mua”. Chỉ đổi dấu ] trong “mua 5+]” thành 1 nếu cùng trang có ít nhất hai lỗi dạng này và ba mẫu số hợp lệ, trong đó có mẫu kết thúc bằng +1. Bỏ qua nội dung trong ngoặc vuông. Quy tắc suy đoán theo mẫu nên cần kiểm tra lại số lượng trên ảnh. Xem các thay đổi có tên `quantity_pattern` trong `ocr.json`.

Ứng dụng ưu tiên `models/vie_ngram_jobs.json` với ngưỡng liên kết 0,12. Khi chỉ có `models/vie_ngram.json`, dùng ngưỡng 0,18. Kết quả lưu tên bảng đếm, hash và ngưỡng trong `ocr.json`. Khởi động lại ứng dụng rồi nhận dạng lại ảnh để cập nhật kết quả đã lưu.

Để tạo bảng mở rộng, đặt mẫu 12 MiB đầu của [VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs/tree/ea140511b77935704e93d21c2973b72f46d48902) vào `data/raw/ocr_vi_public/VietJobs_sample.csv`. Dùng 3.000 tin đầu, lấy mô tả, yêu cầu và phúc lợi. Đối chứng hội thoại dùng cột tiếng Việt trong phần train [IWSLT 2015](https://huggingface.co/datasets/IWSLT/mt_eng_vietnamese) tại `data/raw/ocr_vi_public/iwslt15_train.parquet`. Hai nguồn bổ sung chỉ dùng cho thống kê ngữ cảnh.

```powershell
python -X utf8 tools/training/finetune_vietnamese.py --stage ngram --extra-corpus jobs
python -X utf8 tools/training/finetune_vietnamese.py --stage ngram-score --extra-corpus jobs --run-name doi_chieu_jobs
```

| Kho nhãn và nguồn bổ sung | Dòng riêng biệt | Ngưỡng | Lỗi ký tự 6 trang | Lỗi ký tự đề thi |
|---|---:|---:|---:|---:|
| Nhãn OCR | 21.356 | 0,18 | 112 | 171 |
| Thêm IWSLT | 153.214 | 0,18 | 113 | 173 |
| Thêm VietJobs | 38.404 | 0,18 | 110 | 172 |
| Thêm cả hai | 170.262 | 0,18 | 111 | 173 |
| Thêm VietJobs và chỉnh ngưỡng | 38.404 | 0,12 | 109 | 170 |

Giữ nguyên đầu ra OCR và bố cục, giả định duyệt hết gợi ý. “thử việc” xuất hiện trong 248 dòng khi thêm VietJobs. Hệ số 0,129 vượt ngưỡng 0,12. Ngưỡng chọn trên chính các trang phát triển có nhãn tạm. Trên 1.658 dòng khác từ 300 tin kế tiếp đã loại trùng, số gợi ý giảm từ 69 xuống 14, vẫn gặp gợi ý sai ở câu tiếng Anh. Các dòng này chưa có nhãn sửa lỗi độc lập. [Đối chiếu các ngưỡng trên máy](artifacts/ocr/ngram_jobs_thresholds_20261227.json).


#### Mốc đối chứng ban đầu với hai kho nhãn OCR

Cả hai phiên bản cần PyArrow và hai tệp `data/raw/ocr_vi_public/{ocr_scan_vi_01,ocr_uppercase_vi}/train.parquet` để tạo bảng đếm. Lệnh đầu cập nhật `models/vie_ngram.json`. Lệnh thứ hai tự áp dụng các gợi ý cho một ảnh, vẫn ưu tiên bảng VietJobs nếu có. Dùng `--no-apply-ngram` để giữ TXT sau bố cục và xem đề xuất trong `ocr.json → ngram`.

```powershell
python -X utf8 tools/training/finetune_vietnamese.py --stage ngram
python -X utf8 src/document_scanner/pipeline.py --lang vie --image data/raw/thu_ocr/Trang4.jpg --apply-ngram
```

Hai nguồn có 23.326 dòng nhãn, còn 21.356 dòng riêng biệt sau chuẩn hóa. Đếm mỗi cụm tối đa một lần mỗi dòng và giữ cụm xuất hiện ở ít nhất hai dòng. Mỗi ứng viên chỉ đổi dấu tại một ký tự trong từ viết thường. Điểm bằng tổng số lần xuất hiện của các cụm chứa từ, giới hạn 50 mỗi cụm và nhân 3 cho cụm ba từ. Chỉ gợi ý khi điểm ≥ 5 × (điểm nhì + 1) và có cặp từ xuất hiện ở ít nhất 3 dòng với hệ số gắn kết ≥ 0,18. Hệ số bằng số đếm cặp chia căn bậc hai của tích tổng số đếm theo từ bên trái và từ bên phải. Đây là quy tắc xếp hạng, có thể nhầm tên riêng hoặc thuật ngữ.

Trên sáu trang đã xem, lỗi ký tự ở ngưỡng 0 / 0,10 / 0,18 / 0,25 / 0,35 lần lượt là 119 / 114 / 112 / 113 / 113 so với mốc 115. Đề thi lần lượt 168 / 171 / 171 / 171 / 174 so với 175. Chọn 0,18 theo sáu trang. Kết quả giả định áp dụng mọi gợi ý, dùng nhãn tạm trên tập phát triển. Chạy lại trên TXT đã lưu trong `artifacts/ocr/vie_review_20261226` với tên mới bằng `python -X utf8 tools/training/finetune_vietnamese.py --stage ngram-score --run-name doi_chieu_ngram`. [Kết quả chi tiết trên máy](artifacts/ocr/ngram_20261227.json).

### Khởi động ứng dụng

**Tuần 16.** Xem [báo cáo tiến độ](docs/bao_cao_tien_do_scanner.md), [báo cáo cuối kỳ](docs/bao_cao_cuoi_ky/Bao_cao_Project_1.pdf) và [slide PowerPoint](docs/bao_cao_cuoi_ky/Project1_Slides.pptx). Sơ đồ tổng quan ở mục 2.3 và slide 4.

Từ thư mục gốc, kích hoạt venv rồi chạy:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Mở **http://127.0.0.1:8501**. Cần các model và Tesseract đã cài theo phần OCR bên dưới; giao diện dùng lại đúng scanner/OCR đang chốt, không tải ảnh lên dịch vụ bên ngoài.

1. Chọn tiếng Việt/Anh rồi tải một hoặc nhiều JPG, PNG hoặc WebP (tối đa 25 MB, 40 megapixel mỗi ảnh; 20 ảnh, tổng 100 MB và 80 megapixel mỗi lượt). Mỗi trang tự cắt khi mở lần đầu; nếu muốn giữ toàn ảnh, bấm **Lấy cả ảnh** riêng cho trang đó.
2. Ảnh chụp được tự tìm khung. Kéo bốn điểm theo mép tài liệu, dùng phím mũi tên để chỉnh nhỏ; có thể lấy cả ảnh hoặc xoay trái/phải. Nếu tự cắt thất bại, vẫn chỉnh khung thủ công được.
3. Ảnh thu nhỏ xếp cạnh nhau để chọn trang. Với nhiều ảnh, bấm **Xác nhận & Trang tiếp**; trang cuối bấm **Hoàn tất chỉnh ảnh**. Có thể quay lại chỉnh từng trang. Với một ảnh, bấm **Xác nhận ảnh cắt**, sau đó **Nhận dạng văn bản**. OCR đọc ảnh đã xác nhận, không chạy scanner lần nữa.
4. Tải PNG/TXT từng trang. Với nhiều trang, bấm **OCR các trang đã xác nhận**, sau đó **Chuẩn bị ZIP để tải** để tạo ZIP gồm ảnh, TXT từng trang và `text_all.txt` theo thứ tự hiển thị. ZIP cần tạo lại khi ảnh/nội dung/ngôn ngữ thay đổi. Trang lỗi có thể thử lại; trang đã OCR xong được giữ nguyên. Có thể sửa nội dung và bấm **Lưu nội dung đã chỉnh** trước khi tải TXT. **Kết quả đã lưu** cho phép xem lại các lượt gần đây. Mỗi trang giữ thư mục kết quả riêng.

Trong khi chỉnh, ảnh ở RAM. Sau xác nhận, mỗi lượt có một thư mục `data/processed/app/<mã_lượt>/`: `scan.png`, `metadata.json`, sau OCR có thêm `text.txt`, `text_raw.txt`, `ocr.json` và `ocr_input.png` chỉ khi cần phóng ảnh hoặc thêm viền. Sửa góc/xoay ảnh yêu cầu xác nhận lại; vẫn dùng thư mục của lượt đó, không tạo bản lặp cho mỗi thao tác. Tải lại trình duyệt sẽ mất ảnh nguồn đang chỉnh trong RAM; kết quả đã lưu vẫn xem/tải được, muốn cắt lại cần tải ảnh gốc lên lại. Không dùng cơ sở dữ liệu và không push các kết quả này lên GitHub.

Mã giao diện ở `app.py` và `src/document_scanner/ui/`. Canvas kéo góc dùng component Streamlit v2, không cần Node/npm hoặc CDN. Phần này chỉ thêm giao diện, cơ chế xác nhận và vị trí lưu; không đổi model hay thuật toán OCR.

Cập nhật 24/12: chỉ trang đang xem giữ mảng ảnh đầy đủ; trang khác giữ nguồn và preview PNG nén cùng thumbnail. Khi mở lại, giải mã preview nguyên pixel, không chạy lại scanner. Canvas có khóa theo ảnh/phiên chỉnh; cache ảnh hiển thị nhỏ, không đổi ảnh PNG dùng OCR/tải xuống. Upload chỉ hash/đồng bộ khi danh sách file thay đổi; lịch sử chỉ đọc khi mở. ZIP chỉ tạo khi yêu cầu, bỏ bản chuẩn bị cũ khi kết quả thay đổi. UI dùng một worker RapidOCR có khóa tuần tự, tự đóng sau 5 phút không dùng; CLI giữ chế độ worker riêng. Metadata app lưu thời gian giải mã/thumbnail, scan và OCR. Không gọi chung một mạng OpenCV từ nhiều luồng.

Đã đạt 137 kiểm thử; phép thử trên một ảnh giữ nguyên chữ/khung OCR, RapidOCR Anh cold 6,42 s → warm 3,60 s. Với 10 trang mẫu, chỉ một nguồn/preview giữ dạng pixel (17,99 MiB); đây là `nbytes` mảng, **không phải tổng RSS hoặc peak RAM**. Chưa kiểm thử đầy đủ tải/chỉnh/OCR 5–10 trang trên trình duyệt thật: công cụ UI bị chặn thao tác hộp chọn file. Không coi các phép kiểm tra này là bằng chứng giao diện hết mọi lỗi. Lịch sử dùng lại PNG/TXT đã lưu, không tự OCR lại. Chi tiết thuật toán và phân tích lỗi ở [ghi chú cải tiến](docs/ghi_chu_cai_tien.md).

Ảnh minh họa và kết quả chạy trong `artifacts/` chỉ có trên máy; bản Word báo cáo có nhúng hình để xem độc lập. Không đưa dữ liệu gốc hoặc trọng số lên GitHub.

## 1. Kết quả và báo cáo cần mở

**Crop cập nhật 23/12/2026:** bổ sung giữ cụm nét chữ dọc sát lề trên cùng giấy, bảo vệ cả khi kiểm tra/nắn khung. Trên cùng 8 trang FUNSD đã xem, giữ hộp tăng từ 1.578/1.583 lên **1.583/1.583**; năm hộp bổ sung đều là mã số in dọc ở lề phải. Đây là độ phủ hộp sau cắt, không phải độ chính xác OCR hoặc test độc lập. Xem [giải thích phương pháp và ảnh trước/sau](docs/ghi_chu_cai_tien.md).

**OCR Việt 23/12/2026:** giữ trọng số cũ; chỉ thử chuẩn hóa nét cao 32 px cho dòng chữ hoa có điểm Tesseract <90, nhận kết quả khi chuỗi bỏ dấu giữ nguyên và điểm tăng ít nhất 5. Cùng sáu trang cũ: 130 → 129 lỗi ký tự (CER 1,2040% → 1,1948%), sửa được tiêu đề THỦ → THỬ; mức cải thiện nhỏ, vẫn còn lỗi dấu. Hai bản fine-tune thử mới kém hơn nên không dùng. Chi tiết và ảnh thật trong [ghi chú cải tiến](docs/ghi_chu_cai_tien.md).

**OCR Việt 25/12/2026:** sửa viền ảnh dòng theo nền. Chỉ bỏ viền trắng nhân tạo 12 px khi cả trung vị mức xám trang và mép dòng đều <180/255; ảnh màu, pixel lõi, polygon, PSM và model giữ nguyên. Chuẩn hóa heading dùng đúng số pixel viền thực tế. Sáu scan hiện tại giữ nguyên TXT (115 lỗi ký tự/90 lỗi từ theo nhãn tạm). Ảnh đề thi nền tối giảm chuỗi rác, đọc được tên trường và `(2 điểm)` tốt hơn nhưng vẫn sai chữ/dấu; CER đề thi 46,01% → 14,50% theo bản chép từ ảnh do AI tạo, chưa được duyệt độc lập. Đây là ngưỡng hình học/ảnh được kiểm tra trên bộ phát triển đã xem, không phải bảo đảm tổng quát. Kết quả mới: `data/processed/ocr_border_20261225/de_thi/`; xem mục 11 của [ghi chú cải tiến](docs/ghi_chu_cai_tien.md). Khởi động lại Streamlit sau cập nhật để worker dùng code mới, rồi bấm **Nhận dạng lại**; lịch sử TXT cũ không tự được chạy lại.

Ghép đoạn: trong cùng vùng, dòng tiếp bắt đầu bằng chữ thường/ngoặc không bị tách chỉ vì đổi lề hoặc dòng trước ngắn. Giữ đầu mục mới và khoảng cách lớn; không suy đoán/sửa từ. TXT nối dòng trong đoạn bằng dấu cách; ảnh PNG vẫn tự xuống dòng theo bề rộng hiển thị. CER/WER chuẩn hóa giữ nguyên vì không đổi chữ hoặc thứ tự.

**Đọc theo vùng (09/12):** `--ocr-layout auto` tìm khe cột cục bộ dù có tiêu đề bắc ngang; đọc hết vùng trước khi sang vùng kế bên. Hiệu chỉnh thứ tự theo độ nghiêng polygon, chỉ ghép mảnh cùng hàng không chồng theo x. Giữ bộ đọc và cách ghép đoạn đã có. Đây là hậu xử lý khung OCR, chưa dò viền ô/truyện hoặc hiểu bảng. `text_raw.txt` giữ bản thô; `ocr.json → layout.blocks` lưu vùng và ID dòng. Xem `artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/images/Trang1.png`; phép chấm mới ở `reading_order_fix_20261209/error_audit.json` trong cùng thư mục. Cùng dự đoán đã lưu: sáu trang Việt CER 4,31% → 1,20%; ba trang hai cột 69,57/71,78/67,08% → 16,60/6,25/26,07%. Còn lỗi quanh ảnh/chú thích; chưa chạy lại toàn pipeline, không phải test độc lập.

- Báo cáo hiện tại: [bản Word có ảnh minh họa](docs/bao_cao_tien_do_tuan_16.docx) · [bản Markdown](docs/bao_cao_tien_do_scanner.md).
- **Sau dọn 08/12: mở [mục lục đối chiếu hai mốc](docs/README.md)** để xem đúng ảnh/TXT trước và sau. Đã xóa 2.713 file sinh ra (590,08 MiB); giữ dữ liệu gốc/nhãn/model đang dùng và ảnh báo cáo. Lượt train cũ đã rút gọn, chỉ còn ví dụ và bằng chứng; muốn tái tạo cần run-name mới.
- Việc cần hoàn thiện tuần cuối: xem mục 7 trong [báo cáo hiện tại](docs/bao_cao_tien_do_scanner.md).
- [Quy tắc làm việc dành cho AI trong dự án](AGENTS.md).
- [Bảng so sánh hai phương pháp trên toàn SmartDoc](docs/results/scanner_comparison.csv).
- Ảnh so sánh 6 ca khó: `artifacts/scanner_dev/comparison/all_corners.jpg` và `all_scans.jpg`. Trái: Canny/Otsu cải tiến; phải: DocAligner. Xanh lá: nhãn; đỏ: dự đoán.
- Ảnh scan minh họa: `data/processed/scan_examples/`; tra ảnh gốc trong `index.csv`.

| Phương pháp | Train đạt IoU ≥ 0,9 | Validation đạt IoU ≥ 0,9 | Test đạt IoU ≥ 0,9 |
| --- | ---: | ---: | ---: |
| Classic — Canny/Otsu cải tiến | 13.366/17.495 (76,40%) | 2.424/3.192 (75,94%) | Chưa chấm |
| DocAligner FastViT-T8 đã huấn luyện sẵn | **17.493/17.495 (99,99%)** | **3.192/3.192 (100%)** | **4.201/4.202 (99,98%)** |

Cả hai đã chạy detect đủ **24.889 ảnh**. Đã chốt DocAligner và chấm test cuối ngày 19/11/2026 từ dự đoán đã lưu; IoU trung bình test 0,9889. Classic test chưa chấm. Đây là detector thuần, không đánh giá toàn bộ cắt dự phòng/làm rõ ảnh/OCR. Chưa xác minh dữ liệu huấn luyện sẵn có trùng SmartDoc; các số trên không phải bằng chứng tổng quát hóa độc lập. Chưa đánh giá đầy đủ ảnh không có giấy hoặc tiếng Việt.

### Đánh giá cuối detector đã chốt

Kết quả: `artifacts/scanner_dev/docaligner_final_20261119/`, gồm dự đoán đã chấm, bảng tổng hợp và nguồn/cấu hình đóng băng. Lượt detect gốc giữ nguyên. Không điều chỉnh cấu hình theo điểm test; DocAligner là mô hình có sẵn, không huấn luyện trên tập train của dự án.

Chỉ khi cần tái hiện phép đánh giá cuối đã được cho phép, dùng tên lượt mới:

```powershell
python -X utf8 tools/evaluation/final_evaluation.py --run-name docaligner_final_recheck --final-test-evaluation
```

Lệnh chấm góc đã lưu, xác minh hash manifest/trọng số, chia tập theo tài liệu, tính cả ảnh thất bại trong mẫu số; không chạy lại mạng và không ghi đè benchmark cũ. Tập test đã được mở cho đánh giá cuối này, không còn là tập chưa xem cho các cải tiến sau.

**Kiểm tra lại 08/12:** code thực tế thiếu một phần logic ghép vùng đã kiểm thử trước đây (4 kiểm thử thất bại). Đã khôi phục phần đó, bảo vệ chữ sát mép khi nắn và kiểm tra các hộp chữ vùng chính qua ma trận crop của DocAligner. Cùng 8 trang phát triển: giữ đủ 1.288/1.583 trước sửa → **1.578/1.583 (99,68%)** sau sửa, còn 5 hộp thiếu; 97 kiểm thử đạt. Đây là chỉ số giữ nội dung, không phải OCR/test độc lập. Xem `artifacts/scanner_dev/crop_guard_20261208/review_spatial.html`; kế hoạch hiện tại ở đầu file kế hoạch. Người dùng tự viết báo cáo; bản báo cáo trong docs chưa được tự cập nhật theo lượt này.

`scanner/content_scan.py` đã giữ tiêu đề/cụm nhỏ để ghép vào vùng chính, hỗ trợ cột gần và giữ trọn hộp OCR. Vẫn kiểm tra nền nối sáng để hạn chế lấy giấy bên cạnh; đây là quy tắc hình học, chưa bảo đảm nhận đúng trang trong mọi cảnh.

Trên cùng 8 trang FUNSD phát triển, mốc cũ giữ đủ hộp từ tăng **957/1583 (60.45%) → 1434/1583 (90.59%)**. Đây không phải điểm OCR hoặc test độc lập; xem mốc crop mới hơn ở trên. Bằng chứng lịch sử: `artifacts/scanner_dev/content_day1_20261130/comparison.json`. Việc tiếp theo và lỗi còn lại ở mục 7 của [báo cáo hiện tại](docs/bao_cao_tien_do_scanner.md).

Thử lại bằng `python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/Trang1.jpg" --lang vie`. Lượt kiểm tra mới đã lưu ở `data\processed\pipeline\20261208_200043_354570/`; tiêu đề còn trong ảnh nhưng OCR vẫn có thể nhầm dấu. `scan.png` để xem, OCR tiếp tục đọc bản màu. Điểm detector SmartDoc đã chốt không thay đổi.

**Ngày 2:** fallback nối khối/chân trang xa khi có vùng giấy sáng liên thông, thêm cảnh báo `paper_supported_content_join_review`. Cùng 8 trang phát triển giữ đủ 1.539/1.583 hộp từ (97,22%), còn 44 hộp thiếu; 10 ảnh chụp giữ nguyên khung và 3 ROI âm vẫn bị từ chối. Đây không phải điểm OCR hoặc test độc lập. Chi tiết ở kế hoạch; bằng chứng `artifacts/scanner_dev/content_day2_20261130/comparison.json`.

### Kiểm định bổ sung toàn luồng scan

Mục 3.6 của báo cáo giữ bảng tiêu chí và kết quả audit. Lượt `artifacts/scanner_dev/scanner_quality_20261119/` có 23 mẫu: 14 ảnh có tài liệu, 6 ROI không có tờ giấy chính từ một ảnh train và 3 ca tổng hợp. Phát hiện giữ nội dung chưa đạt trên 8 trang FUNSD: 864/1.583 hộp từ được giữ đủ. Hai ảnh tiếng Anh cũ có CER/WER tốt hơn sau tăng cường. Không dùng các kết quả này để chỉnh detector đã chốt; không coi mẫu nhỏ là đánh giá độc lập.

Để tái hiện audit nhỏ, dùng tên mới:

```powershell
python -X utf8 tools/evaluation/quality_audit.py --run-name scanner_quality_recheck
```

Lệnh không quét lại 24.889 ảnh; tính sai số góc từ dự đoán đã lưu và chạy scan/OCR trên các mẫu nhỏ cố định. Nhãn dùng chấm sau scan, không tham gia chọn crop. Tập FUNSD đã scan sẵn được dùng kiểm tra giữ trang khi đưa qua scanner như ảnh đầu vào chưa rõ loại; sản phẩm vẫn có `--input-type scan` để bỏ scanner khi người dùng biết ảnh đã scan.

## 2. Cài đặt

Python 3.12 64-bit, chạy PowerShell từ thư mục gốc. Trên máy mới, sao chép riêng [gói mô hình cục bộ](artifacts/history/scanner_models_20261227.zip) vào gốc dự án. Git không chứa gói này. Chạy `Expand-Archive -LiteralPath .\scanner_models_20261227.zip -DestinationPath .` trên bản clone mới để đặt mô hình vào `models/`. Gói gồm DocAligner, hai bộ đọc Việt và hai bảng N-gram. Vẫn cần Tesseract và môi trường RapidOCR bên dưới. PyArrow trong requirements dùng để đọc Parquet khi tạo lại N-gram.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Nếu đã có venv thì chỉ cần kích hoạt. Có thể thay `python` bằng `.\venv\Scripts\python.exe` nếu không kích hoạt được.

**Mô hình DocAligner:** tải [FastViT-T8 ONNX từ liên kết upstream](https://drive.google.com/uc?export=download&id=1W88oOkHjMza6xXbDxrG8k_C-Tf2aYKJ4), đặt tại `models/docaligner/fastvit_t8.onnx` (khoảng 13,17 MB). SHA-256 đã thử: `950070fd4a46e25d46db7c35d0ed77612d9063f70d4543c7c504f0da6a943a89`. Nguồn: [DocsaidLab/DocAligner](https://github.com/DocsaidLab/DocAligner). Không cần PyTorch; dự án chạy ONNX bằng OpenCV.

**OCR:** cài Tesseract tại `C:\Program Files\Tesseract-OCR\tesseract.exe`. Mô hình tiếng Anh đã tinh chỉnh nằm ở `models/funsd_english/funsd_eng.traineddata` trên máy hiện tại. Nhánh đối chứng Tesseract gốc dùng `--ocr-engine tesseract --ocr-model standard`; xem [hướng dẫn OCR](docs/guides/thu_ocr_mot_anh.md) và [báo cáo OCR lịch sử](docs/history/week3_ocr_report.md) để tái tạo mô hình tinh chỉnh.

Ảnh dữ liệu và trọng số mô hình chỉ giữ cục bộ, không có trong GitHub. Thiếu DocAligner thì tải mô hình hoặc chọn `classic`; chương trình không âm thầm thay phương pháp.

## 3. Chạy một ảnh

### Thử OCR học sâu trên ảnh chụp mới (22/11/2026)

`--ocr-engine rapidocr` dùng RapidOCR 3.10.0/ONNX Runtime 1.32.0 với các mô hình đi kèm: PP-OCRv6 small cho detect/recognize và bộ phân loại hướng dòng v2.0. Đã được người dùng chọn làm OCR mặc định sau so sánh FUNSD; Tesseract/FUNSD/PSM 11 giữ làm đối chứng. Chưa có CER/WER trên ba ảnh mới; chúng là ba lần chụp cùng một trang, không phải ba tài liệu độc lập.

Khung dòng RapidOCR dùng cho chọn hướng đọc và crop dự phòng, sau đó OCR ảnh màu đã cắt/nắn. `scanner/orientation.py` thử bốn hướng. Với RapidOCR và ảnh có cạnh ngắn từ 600 px, thu cạnh dài về tối đa 1.300 px rồi lấy nửa chiều rộng và nửa chiều cao ở giữa. Chấp nhận nếu có ít nhất 100 chữ cái đáng tin và điểm cao nhất gấp ít nhất 2,5 lần điểm kế tiếp. Khi vùng giữa trống, tương phản thấp hoặc điểm chưa đủ, kiểm tra lại toàn trang với cạnh dài tối đa 1.800 px. Cắt và nắn trên ảnh gốc. Khi chiếu được các hộp chữ từ ảnh gốc để kiểm tra mất nội dung, bỏ lượt đọc ảnh nắn chỉ để đếm chữ. Trường `scan_reliable_characters` khi đó có thể là `null`. Không ép mọi tài liệu ngang thành dọc. DocAligner/Canny/Otsu không đổi mô hình.

**Luồng ngày 29/12** — Với tiếng Việt mặc định, ảnh xem trước sau cắt/nắn đã được bù sáng nếu cần. Khi xác nhận, giao diện lưu ảnh này thành `scan.png` để tải và nhận dạng. Nếu đổi ngôn ngữ làm thay đổi độ sáng của ảnh, cần xác nhận lại khung đã chọn. Khi chạy lại với `--input-type scan`, giữ `metadata.json` cạnh `scan.png` để chương trình nhận ra ảnh đã bù sáng.

Với RapidOCR tìm dòng và Tesseract tiếng Việt mặc định, Grid đo nền giấy theo lưới 12 × 10 trên ảnh xám thu về 400 × 480. Mỗi ô lấy phân vị 85. Khi P95 − P5 của các ô đạt 60/255, nội suy song tuyến tính nền lên kích thước trang, tăng sáng vùng tối về trung vị nền, tối đa 1,8 lần. Mức bù tăng dần trong khoảng chênh 0–20 mức xám. Grid chạy trước khi phóng ảnh, tìm dòng và đọc chữ. Nhánh tiếng Anh, Tesseract độc lập và bộ đọc Việt chỉ định riêng giữ cách chuẩn bị cũ.

Xem `scan_grid.applied` trong `metadata.json` để biết Grid có chạy hay không. `ocr_input_image` cho biết ảnh thực tế dùng để đọc. Cờ `--no-ocr-prepare` tắt cả Grid, phóng ảnh và viền nên không dùng riêng cờ này để đo tác động của Grid trên ảnh nhỏ.

```text
Ảnh gốc → chọn hướng → detect/cắt/nắn → Grid tiếng Việt nếu cần → scan.png
                                                               └→ phóng/thêm viền khi cần → OCR → text.txt
```

Cài riêng một lần từ gốc dự án (cùng lệnh dùng được trong Git Bash hoặc PowerShell):

```text
python -m venv artifacts/ocr/runtime
artifacts/ocr/runtime/Scripts/python.exe -m pip install rapidocr==3.10.0 onnxruntime==1.32.0
```

Chạy cả scan và OCR:

```text
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/ten_anh.jpg" --ocr-engine rapidocr
```

Trong thư mục pipeline mới: `scan.png` là ảnh màu cuối dùng chung để xem và OCR; `ocr_input.png` chỉ có khi cần phóng ảnh hoặc thêm viền; `text.txt`, `text_raw.txt`, `ocr.json` và `metadata.json` giữ kết quả chữ, tọa độ và nguồn. Không tạo `scan_color.png` trùng ảnh. Runtime RapidOCR và trọng số chỉ giữ cục bộ.

Nguồn: [RapidOCR](https://github.com/RapidAI/RapidOCR). Các kết quả SmartDoc và OCR ngày 19/11 là mốc cũ, không phải phép đo lại cho luồng thử ngày 22/11.

**Sửa crop dự phòng 22/11/2026:** cụm chữ chính được nối với các đoạn gần theo chiều dọc khi chúng chồng lấn ngang và khoảng trống giữa chúng có nền giấy sáng liên tục. Không lấy hộp bao mọi chữ trong ảnh. Ảnh `anh_thu.png` đã giữ lại mục 3 ở cuối trang; đây là sửa trên mẫu phát triển, chưa chứng minh giữ đủ nội dung cho mọi ảnh.

**Scan tự động một ảnh, không xuất văn bản OCR:**

```powershell
python -X utf8 src/document_scanner/scanner/scan_image.py --image "data/raw/thu_detect/anh_2.jpg"
```

Lệnh tự nối DocAligner và cắt dự phòng. Phần dự phòng tìm các cụm nét chữ trên nền sáng, dùng hộp từ Tesseract làm bằng chứng rồi chọn **một vùng có diện tích lớn nhất**, không lấy hộp bao tất cả chữ trong ảnh. Không có vùng đủ bằng chứng thì báo thất bại. Đây là quy tắc chọn vùng, chưa bảo đảm hiểu đúng trang chính trong mọi ảnh nhiều giấy.

Mỗi ảnh có một thư mục cố định `data/processed/scan/image_<tên>_<mã_đường_dẫn>/`: `scan.png` là ảnh màu sau cắt/nắn và `region.png` đánh dấu vùng trên ảnh gốc. Metadata ở thư mục cùng tên trong `artifacts/scans/`. Không tạo TXT trong lệnh scan riêng, không tạo thêm bản tăng cường hoặc `scan_color.png`.

**Chạy lại cùng ảnh sẽ cập nhật kết quả tại chỗ, không sinh thư mục thời gian mới.** Nếu lần chạy mới thất bại, ảnh thành công cũ được bỏ để tránh xem nhầm. Các file ghi chú riêng không bị xóa. Ảnh khác cùng tên được phân biệt bằng mã đường dẫn. Chỉ thêm `--new-run` khi chủ động muốn lưu một lượt lịch sử riêng; benchmark theo lô vẫn giữ cách lưu riêng từng lượt.

Scanner kiểm tra ảnh màu sau cắt/nắn: kích thước, vùng giấy sáng, nét giống chữ và độ sắc nét. Khung trang không đạt thì thử vùng chữ; đầu ra vẫn không đạt thì từ chối. `configs/scan.json` chỉ giữ ngưỡng chất lượng, chưa phải bộ phân loại tài liệu độc lập.

Nhánh dự phòng hiện thử tìm tứ giác từ mặt nạ giấy trong vùng nội dung chính và nắn phối cảnh nếu qua kiểm tra giữ hộp chữ/nét ảnh. Kết quả vẫn ghi là `content_fallback`, kèm `content_detection.perspective_refinement`; đây là khung ước lượng theo nội dung, không phải DocAligner đã tìm góc thành công. Nếu không đủ bằng chứng thì giữ cách xoay/cắt cũ.

Đã gỡ bước tăng tương phản/làm trắng nền từ 08/12/2026, không có nhánh hoặc cờ bật/tắt thay thế. `appearance.py` chỉ giữ kiểm tra chất lượng và ước lượng vùng giấy cho crop. `--detect-only` vẫn chỉ thử detector, không cắt dự phòng.

Thêm `--detect-only` để chỉ kiểm tra detector, tắt cắt dự phòng; `--method both` so sánh hai phương pháp riêng. File thử cũ `detect_image.py` đã được thay bằng `scan_image.py`; các kết quả cũ ở `data/processed/detect/` được giữ để đối chiếu. Xem [sổ ghi chú detect](docs/guides/ghi_chu_detect.md) để ghi các ca thử.

Mặc định dùng DocAligner rồi OCR tiếng Anh:

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg"
```

Chạy cùng ảnh bằng Canny/Otsu để so sánh:

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg" --scanner-method classic
```

Đầu ra ở `data/processed/pipeline/<run_id>/`: `scan.png` là ảnh màu sau cắt/nắn, `text.txt`, `text_raw.txt`, `ocr.json`, `metadata.json`; có `ocr_input.png` khi cần phóng ảnh hoặc thêm viền và `evaluation.json` khi có `--reference`. Cả RapidOCR lẫn nhánh đối chứng Tesseract đọc ảnh màu này hoặc bản chuẩn bị từ nó. Ảnh đã scan dùng `--input-type scan`. Xem `ocr_input_image` trong metadata để biết file thực sự được đọc.

### OCR tiếng Việt trên ảnh chụp

**Kiểm tra số đầu mục trước khi ghép đoạn.** Khi các lượt đọc khác nhau, hệ thống kiểm tra lại đầu dòng và đối chiếu hai mục cùng lề phía trên, phía dưới. Chỉ xét số từ 1 đến 99 kèm dấu chấm hoặc ngoặc đóng đã xuất hiện trong kết quả OCR. Ví dụ, giữa mục 7 và 9, hệ thống chỉ đổi `s` thành `8.` nếu có thêm bằng chứng từ ảnh. Xem `recognition_preparation.marker_review` trong `ocr.json` để kiểm tra từng đề xuất.

Trên 8 ảnh phát triển, bước này sửa 3 đầu mục ở 2 đề thi, giảm từ 197 xuống 193 lỗi ký tự (CER từ 1,33% xuống 1,30%). Sáu trang còn lại giữ nguyên văn bản. Chưa đánh giá trên tập độc lập.

**Thử nghiệm dữ liệu công khai — hồ sơ lịch sử:** lượt `vie_public_pilot_20261223` đã thử 3.000 dòng train công khai, sáu trang dự án chỉ làm validation phát triển. Mốc 400 giảm CER 1,1948% → 1,1207% nhưng tăng lỗi dấu thanh 13 → 18, nên không thay model mặc định. Ngày 26/12 đã bỏ công cụ và các sửa mã/test huấn luyện thử chưa commit theo yêu cầu người dùng. Giữ dữ liệu, log, trọng số thử và kết quả tại `artifacts/ocr/vie_finetune/vie_public_pilot_20261223/` để đối chiếu; không có lệnh tái chạy công cụ này trong bản mã hiện tại. Chi tiết và giới hạn ở [ghi chú cải tiến](docs/ghi_chu_cai_tien.md).

**Chốt hiện tại 08/12/2026 theo người dùng:** `--lang vie` mặc định dùng **RapidOCR tìm dòng + Tesseract LSTM đã fine-tune đọc chữ**. File mặc định ổn định: `models/tesseract_vi_finetuned/vie.traineddata`, SHA-256 `ca9d2fab17876312165ea399eb280033adadbd1e11611d3694483a0ac135ac2f`. Thiếu/sai file sẽ báo lỗi, không tự chuyển bộ đọc. Máy mới cần có đúng file này từ lượt pilot đã lưu (trọng số không push Git); chỉ tải bản `vie_best` gốc chưa đủ. Muốn đối chứng gốc, thêm `--vie-tessdata-dir "models/tesseract_vi"`; huấn luyện lại luôn khởi đầu từ bản gốc đã khóa hash. `ocr.json` ghi `recognizer=tesseract_vie_finetuned_psm7_empty_to13`, vai trò model và hash thực tế. `--ocr-engine tesseract` riêng là nhánh đối chứng, không phải luồng kết hợp mặc định này.

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/Trang1.jpg" --lang vie
```

Chọn theo kết quả phát triển 1,24% CER/3,88% WER, chưa có test độc lập; tiêu đề THỬ vẫn còn sai. Đã gỡ nhánh VietOCR và tài nguyên thử riêng theo yêu cầu; chỉ giữ bảng số liệu đối chứng cục bộ. Có 88 kiểm thử còn lại đạt. Các đoạn mô tả quyết định giữ model gốc trong lượt pilot bên dưới là lịch sử trước lần chốt này.

**Pilot fine-tune LSTM 08/12:** đã có `tools/training/finetune_vietnamese.py` để tạo ảnh dòng có nhãn, tạo `.box/.lstmf`, huấn luyện tiếp từ `vie_best`, xuất model và chấm đối chứng. Tỷ lệ 5 dòng thường/1 dòng nhóm dấu; train dùng Arial/Times, validation dùng Calibri và câu khác. Không lấy ảnh/TXT sáu trang báo cáo làm dữ liệu train; không thay bảng ký tự hoặc sửa nội dung hậu kỳ. Lượt nhỏ gồm 288 train + 72 validation, learning rate `0.0001`, tối đa 200 vòng; checkpoint cuối do trainer chọn theo lỗi train, chưa chọn theo kiểm định độc lập.

Trên sáu trang phát triển đã xem: gốc CER/WER **1,50%/4,77%** → pilot **1,24%/3,88%**; bản Tesseract chữ in cộng đồng đối chứng **1,32%/4,18%**. Pilot vẫn đọc tiêu đề thành THỦ, sửa một dòng thử việc nhưng dòng ngày vẫn thứ; còn lỗi mới. Nhóm dấu validation tổng hợp vốn đã đúng hết với model gốc (0/433 ký tự), pilot sai 1 ký tự: chưa chứng minh học dấu tốt hơn tổng quát. Giữ mặc định gốc. Bằng chứng `artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/summary.json`, `review_real.html`; TXT tham chiếu thật chưa kiểm chứng, cùng một tài liệu, không phải test độc lập.

Thử model pilot qua toàn pipeline (chỉ thay trọng số OCR, ghi hash thực tế):

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/Trang1.jpg" --lang vie --vie-tessdata-dir "models/tesseract_vi_finetuned" --ocr-layout plain
```

Không truyền `--vie-tessdata-dir` thì dùng Tesseract fine-tune đã chốt, có kiểm tra hash; truyền `models/tesseract_vi` để đối chứng gốc. Cờ này chỉ hợp lệ cho RapidOCR khoanh dòng + Tesseract đọc tiếng Việt, không dùng cho nhánh Tesseract cả trang. Lượt smoke chọn trực tiếp model pilot đã lưu: `data/processed/pipeline/20261208_200043_354570/`, đầu vào OCR khớp SHA-256 và model đúng hash pilot. 90 kiểm thử hiện tại đạt. Không tự sửa hai bản báo cáo.

Để tái hiện một pilot mới trên máy đã cài đủ `tesseract`, `combine_tessdata`, `lstmtraining` và các font Windows ở trên:

```powershell
python -X utf8 tools/training/finetune_vietnamese.py --run-name vie_focus_pilot_recheck --iterations 200
```

Mỗi run-name mới giữ riêng dữ liệu/log/checkpoint/model/kết quả trong `artifacts/ocr/vie_finetune/`; không ghi đè mốc cũ. Có thể chạy `--stage prepare`, `train`, `evaluate` riêng; không coi dữ liệu tổng hợp dễ là thay thế kiểm thử ảnh chụp thật. Bước tiếp theo cần dữ liệu sát kiểu font/ảnh chụp và tài liệu độc lập có nhãn đã kiểm chứng. Nguồn phương pháp: [tesstrain](https://github.com/tesseract-ocr/tesstrain), [fine-tune LSTM](https://tesseract-ocr.github.io/tessdoc/tess5/TrainingTesseract-5.html). Nguồn model cộng đồng: [enterprise-printed-ocr-vietocr-tesseract](https://huggingface.co/lenhanm1/enterprise-printed-ocr-vietocr-tesseract); revision/hash lưu ở `models/tesseract_vi_enterprise/source.json`, chưa xác minh trùng dữ liệu huấn luyện.

Mặc định tiếng Anh vẫn dùng RapidOCR PP-OCRv6 small. Với `--lang vie`, luồng scan dùng cùng bằng chứng dòng RapidOCR như trước; OCR cuối dùng RapidOCR khoanh dòng, nắn từng polygon trên bản màu và Tesseract `vie` đã fine-tune từ tessdata_best đọc từng dòng bằng PSM 7. Sau đó vẫn gom bố cục auto/form/columns/plain. `metadata.json` ghi backend `rapidocr_detection_tesseract_vie`; đây là cấu hình kết hợp hai bộ, không phải PP-OCRv6 đã được huấn luyện thêm tiếng Việt.

```text
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/Trang1.jpg" --lang vie
```

Chạy cả 6 ảnh trong Git Bash:

```bash
for img in data/raw/thu_ocr/Trang{1..6}.jpg; do
  python -X utf8 src/document_scanner/pipeline.py --image "$img" --lang vie
done
```

Ảnh scan sẵn thêm `--input-type scan`. `scan.png` là ảnh màu dùng chung để xem/OCR; chỉ thêm `ocr_input.png` nếu cần phóng ảnh hoặc thêm viền. `text.txt` theo auto, `text_raw.txt` giữ gốc, `ocr.json` lưu khung dòng và backend. Không tự điền lại dấu hoặc dùng chữ của bộ khác để thay dòng Việt rỗng.

Trên máy mới, cài Tesseract và môi trường RapidOCR theo mục cài đặt; tải [vie.traineddata chính thức](https://github.com/tesseract-ocr/tessdata_best/blob/main/vie.traineddata), đặt tại `models/tesseract_vi/vie.traineddata`. SHA-256 bản đã thử: `b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45`. Mô hình không push GitHub. Code kiểm tra hash và báo lỗi khi thiếu/sai bản, không âm thầm chạy bộ đọc thiếu dấu.

Kiểm tra trực tiếp bảng ký tự trong file PP-OCRv6 small đang dùng: thiếu nhiều ký tự Việt có dấu và không có dấu tổ hợp để ghép lại. Bản Latin PP-OCRv5 tải thử cũng thiếu các ký tự này, nên không được chọn. Vấn đề này cũng được ghi nhận tại [PaddleOCR #18254](https://github.com/PaddlePaddle/PaddleOCR/issues/18254). Không sửa bảng ký tự ONNX bằng cách chèn thêm chữ vì trọng số đầu ra chưa được huấn luyện cho chúng.

Giới hạn: sáu ảnh là mẫu phát triển của cùng một tài liệu, không phải sáu tài liệu độc lập; chưa có TXT đầy đủ được kiểm chứng để chấm CER/WER. OCR còn có thể sai dấu, tên riêng, số hoặc chữ chạm chữ ký. Scanner vẫn có thể cắt thiếu tiêu đề; OCR không phục hồi phần đã mất. Viền trắng 12 px chỉ giữ cho crop không thuộc nền tối theo chính sách 25/12; không khôi phục dấu nằm ngoài polygon.

### Bố cục form và nhiều cột ngày 22 tháng 11

RapidOCR là bộ đọc mặc định. Trên 30 trang FUNSD validation cùng đầu vào đã chuẩn bị, RapidOCR đạt CER 6,80%, WER 28,65%; Tesseract/funsd_eng/PSM 11 đạt 19,41% và 42,29%. Chấm theo vùng nhãn sau OCR toàn trang, không dùng nhãn để cắt ảnh. Đây là validation đã dùng phát triển, không phải test độc lập; chưa đo đúng quan hệ ô form. Lượt: `artifacts/ocr/funsd_validation_20261122/results.json`.

`--ocr-layout auto` mặc định: khi có từ hai nhãn dạng dấu hai chấm, thử gom theo hàng form; trường hợp khác thử chia cột bằng khoảng trắng XY-cut. `form` ghép khung cùng hàng, `columns` ưu tiên đọc từng cột, `plain` giữ thứ tự RapidOCR gốc. Đây là heuristic hình học, không phải mô hình hiểu bảng/form; có thể chọn sai nên luôn lưu `text_raw.txt` và cảnh báo `layout_geometry_review`.

```text
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/funsd/dataset/training_data/images/716552.png" --input-type scan --ocr-layout form
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg" --ocr-layout columns
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg" --ocr-engine tesseract
```

`text.txt` là văn bản đã sắp xếp; `text_raw.txt` giữ nguyên thứ tự dòng OCR. `ocr.json` giữ khung dòng gốc, `layout.blocks` và các cặp nhãn–giá trị ứng viên trong `layout.fields` kèm ID dòng. Không suy đoán ô trống, trạng thái checkbox hoặc tự sửa chữ; giá trị nhiều dòng và bảng phức tạp còn cần kiểm thử. OCR đã tự phát hiện/cắt từng dòng bên trong bộ đọc; bố cục mới gom các kết quả dòng, chưa thêm mô hình nhận dạng ô bảng.

### OCR tiếng Anh hiện tại

Mặc định dùng RapidOCR. Mốc Tesseract `funsd_eng` trước đó được giữ để đối chiếu. Trên 30 trang validation FUNSD, chuẩn bị ảnh nhỏ giúp CER 21,04% → 19,41%, WER 48,01% → 42,29% (chấm theo vùng nhãn sau OCR toàn trang, chưa đo thứ tự đọc). PSM 11 tốt hơn PSM 3/4 trên tập này; hai ảnh chụp cũ đã chạy toàn pipeline đạt CER/WER 0%/0% và 1,06%/7,69%. Đây là kết quả phát triển, không phải test độc lập mới.

Mở `text.txt` để xem chữ; `ocr.json` để kiểm tra từ, dòng và tọa độ trên ảnh OCR. Điểm tin cậy Tesseract không phải độ chính xác. Dùng `--input-type scan` cho FUNSD/ảnh đã scan để bỏ bước cắt trang. OCR không sửa lỗi scanner làm mất chữ.

Lệnh đối chứng chuẩn bị ảnh: thêm `--no-ocr-prepare`. Mốc so bộ đọc chính giữ ở `artifacts/ocr/funsd_validation_20261122/`; các lượt tiền xử lý cũ đã rút gọn còn bảng số liệu. Xem [hướng dẫn OCR](docs/guides/thu_ocr_mot_anh.md).

## 4. Kiểm tra detect theo lô

Lệnh dưới **không lưu ảnh scan, không chạy OCR**; đặt tên mới cho mỗi lần chạy:

```powershell
python -X utf8 tools/evaluation/benchmark_detection.py --method docaligner --run-name doc_full_v2 --workers 4
python -X utf8 tools/evaluation/benchmark_detection.py --method classic --run-name classic_full_v2 --workers 4
```

Kết quả ở `artifacts/scanner_dev/<run_name>/`: `results.csv`, `summary.csv`, `run_info.json` và snapshot nguồn. `complete: true` nghĩa là đã chạy xong. Không chấm nhãn test. Mỗi worker DocAligner dùng mạng riêng để tránh truy cập đồng thời một mạng.

Muốn kiểm tra nhanh đúng 200 ảnh phát triển:

```powershell
python -X utf8 tools/evaluation/benchmark.py --method docaligner --run-name doc_dev_v2
```

Muốn **tạo ảnh scan** theo lô, có thể bắt đầu với 20 ảnh validation:

```powershell
python -X utf8 tools/scanning/scan.py --method docaligner --split val --limit 20 --workers 4
```

Ảnh cuối: `data/processed/scan/<run_id>/`. Metadata/CSV: `artifacts/scans/<run_id>/`. Bỏ `--limit` và đổi `--split all` nếu chủ động muốn tạo ảnh cho toàn bộ dữ liệu. Chấm kết quả scan bằng `python -X utf8 tools/evaluation/evaluate.py`; chỉ chấm train/val.

## 5. Cấu trúc cần nắm

```text
src/document_scanner/
  pipeline.py                # Nối scanner, cắt dự phòng và OCR
  data/                      # Nạp, kiểm tra và chia tập dữ liệu
  scanner/
    detect.py                # Chọn phương pháp, điểm gọi chung
    docaligner.py            # Mô hình bốn góc mặc định
    classic.py               # Canny/Otsu và các cải tiến truyền thống
    geometry.py              # Kiểm tra góc và nắn phối cảnh
    scan_image.py            # Scanner một ảnh dùng chung, CLI scan không xuất OCR
    content_scan.py          # Cắt vùng chữ dự phòng bằng Tesseract
  ocr/                       # Đọc chữ, bố cục và N-gram
  ui/                        # Chỉnh ảnh, hàng đợi và lưu kết quả
tools/
  scanning/                  # scan.py chạy theo lô, manual_scan.py chỉnh góc
  training/                  # Chuẩn bị FUNSD, fine-tune Anh/Việt và tạo N-gram
  evaluation/                # Benchmark, chấm IoU, đánh giá OCR và chất lượng scan
tests/                       # Kiểm thử tự động
docs/                        # Báo cáo hiện tại, hướng dẫn, kết quả nhỏ
  bao_cao_cuoi_ky/           # Báo cáo PDF, mã LaTeX và PowerPoint
  noi_bo/                    # Kịch bản, slide PDF và ZIP LaTeX kèm ảnh, chỉ lưu cục bộ
  history/                   # Báo cáo và bảng thử nghiệm cũ, không dùng để chạy
artifacts/scanner_dev/        # Hai lượt detect hoàn chỉnh và ảnh so sánh
artifacts/history/            # Kết quả cũ đã gom để có thể khôi phục
data/raw/                    # Ảnh và nhãn gốc
data/processed/              # Ảnh scan minh họa và đầu ra mới
models/                      # Trọng số đang dùng trên máy
```

Không xóa cả thư mục `artifacts/`. Môi trường RapidOCR đang dùng nằm tại `artifacts/ocr/runtime/`. Các lần thử đã dọn nằm trong `artifacts/history/experiments_20261227.zip` theo đường dẫn tương đối từ gốc dự án. Hồ sơ thử nghiệm giữ trong `docs/history/`. Sau xác nhận của người dùng, đã xóa các lượt thử trung gian, ảnh đầu ra cũ và mô hình DBNet không dùng (khoảng 100 MB). `artifacts/history/` giữ hồ sơ cũ và bản nén thử nghiệm; hai lượt detect toàn bộ và bộ ảnh so sánh hiện tại vẫn được giữ riêng.

Kiểm thử: `python -X utf8 -m unittest discover -s tests`. Xem [hướng dẫn scanner](docs/guides/phase2_scanner.md) để giải thích Canny/Otsu, heatmap và trạng thái cảnh báo.
