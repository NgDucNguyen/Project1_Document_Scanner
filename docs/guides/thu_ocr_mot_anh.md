# Hướng dẫn thử OCR tiếng Anh với một ảnh

## Thử ảnh bị xoay ngang và bộ đọc mới — 22/11/2026

Scanner đã thêm chọn hướng đọc 0/90/180/270 độ trước detect/crop; không chọn theo riêng chiều rộng/cao. Hướng không đủ rõ được giữ nguyên và cảnh báo `reading_orientation_review`. `metadata.json` lưu `orientation`, điểm bằng chứng từng hướng và ma trận; điểm không phải độ chính xác.

Để thử bộ đọc PP-OCRv6 (môi trường riêng đã cài trên máy này), chạy:

```text
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/ten_anh.jpg" --ocr-engine rapidocr
```

Xem ảnh màu ở `scan.png`, chữ ở `text.txt`, các dòng đọc được ở `ocr.json`. RapidOCR cũng cung cấp khung dòng cho crop dự phòng nên có thể chọn vùng khác Tesseract. Không có bản tăng tương phản riêng. RapidOCR là mặc định; dùng `--ocr-engine tesseract` để đối chứng. Xem README để cài môi trường trên máy khác.

**Cập nhật 08/12/2026:** bỏ hoàn toàn tăng tương phản/làm trắng nền. `scan.png` giờ là ảnh màu sau cắt/nắn và được dùng cho OCR; nếu cần phóng/thêm viền thì tạo `ocr_input.png`. Không tạo thêm `scan_color.png`. Các đối chiếu màu/tăng cường ngày 22/11 là lịch sử, không phải nhánh hiện hành.

Chạy ba ảnh hiện có trong **Git Bash**:

```bash
for img in data/raw/thu_ocr/179531*.jpg; do
  python -X utf8 src/document_scanner/pipeline.py --image "$img" --ocr-engine rapidocr
done
```

Ba kết quả đã chạy: `data/processed/pipeline/20261122_130927_617220/` (ảnh …5187), `20261122_130802_173183/` (…5216), `20261122_130914_317728/` (…5232). Đây là các mốc, lần chạy mới sẽ in thư mục mới. File `english_01.txt` hiện là đoạn mẫu khác nội dung “In the Evening”, không dùng nó làm nhãn cho ba ảnh này.

**Cập nhật 19/11/2026:** ảnh chụp mặc định được DocAligner tìm góc trước khi OCR; cần mô hình ONNX theo [README](../../README.md). Muốn đối chứng Canny/Otsu, thêm `--scanner-method classic`. OCR cuối mặc định là RapidOCR; Tesseract/FUNSD là đối chứng. Với `--input-type scan`, chương trình bỏ qua tìm góc và không cần DocAligner.

## OCR tiếng Việt trên ảnh chụp

**Mặc định hiện tại (chốt 08/12):** RapidOCR tìm dòng + Tesseract fine-tune ở `models/tesseract_vi_finetuned/vie.traineddata`. Chỉ cần `--lang vie`, không cần chỉ thư mục pilot. Muốn so với bản gốc thêm `--vie-tessdata-dir "models/tesseract_vi"`. Kiểm tra `ocr.json` → `recognizer`, `recognizer_model_role`, `models`; mặc định phải là `tesseract_vie_finetuned_psm7_empty_to13`/`default_finetuned`, hash xem README. Những ghi chú giữ mặc định gốc ở các lượt thử bên dưới là lịch sử. Trên máy mới phải có đúng trọng số fine-tune; thiếu/sai model sẽ báo lỗi.

Pilot fine-tune LSTM (08/12): muốn đối chứng trọng số tự huấn luyện, thêm `--vie-tessdata-dir "models/tesseract_vi_finetuned" --ocr-layout plain` vào lệnh `--lang vie`. Thiếu model sẽ báo lỗi, không tự về model gốc. Trong metadata/ocr.json xem thư mục và SHA-256 thực tế. Xem `artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/review_real.html`: điểm sáu trang cũ giảm nhưng tiêu đề vẫn THỦ, bản fine-tune đã được người dùng chọn làm mặc định. Cách tạo dữ liệu/huấn luyện ở README; TXT chạy thử `data/processed/pipeline/20261208_200043_354570/text.txt`.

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

Ảnh scan sẵn thêm `--input-type scan`. Mỗi lượt lưu một `scan.png` màu, thêm `ocr_input.png` khi cần phóng/thêm viền; `text.txt` theo nhánh auto, `text_raw.txt` theo thứ tự gốc, `ocr.json` giữ khung dòng. Nhánh Việt không tự khôi phục dấu hoặc thay dòng rỗng bằng chữ của bộ đọc khác.

Trên máy mới, cài Tesseract và môi trường RapidOCR theo mục cài đặt; tải [vie.traineddata chính thức](https://github.com/tesseract-ocr/tessdata_best/blob/main/vie.traineddata), đặt tại `models/tesseract_vi/vie.traineddata`. SHA-256 bản đã thử: `b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45`. Mô hình không push GitHub. Code kiểm tra hash và báo lỗi khi thiếu/sai bản, không âm thầm chạy bộ đọc thiếu dấu.

Kiểm tra trực tiếp bảng ký tự trong file PP-OCRv6 small đang dùng: thiếu nhiều ký tự Việt có dấu và không có dấu tổ hợp để ghép lại. Bản Latin PP-OCRv5 tải thử cũng thiếu các ký tự này, nên không được chọn. Vấn đề này cũng được ghi nhận tại [PaddleOCR #18254](https://github.com/PaddlePaddle/PaddleOCR/issues/18254). Không sửa bảng ký tự ONNX bằng cách chèn thêm chữ vì trọng số đầu ra chưa được huấn luyện cho chúng.

Giới hạn: sáu ảnh là mẫu phát triển của cùng một tài liệu, không phải sáu tài liệu độc lập; chưa có TXT đầy đủ được kiểm chứng để chấm CER/WER. OCR còn có thể sai dấu, tên riêng, số hoặc chữ chạm chữ ký. Scanner vẫn có thể cắt thiếu tiêu đề; OCR không phục hồi phần đã mất. Viền trắng 12 px chỉ hỗ trợ đọc crop, không khôi phục dấu nằm ngoài polygon.

## 1. Chuẩn bị ảnh và văn bản chuẩn

Chọn một ảnh trang tài liệu tiếng Anh rõ chữ. Nếu là ảnh chụp, nên nhìn thấy cả bốn góc trang; hạn chế mờ, bóng và che khuất chữ. Chương trình đọc các định dạng ảnh thông dụng như JPG, JPEG và PNG.

Trong VS Code, tạo thư mục `data/raw/thu_ocr/`, rồi đặt hai file vào đó:

```text
data/raw/thu_ocr/
├── anh.jpg       # Ảnh cần kiểm tra; tên và phần mở rộng có thể khác
└── nhan.txt      # Văn bản chuẩn, tùy chọn
```

File `nhan.txt` chứa **nội dung đúng có trong ảnh**, do bạn gõ lại hoặc lấy từ tài liệu gốc. Giữ đúng chữ hoa, chữ thường và dấu câu; sắp xếp theo thứ tự mong muốn. Lưu file dưới dạng **UTF-8** trong VS Code hoặc Notepad. Khi đặt tên, chú ý tránh `nhan.txt.txt` nếu Windows đang ẩn đuôi file.

Ví dụ, nếu trong ảnh thực sự có đúng hai câu sau thì `nhan.txt` ghi:

```text
My name is John.
This is a test document.
```

Nếu chưa có văn bản chuẩn, bạn vẫn chạy được OCR và tự nhìn so sánh. Muốn tính CER/WER thì cần `nhan.txt` phù hợp với ảnh. Ảnh và TXT trong `data/raw/` chỉ lưu trên máy, không được Git theo dõi.

## 2. Mở terminal

Mở thư mục gốc dự án trong VS Code. Chọn **Terminal → New Terminal**. Kích hoạt môi trường nếu terminal chưa hiện `(venv)`:

**Git Bash:**

```bash
source venv/Scripts/activate
```

**PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

Các lệnh phía dưới dùng `python` và chạy từ thư mục gốc dự án. Tesseract phải được cài trên máy; file cấu hình đường dẫn hiện nằm trong `src/document_scanner/ocr/recognize.py`.

## 3. Chạy ảnh chụp có file TXT

Nếu tên file đúng như ví dụ ở bước 1:

```bash
python -X utf8 src/document_scanner/pipeline.py --input-type photo --image "data/raw/thu_ocr/anh.jpg" --reference "data/raw/thu_ocr/nhan.txt"
```

Chương trình sẽ tìm góc, nắn trang, nhận dạng tiếng Anh và so sánh văn bản OCR với `nhan.txt`. Thay tên và đuôi trong lệnh cho đúng file thực tế; giữ dấu ngoặc kép nếu đường dẫn có khoảng trắng.

**Chưa có TXT:** bỏ phần `--reference`:

```bash
python -X utf8 src/document_scanner/pipeline.py --input-type photo --image "data/raw/thu_ocr/anh.jpg"
```

**Ảnh đã scan hoặc đã cắt thẳng sẵn:** dùng `--input-type scan`. Chế độ này đưa ảnh trực tiếp vào OCR, không tìm góc trang:

```bash
python -X utf8 src/document_scanner/pipeline.py --input-type scan --image "data/raw/thu_ocr/anh.jpg" --reference "data/raw/thu_ocr/nhan.txt"
```

## 4. Xem kết quả

Terminal sẽ in đường dẫn đầu ra, ví dụ `data/processed/pipeline/20261109_.../`. Mỗi lượt thành công có thư mục riêng:

- `scan.png`: ảnh màu cuối sau cắt/nắn, dùng để xem và OCR. Mở ảnh này để kiểm tra mất chữ/chọn nhầm vùng.
- `text.txt`: văn bản OCR. Mở và so sánh với ảnh và file chuẩn.
- `metadata.json`: nguồn ảnh, hash mô hình/mã, cấu hình scan/OCR, cảnh báo và ma trận đổi tọa độ.
- `ocr.json`: Tesseract xuất từ/dòng và điểm từng từ; RapidOCR xuất khung dòng và điểm dòng, `words` rỗng. Tọa độ tính trên ảnh đầu vào OCR. Điểm không phải độ chính xác; không so thẳng điểm giữa hai engine.
- `ocr_input.png`: chỉ xuất khi ảnh nhỏ cần phóng/thêm viền, tạo trực tiếp từ `scan.png` màu; metadata ghi file đọc và ma trận về ảnh nguồn.
- `evaluation.json`: chỉ có khi truyền `--reference`; chứa CER và WER cùng số phép sửa.

Chương trình cũng in CER và WER ra terminal khi có file chuẩn. Chỉ số càng thấp càng tốt: **CER** tính lỗi theo ký tự, **WER** tính theo từ. Các chỉ số là số phép thêm, xóa và thay chia cho số ký tự hoặc từ trong nhãn, nên đôi khi có thể lớn hơn 100%.

Phép so sánh chuẩn hóa Unicode và gộp khoảng trắng, nhưng vẫn phân biệt chữ hoa, chữ thường và dấu câu. Thứ tự đọc sai, nhãn thiếu nội dung hoặc nhãn khác ảnh đều có thể làm chỉ số tăng. Đây là phép so sánh toàn bộ văn bản một ảnh; không so trực tiếp với các chỉ số đánh giá theo vùng FUNSD trong báo cáo.

Tiếng Anh mặc định dùng RapidOCR với --ocr-layout auto. Dùng --ocr-layout form cho biểu mẫu, columns cho nhiều cột, plain để giữ dòng gốc. text.txt là bản đã sắp xếp; text_raw.txt là bản gốc; ocr.json giữ layout.blocks và layout.fields (các cặp nhãn–giá trị ứng viên, cần kiểm tra). Không dựng lại ô bảng hoặc suy đoán checkbox. Muốn đối chứng Tesseract/funsd_eng/PSM 11, thêm --ocr-engine tesseract. Cách phóng ảnh nhỏ tối đa 2 lần, nhắm cạnh dài 1.800 px và viền 12 px giữ nguyên; --no-ocr-prepare để đối chứng.

## 5. Nếu tìm góc sai hoặc không tìm thấy trang

- `no_candidate`: không tìm được bốn góc trang. Chương trình sẽ thử tìm chữ, xoay gần thẳng và cắt vùng chứa chữ trước khi OCR. Nếu cũng không tìm được đủ chữ, chương trình dừng và báo lỗi.
- `content_fallback`: đã cắt theo vùng chữ, không phải khung trang được detector xác minh; có thể thử nắn tứ giác ước lượng theo nội dung. Mở `scan.png` để kiểm tra phần nội dung có bị thiếu; chữ ngoài ảnh hoặc chữ không phát hiện được có thể bị mất. Góc xoay và vùng cắt được lưu trong `metadata.json`.
- `page_crop_text_mismatch`: khung trang ban đầu chỉ có rất ít chữ, trong khi ảnh gốc có nhiều chữ hơn; chương trình thử chuyển sang vùng chữ. Đây là cảnh báo theo kinh nghiệm, không bảo đảm chọn đúng trang.
- `content_frame_broad`: khung vùng chữ chiếm ít nhất 80% ảnh, có thể đã lấy cả nền hoặc chưa tìm đúng phạm vi chữ. Mở `scan.png` và so với ảnh gốc trước khi dùng kết quả OCR.
- `uncertain`: chương trình đã có khung nhưng đưa cảnh báo. Mở `scan.png` kiểm tra; kết quả OCR vẫn có thể sai nếu khung sai.
- Nếu cần chỉnh tay, chạy lệnh sau với đúng đường dẫn ảnh:

```bash
python -X utf8 src/document_scanner/scanner/manual_scan.py --image "data/raw/thu_ocr/anh.jpg"
```

Trong cửa sổ: nhấn `R` để xóa góc gợi ý, bấm bốn góc, nhấn `P` để xem trước; `E` xoay 90 độ và `S` lưu. Terminal sẽ in đường dẫn ảnh sau scan. Sau đó đưa **đường dẫn được in ra** vào lệnh OCR sau, thay phần trong ngoặc kép:

```bash
python -X utf8 src/document_scanner/pipeline.py --input-type scan --image "DUONG_DAN_ANH_SAU_SCAN.png" --reference "data/raw/thu_ocr/nhan.txt"
```

Chọn góc bằng tay là một chế độ riêng. Kết quả này không được tính là kết quả scanner hoàn toàn tự động.

## 6. Kết quả đợt cải thiện OCR tiếng Anh

Trên cùng 30 trang validation FUNSD, PSM 11 không chuẩn bị ảnh có CER 21,04%, WER 48,01%; phóng ảnh nhỏ/thêm viền giảm còn 19,41% và 42,29%. OCR nhận toàn trang; nhãn chỉ dùng gán từ vào vùng sau OCR để chấm, không phải phép chấm thứ tự đọc toàn trang. Từ ngoài vùng nhãn đếm riêng. Hai ảnh chụp cũ chạy toàn pipeline: anh.jpg 0%/0%; anh_test_02.jpg 1,06%/7,69%. Không dùng các mẫu này làm test độc lập mới.

Kết quả có `complete: true` trong `artifacts/ocr/english_layout_20261119/`, `english_resolution_20261119/` và `english_ready_20261119/`. Mẫu benchmark photo của lượt resolution còn thử viền trên ảnh lớn; cấu hình cuối chỉ thêm viền khi phóng ảnh nhỏ, đã kiểm tra lại bằng pipeline thật trong lượt ready.

Scanner đang tạm giữ nguyên; OCR không phục hồi chữ bị scanner cắt mất. Với trang FUNSD hoặc ảnh đã cắt thẳng, dùng `--input-type scan`. Ảnh không nhãn vẫn nhận dạng được, nhưng không có CER/WER. Mẫu cảnh báo điểm thấp cần xem ảnh và chữ thực tế, không tự xóa từ điểm thấp.
