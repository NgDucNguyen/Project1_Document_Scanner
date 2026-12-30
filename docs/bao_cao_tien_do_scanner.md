# Báo cáo tiến độ Project 1 Document Scanner

Sinh viên: Nguyễn Đức Nguyên — MSSV: 202416305

Giảng viên hướng dẫn: Nguyễn Thị Oanh

Tuần 16, ngày 29/12/2026

## 1. Kết quả tuần này

**HUSTACK** — Hoàn thành tám tuần thực hành và vận dụng quy hoạch động để tính khoảng cách chỉnh sửa.

**Luồng hệ thống** — Tải ảnh và chọn ngôn ngữ → tìm hướng và khung trang → nắn phối cảnh → bù sáng nếu cần với tiếng Việt → xem và xác nhận ảnh → nhận dạng → xếp vùng và ghép đoạn → kiểm tra ngữ cảnh tiếng Việt → lưu PNG và TXT.

| Bước kiểm tra trên 8 ảnh quét | Lỗi ký tự | Lỗi từ |
|---|---:|---:|
| Chưa dùng Grid và quy tắc sửa số lượng | 227 | 173 |
| Bật Grid | 210 | 159 |
| Thêm quy tắc sửa số lượng | 197 | 146 |
| Chuyển Grid sang ảnh xem trước | 197 | 146 |

Tỷ lệ cuối là **CER 1,33% và WER 4,66%** trên 14.802 ký tự và 3.134 từ. Sáu trang cùng một báo cáo có nhãn tạm. Hai đề thi dùng bản chép do AI tạo. Đây là dữ liệu phát triển, chưa có đánh giá độc lập.

Chỉ đề CSDL vượt ngưỡng Grid (72,30 so với 60). Khi chuyển bước này, ảnh đưa vào OCR và TXT của cả 8 trang trùng với phiên bản cũ. [Trước khi chuyển](../artifacts/ocr/vie_finetune/vie_expanded_20261228/grid_move_before.json) và [sau khi chuyển](../artifacts/ocr/vie_finetune/vie_expanded_20261228/grid_move_after.json).

Mẫu “mua 5+]” chỉ được sửa thành “mua 5+1” nếu cùng trang có ít nhất 3 mẫu hợp lệ, có mẫu kết thúc bằng “+1” và ít nhất 2 mẫu nghi sai ngoài ngoặc vuông. Trang 4 giảm 9 lỗi và Trang 6 giảm 4 lỗi.

| Vấn đề tuần trước | Thay đổi và bằng chứng |
|---|---|
| Mất chữ sát mép khi nắn | Bảo vệ thêm mã dọc. Giữ đủ 1.583 hộp từ trên 8 trang đã xem. |
| Chưa rõ vì sao sai ký tự | Cố định khung dòng để tách tác động của viền, trọng số và thứ tự đọc. Thử 13 cấu hình. |
| OCR lặp và nguy cơ mất tệp | Bỏ lượt đọc chữ thừa ở bước OCR Việt. Dùng thư mục tạm và phục hồi bản đã lưu nếu gặp khóa tệp. |
| Chưa kiểm tra nhiều trang trên web | Thử tải, xác nhận, OCR, chuẩn bị ZIP và mở lịch sử với 5 trang trên Chrome. |

**Cách đo.** CER = (số lần thay + xóa + chèn tối thiểu) / số ký tự trong nhãn. WER tính tương tự trên đơn vị cách nhau bằng khoảng trắng. Chuẩn hóa Unicode NFC và gộp khoảng trắng, giữ hoa/thường, số và dấu câu. Dùng khoảng cách Levenshtein, cộng tổng lỗi rồi chia tổng độ dài nhãn. WER tiếng Việt có thể đếm một từ ghép thành nhiều đơn vị.

## 2. Xác định hướng và bốn góc tài liệu

**Chọn hướng đọc.** Thử 0°, 90°, 180°, 270° trên ảnh có cạnh dài tối đa 1.800 px. Mỗi hướng được cộng số chữ cái trong các hộp ngang có ít nhất hai chữ cái và điểm đọc ≥ 60/100. Gọi hai điểm cao nhất là S₁ và S₂. Chọn hướng thắng khi S₁ ≥ 40 và S₁ ≥ max(1,8 × S₂, S₂ + 25). Thiếu bằng chứng thì giữ hướng ban đầu. Đây là một phần chi phí tự cắt.

Classic: thu nhỏ ảnh để phân tích → làm xám/mượt → Canny hoặc Otsu → nối khe cạnh → tìm contour → xấp xỉ tứ giác → chấm điểm hình học. Contour là đường bao vùng; vật khác có cạnh rõ cũng có thể bị chọn nhầm.

DocAligner FastViT-T8 là mạng học sâu đã huấn luyện sẵn, chạy bằng ONNX/OpenCV. Dự án dùng lại trọng số, không tự train DocAligner.

### Heatmap là gì?

Heatmap là một lưới điểm có vị trí tương ứng với ảnh. Mỗi ô chứa giá trị do mạng dự đoán: giá trị cao nghĩa là vị trí đó được mạng đánh giá phù hợp hơn để đặt một góc. Màu sáng/tối chỉ là cách hiển thị các con số, không phải màu giấy hay bản đồ nhiệt độ.

Mạng đã học đặc trưng từ dữ liệu huấn luyện và xuất bốn heatmap, mỗi kênh phục vụ dự đoán một góc. Vùng sáng thường tập trung gần góc cần tìm; code vẫn phải giải mã vị trí từ vùng đó. Bốn kênh chưa mặc định là TL/TR/BR/BL; code sắp xếp hình học sau khi lấy đủ điểm.

### Từ bốn heatmap đến bốn góc trong code

1. Chuẩn bị ảnh: giữ thứ tự kênh BGR, resize về 256 × 256 và chia giá trị pixel cho 255; đưa vào mạng ONNX để lấy bốn heatmap.

2. Đưa từng heatmap về kích thước ảnh gốc. Bỏ giá trị dưới 0,3, sau đó dùng Otsu tạo mặt nạ hai mức để tách vùng có điểm cao khỏi nền.

3. Tìm contour trên mặt nạ heatmap, chọn vùng có diện tích lớn nhất. Lấy trọng tâm hình học của vùng đó làm một điểm góc: x = m10/m00, y = m01/m00. Đây là tâm vùng được chọn, không đơn giản là lấy pixel sáng nhất.

4. Nếu lấy đủ bốn điểm, sắp thành trên-trái, trên-phải, dưới-phải, dưới-trái và kiểm tra hình học. Nếu thiếu hoặc không hợp lệ thì không trả khung bốn góc; scanner có thể xét vùng chữ dự phòng.

5. Dùng bốn góc hợp lệ lập homography và nắn ảnh về hình chữ nhật. Vì vậy heatmap dự đoán vị trí; homography mới là bước làm thẳng trang.

Mạng học sâu tạo heatmap; ngưỡng, Otsu, contour và trọng tâm là phần giải mã. Contour được tìm trên heatmap đã nhị phân, không phải cạnh giấy trên ảnh gốc. Giá trị cao không bảo đảm đúng tài liệu.

![Hình 1. Trái: bốn góc dự đoán; phải: bốn heatmap đầu ra mạng. Màu sáng biểu diễn giá trị cao, không phải ảnh cạnh Canny.](../artifacts/scanner_dev/comparison/docaligner_heatmap_01.jpg)

Sau kiểm tra hình học, homography ánh xạ tứ giác sang hình chữ nhật để nắn phối cảnh. Canny không tìm góc trong DocAligner; Otsu ở đây chỉ giải mã heatmap.

| Chỉ số SmartDoc | Classic cải tiến | DocAligner |
| --- | --- | --- |
| Validation IoU ≥ 0,9 | 2.424/3.192 (75,94%) | 3.192/3.192 (100%) |
| Test IoU ≥ 0,9 | Chưa chấm | 4.201/4.202 (99,98%) |

![Hình 2. Classic chọn nhầm bìa sách; DocAligner bám tờ giấy. Trái: classic, phải: DocAligner; xanh là nhãn, đỏ là dự đoán.](../artifacts/scanner_dev/comparison/01_wrong_book_corners.jpg)

IoU = diện tích giao/diện tích hợp của hai tứ giác. Đây là kết quả detector đã chốt trước, không phải điểm scan/OCR mới. Chưa xác minh dữ liệu huấn luyện DocAligner có trùng SmartDoc; không dùng test đã mở để chỉnh ngưỡng.

Bằng chứng: docs/results/scanner_comparison.csv; artifacts/scanner_dev/docaligner_final_20261119/.

## 3. Crop: bảo vệ nội dung thay vì chỉ chọn khung lớn

Trước sửa: đã có kiểm tra lượng chữ, nhưng còn nhiều chữ trong ảnh không có nghĩa là giữ đủ mọi dòng. Khối nhỏ như tiêu đề/chân trang và chữ sát mép vẫn có thể bị bỏ sót.

![Sơ đồ crop trước/sau: vùng đỏ là nội dung bị bỏ sót; khung xanh bảo vệ nội dung cần giữ. Đây là minh họa nguyên lý, không phải kết quả đo.](../artifacts/report_update_20261212/crop_principle.png)

Bước 1 – Xác định nội dung cần giữ: lấy khung dòng từ RapidOCR trong pipeline, hoặc khung chữ Tesseract khi scan riêng. Gom các khối gần nhau trên vùng giấy sáng liên thông; giữ thêm tiêu đề/chân trang thuộc trang chính, không gom mọi chữ trên bàn.

Bước 2 – Kiểm tra sau nắn: dùng ma trận T_source_to_scan đổi tọa độ các hộp cần giữ từ ảnh gốc sang ảnh scan. Kiểm tra hộp còn nằm đủ trong khung; nếu thiếu thì xem xét crop vùng chữ dự phòng. Khi nắn lại, bảo vệ các hộp đáng tin của vùng chính.

![Sơ đồ kiểm tra hộp chữ qua T_source_to_scan: hộp dòng cuối nằm ngoài ảnh sau nắn báo hiệu khung đang cắt thiếu. Hình minh họa nguyên lý.](../artifacts/report_update_20261212/crop_transform_principle.png)

Ví dụ Trang2: trước sửa, phần dưới từ “đơn.” ở dòng cuối bị cắt sát mép; sau sửa, vùng dòng được giữ đủ như hình bên dưới. Hệ thống đổi khung cắt để giữ chữ từ ảnh gốc, không vẽ lại chữ bị mất.

Lý do chọn cách này: nới khung cố định có thể lấy thêm nền bàn hoặc giấy bên cạnh. Kiểm tra theo vị trí hộp chữ giúp giữ đúng nội dung thuộc trang chính; vẫn còn trường hợp thất bại.

**Vì sao xoay xong có thể thiếu chữ?** Xoay nguyên ảnh 90° hoán đổi hai kích thước và giữ các pixel. Nếu tứ giác đã bỏ qua chân trang, phép nắn vẫn cho hình chữ nhật thẳng nhưng thiếu dòng cuối. Với mỗi đỉnh hộp chữ, tính (u,v,w) = T × (x,y,1), rồi kiểm tra (u/w,v/w) có nằm trong ảnh đầu ra hay không. T ghép phép xoay và phép nắn từ bốn cặp điểm nguồn – đích.

**Năm hộp thiếu cuối cùng** là mã số in dọc ở lề phải. Dùng black-hat (đóng hình thái trừ ảnh xám) để làm nổi nét tối, nối theo chiều dọc, tìm cụm cao hẹp có ít nhất bốn thành phần giống ký tự và kiểm tra cùng nền giấy. Trên 8 trang FUNSD phát triển, số hộp giữ đủ tăng từ 1.288 lên 1.578 rồi 1.583 trên 1.583. Chỉ số này đo phần ảnh còn trong khung. Cần chấm riêng khả năng đọc mã dọc. Ba vùng âm tính và 10 ảnh có giấy còn quá ít để ước lượng tỷ lệ nhận nhầm ngoài thực tế.

![Năm mã dọc trước và sau xử lý](../artifacts/scanner_dev/crop_guard_20261223/so_sanh_5_ma_doc.png)

![Hình 3. Dòng cuối Trang2: trước sửa bị cắt sát mất phần dưới; sau sửa giữ đủ vùng dòng. Đây là ảnh thật trước/sau, không sửa lại chữ.](../artifacts/scanner_dev/crop_guard_20261208/Trang2_comparison.jpg)

Giữ hộp nghĩa là giữ vùng hình học chứa chữ; không chứng minh OCR nhận đúng ký tự. Mẫu đã dùng để phát triển, có cache; không phải kiểm thử độc lập hoặc phép đo tốc độ. Trường hợp ảnh không đủ tin cậy vẫn cần chỉnh tay.

## 4. OCR tiếng Anh và ảnh đầu vào đã thống nhất

Luồng đang dùng: ảnh màu sau cắt/nắn → chuẩn bị kích thước/viền nếu cần → RapidOCR tìm dòng và nhận chữ → xử lý bố cục → TXT/JSON. Mô hình PP-OCRv6 small đã có sẵn; dự án không huấn luyện lại nhánh RapidOCR tiếng Anh.

Trước sửa: có thêm bản làm trắng/tăng tương phản để xem, còn OCR dùng bản màu; vì vậy phải duy trì hai nhánh nhưng chưa chứng minh được lợi ích phù hợp với luồng đã chọn.

Ảnh tiếng Việt được bù sáng sau khi nắn, trước xác nhận. Grid chia nền thành 12 hàng × 10 cột, lấy phân vị 85 của từng ô. Nếu P95 − P5 ≥ 60 mức xám, tăng sáng vùng tối tối đa 1,8 lần. Ảnh scan.png dùng chung để tải và OCR. Chỉ tạo ocr_input.png khi cần phóng ảnh và thêm viền. Tiếng Anh giữ ảnh màu ban đầu.

| 30 trang FUNSD validation | CER ↓ | WER ↓ |
| --- | --- | --- |
| Tesseract/funsd_eng, PSM 11 | 19,41% | 42,29% |
| RapidOCR/PP-OCRv6 small | 6,80% | 28,65% |

Chọn RapidOCR vì có lỗi thấp hơn trên cùng đầu vào. Đây là phép đo đã có từ đợt trước, không phải thành tích mới của tuần này. Chấm trong vùng nhãn sau suy luận; không dùng nhãn để crop ảnh đưa vào OCR.

![Hình 4. Ví dụ FUNSD và khung dòng RapidOCR. Khung dòng để đọc chữ khác với bốn góc mép giấy của DocAligner.](../artifacts/ocr/report_20261123/11_form_input.png)

![Hình 5. Trích TXT của ví dụ FUNSD lịch sử. Minh họa đầu ra form, không phải bằng chứng đã xử lý tốt mọi biểu mẫu.](../artifacts/ocr/report_20261123/12_form_text.png)

## 5. OCR tiếng Việt: so sánh và fine-tune LSTM

Trên 2.800 ảnh dòng công khai, soát dấu giảm CER từ 1,7273% xuống 1,6875%. Thử sửa chữ cái giảm còn 1,6778% nhưng làm 2 dòng kém đi, chưa áp dụng. Các kết quả bên dưới mô tả từng lần thử trước đây.

Nhánh Việt dùng RapidOCR khoanh dòng, nắn từng polygon dòng trên ảnh màu và thêm viền; Tesseract LSTM đọc dòng bằng PSM 7. PSM 13 chỉ được thử khi dòng rỗng. Chuẩn hóa Unicode NFC; không tự thêm dấu hoặc sửa chính tả theo ngữ cảnh.

| Mốc lịch sử trên 6 trang, khung cũ | CER ↓ | WER ↓ |
| --- | --- | --- |
| Tesseract vie_best gốc | 1,50% | 4,77% |
| VietOCR không thêm viền | 1,83% | 5,92% |
| VietOCR thêm viền 12 px | 2,86% | 10,44% |
| Tesseract LSTM fine-tune cục bộ (chọn) | 1,24% | 3,88% |

VietOCR chưa tốt hơn trong phép thử này nên không đưa vào mặc định. Kết luận chỉ áp dụng cấu hình và mẫu đã thử, không khẳng định VietOCR luôn kém hơn Tesseract.

### 5.1. Tách nguyên nhân trước khi chỉnh mô hình

| Hiện tượng | Phép kiểm tra | Kết luận và cách xử lý |
|---|---|---|
| Mất dòng cuối Trang 5 | Giữ bộ đọc, đổi ảnh scan. Lỗi giảm 45 → 21, đọc lại được “và khuyến mại hàng tháng”. | Ảnh cũ cắt vào dòng cuối. Bảo vệ vùng chữ khi chọn khung trang. |
| Sai dấu Trang 2 | Scan mới + khung mới có 35 lỗi. Chiếu khung cũ lên scan mới còn 18. Scan cũ + khung mới có 34. | Hộp lệch 1–2 px có thể lấy lẫn nét hàng bên cạnh. Khung cũ chỉ dùng chẩn đoán. Mở rộng đồng loạt 20% trên sáu đầu vào cũ làm lỗi tăng 129 → 1.288. |
| Tên trường trên đề nền xám thành chuỗi rác | Cùng lõi dòng, bỏ viền trắng giúp đọc được “ĐẠI HỌC BÁCH KHÔA HÀ NỔI”. | Viền ảnh hưởng mạnh trên ca này. “KHÔA” và “NỔI” vẫn sai. Chưa cô lập được từng lỗi do mờ hay do bộ đọc. |
| Đọc 60 thành 50, 365 thành 165 và 3 thành 1 | Mốc gốc và bản A cùng sai khi giữ nguyên hộp dòng. Các số sai đã xuất hiện trước ghép đoạn. | Cần rà số và phép so sánh với ảnh. Để kiểm tra tác động của độ mờ, chụp lại đúng dòng ở độ nét cao hơn rồi so cùng bộ đọc. |

![Đối chiếu từng trang ở hai lần cắt](../artifacts/ocr/line_crop_audit_20261224/six_pages_comparison.png)

### 5.2. Chọn ngưỡng trên cùng 7 ảnh

Cố định ảnh, khung dòng, trọng số và thứ tự đọc cũ. Thay một tham số mỗi lần, dùng lại dự đoán giống nhau. Tổng cộng 13 cấu hình gồm mốc chung. Chỉ bỏ viền 12 px khi cả trung vị xám của trang và mép dòng đều nhỏ hơn ngưỡng.

| Ngưỡng xám | Lỗi ký tự / từ trên 6 trang | Lỗi ký tự / từ trên đề |
|---|---:|---:|
| 0 hoặc 140 | 115 / 90 | 714 / 260 |
| 160 | 115 / 90 | 266 / 129 |
| **180** | **115 / 90** | **225 / 122** |
| 200 | 120 / 98 | 225 / 122 |
| 220 hoặc 256 | 113 / 104 | 225 / 122 |

Giữ 180 để tránh tăng 14 lỗi từ trên báo cáo. Với dòng chữ hoa có điểm dưới 90, dùng Otsu và thành phần liên thông để ước lượng vùng nét, giữ dấu rời, chuẩn hóa chiều cao vùng về 32 px. Chỉ nhận kết quả đọc lại nếu tăng ít nhất 5 điểm và hai chuỗi sau bỏ dấu tổ hợp vẫn trùng chữ, số, hoa thường và dấu câu.

- Chiều cao 24/32/40 px lần lượt cho 116/115/115 lỗi ký tự trên sáu trang.
- Ngưỡng đọc lại 80/90/95 cho 116/115/115 lỗi. Mức tăng 3/5/8 đều cho 115 lỗi. Đề giữ 225 lỗi trong các lượt này.
- Giữ 32, 90 và 5 khi đồng điểm. Với tiêu đề Trang 1, điểm tăng 82,47 → 92,98 và “THỦ” thành “THỬ”. Điểm nội bộ chỉ hỗ trợ quyết định đọc lại. Chưa xác lập ngưỡng tối ưu cho mọi ảnh.

### 5.3. Học thêm và kiểm tra lỗi mới

Giữ bảng ký tự và bắt đầu từ Tesseract LSTM đang dùng. Với mỗi ảnh dòng, mạng xử lý chuỗi đặc trưng dọc chiều ngang. Khi huấn luyện, bộ huấn luyện so dự đoán chuỗi với nhãn, lan truyền sai số để cập nhật trọng số. Khi OCR trên web, trọng số được giữ cố định.

Dùng hạt giống 20261226 chọn 192 dòng từ hai nguồn đã tải `ademax/ocr_scan_vi_01` và `ademax/ocr_uppercase_vi` gồm 96 dòng thường, 48 dòng có số và 48 dòng hoa. Trộn thêm 48 dòng tổng hợp theo kiểu dữ liệu cũ để giảm nguy cơ quên. Danh sách có 240 dòng, giới hạn 100 lượt trong trainer, chưa duyệt hết danh sách. Sáu trang báo cáo và đề thi chỉ dùng đối chiếu. Giữ tiếng Anh làm đối chứng bố cục vì nhánh nhận dạng dùng trọng số riêng.

Bản A dùng tốc độ học 0,00005. Bản B dùng 0,00002 và viết hoa 4 trong 8 dòng tổng hợp tập trung vào các dấu dễ nhầm. Bản A có chữ hoa thông thường nhưng thiếu chữ hoa ở nhóm này do hai điều kiện chọn mẫu không trùng nhau. B thay đồng thời hai yếu tố nên chỉ kết luận ở cấp cấu hình.

| Cùng 10.797 ký tự và 2.346 đơn vị từ | Đang dùng | A | B |
|---|---:|---:|---:|
| Lỗi ký tự Trang 1 → 6 | 11 / 35 / 16 / 23 / 21 / 9 | 11 / 28 / 14 / 19 / 18 / 10 | 10 / 29 / 14 / 20 / 18 / 10 |
| Tổng lỗi ký tự · CER | 115 · 1,07% | 100 · 0,93% | 101 · 0,94% |
| Tổng lỗi từ · WER | 90 · 3,84% | 81 · 3,45% | 81 · 3,45% |
| Tiêu đề Trang 1 | THỬ | THỦ | THỦ |
| Đề thi, thứ tự cũ · lỗi ký tự / từ | 225 / 122 | 217 / 119 | 217 / 118 |
| Đề thi, thứ tự mới · lỗi ký tự / từ | 175 / 110 | 166 / 107 | 166 / 106 |

**Vì sao chưa thay mô hình?** Với cùng ảnh và hộp, A làm “Vị trí thử việc” thành “Vị trí thứ việc”. Như vậy thay trọng số và phản ứng của bước đọc lại đã làm đổi dự đoán. Khi căn chỉnh theo Levenshtein, A giảm lỗi liên quan chữ số từ 18 xuống 15, nhưng số lỗi thay sai dấu thanh vẫn là 12 và dấu nguyên âm vẫn là 7. Riêng Trang 1, hai nhóm tăng từ 2 lên 3 lỗi mỗi nhóm. Tổng số tốt hơn che khuất lỗi mới ở một trường quan trọng. B cũng chưa khắc phục được tiêu đề.

**Đối chiếu bổ sung.** Trên 24 dòng scan và 24 dòng chữ hoa ngoài danh sách 3.000 dòng huấn luyện cũ, lỗi ký tự của A thay đổi lần lượt 22 → 19 và 30 → 25. Các dòng lấy từ shard train, thiếu mã tài liệu gốc nên chỉ dùng để khảo sát. Sáu trang là cùng một báo cáo đã xem, có tám vị trí nghi lệch nhãn. Nhãn đề thi do AI chép từ ảnh, chưa được duyệt độc lập, còn bất định về dấu câu và toán tử. Chưa có điểm tổng quát hóa trên tài liệu Việt độc lập.

**Chữ viết tay.** Khoanh tay ba cụm “Khái niệm”, “Không gian vector con”, “Tiêu chuẩn kiểm định” trên cùng trang ghi chép. Bộ hiện tại sai 39/50 ký tự, A sai 38/50. Ngay cả khi đã cung cấp khung, bộ đọc chữ in vẫn đọc sai nhiều. Nét mảnh và kiểu viết khác tập huấn luyện là giả thuyết cần kiểm chứng. Cần ảnh dòng có nhãn từ nhiều người viết và tách người viết khi đánh giá. Chưa đủ cơ sở dùng cho ghi chép viết tay.

![Ba vùng viết tay dùng chẩn đoán](../artifacts/ocr/vie_review_20261226/hand_lines.png)

## 6. Bố cục và giao diện

### 6.1. Thứ tự đọc

Thuật toán sau nhận dạng trong [layout.py](../src/document_scanner/ocr/layout.py) làm việc trên hộp dòng. Gọi h là trung vị chiều cao hộp.

1. **Hiệu chỉnh nghiêng.** Lấy trung vị m của độ dốc cạnh trên các hộp đủ dài và ít nghiêng. Dùng y′ = y tâm − m × x tâm để so hàng.
2. **Tìm khe cột.** Thử trung điểm giữa hai mép x liên tiếp. Với dòng cắt qua khe, đưa dòng ngắn hơn 65% bề rộng vùng về phía tâm của nó và phạt phần lấn. Dòng dài được xét như tiêu đề bắc ngang. Mỗi phía cần ít nhất max(2, 15% số dòng). Đếm cặp cách nhau theo y′ dưới h và có khoảng trắng ngang ≥ 0,25h.
3. **Chọn khe.** Gọi L, R là số dòng hai bên, P là số cặp, B là số dòng bắc ngang, I là tổng độ lấn tính theo h và G là trung vị khe ngang. Ưu tiên điểm cao nhất theo 2 × min(L,R) + P − 3B − I + min(G/h,3). Tách đệ quy từng phía, tối đa 12 cấp. Thiếu bằng chứng cột thì xét khe ngang ≥ 0,8h. Các hệ số là quy tắc hình học của dự án.
4. **Sửa đầu trang.** Trước đây nhóm “Họ và tên” nằm lệch trái nên bị đọc trước tên đề bên phải. Ở vùng đầu trang, nếu có khe ngang ≥ 0,5h, mỗi cột trên có ít nhất hai dòng, phần dưới có ít nhất hai dòng nằm giữa tâm hai cột và có dòng chạm vùng khe, đọc hết hai cụm trên trước rồi đến phần dưới.
5. **Ghép đoạn.** Chỉ ghép mảnh không chồng theo x, lệch y′ tối đa 0,3h. Giữ đầu mục, nhãn và tiêu đề ngắn. Ngắt khi khe dọc > 0,9h hoặc đổi lề > 0,75h, có ngoại lệ cho dòng tiếp viết thường và danh sách thụt lề. Nối dòng trong đoạn bằng dấu cách.

**Đề thi.** Thứ tự ID đầu trang đổi từ `0,2,6,7,1,3,4,5,8` sang `0,2,1,3,4,5,6,7,8`. Giữ nguyên chữ, CER giảm 14,50% → 11,28%, WER giảm 40,00% → 36,07% vì thứ tự gần nhãn hơn. Bản thử ban đầu đổi cả hai biểu mẫu FUNSD. Sau khi giới hạn quy tắc ở đầu trang, đối chiếu 158 kết quả đã lưu và ba ví dụ tạp chí hai cột cho TXT trùng bản cũ, mỗi ID xuất hiện một lần. Kiểm tra này phát hiện thay đổi ngoài ý muốn, chưa chấm được mọi bảng và chú thích.

![Hình 7. Đối chiếu vùng/cột thực tế sau sửa thứ tự đọc. Chia vùng hiện tại dùng các hộp đã nhận dạng, chưa phải phát hiện vùng trước OCR.](../artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/region_check.jpg)

### 6.2. Giao diện, lưu trữ và thời gian

Streamlit nhận ảnh → tự tìm khung → người dùng chỉnh góc, xoay và xác nhận → OCR trên ảnh đã duyệt → sửa hoặc tải TXT, PNG. Các hình giao diện dưới đây được chụp ngày 13/12.

![Khung cắt và ảnh đã xác nhận](../artifacts/review_ui_20261213/crop_trang1_saved_comparison.png)

Ảnh đang chỉnh nằm trong RAM. Chỉ trang đang xem giữ mảng pixel đầy đủ. Trang ẩn giữ ảnh nguồn nén, thumbnail và bản xem trước PNG khi đã cắt. Khi xác nhận, ứng dụng lưu vào `data/processed/app/<mã lượt>/`. File `scan.png` chứa ảnh đã duyệt, `metadata.json` lưu góc và trạng thái, `ocr.json` lưu dòng và tọa độ, `text_raw.txt` giữ thứ tự thô, `text.txt` chứa bản đã ghép hoặc người dùng đã sửa.

**Lỗi khóa tệp.** Trước đây, nếu cập nhật metadata thất bại sau OCR, nhánh xử lý lỗi xóa cả TXT vừa tạo. Nay ghi vào thư mục tạm cùng ổ, thử lại khi Windows khóa tệp, chuyển metadata sau cùng. Nếu gặp lỗi khi chuyển, phục hồi bản cũ và giữ bộ OCR mới trong thư mục `.ocr-…` để kiểm tra. Đã mô phỏng khóa metadata khi nhận dạng lại sau chỉnh tay. Chưa kiểm tra mất điện giữa các lần chuyển tệp.

![Lịch sử lưu trên máy](../artifacts/review_ui_20261213/ui_history_trang1_report.png)

Lịch sử chỉ đọc khi mở, hiện tối đa 10 lượt gần đây, dùng lại kết quả trên ổ đĩa. Dữ liệu cũ vẫn chiếm dung lượng đĩa. ZIP chỉ tạo khi yêu cầu. Worker RapidOCR chạy tuần tự và tự đóng sau 300 giây rảnh. Tesseract vẫn khởi chạy theo dòng.

**Thử trên Chrome với Trang 1–5.** Tự tìm khung và xác nhận 5/5 trang, chạy OCR, chuẩn bị ZIP và mở lịch sử trong 287 giây. Thời gian tìm khung từng trang 34,7–47,9 giây, OCR 14,9–18,7 giây. Đỉnh bộ nhớ thường trú riêng của Streamlit là 275,2 MiB và worker là 674,1 MiB. Hai đỉnh có thể xảy ra khác lúc, chưa tính Chrome và tiến trình Tesseract. Lượt này dùng thư mục riêng, thực hiện trước tối ưu cuối, chưa đo kéo góc hoặc 10 trang trên trình duyệt.

**Giảm thao tác đọc trùng.** Khi OCR Việt trên ảnh đã xác nhận, chỉ chạy bộ phát hiện dòng của RapidOCR rồi chuyển sang Tesseract. Bước tìm hướng trước cắt vẫn cần chữ. Đo riêng RapidOCR trên 6 ảnh sau lần khởi động đầu, tổng thời gian giảm 41,33 → 14,36 giây. Chạy lại worker thật trên cả 7 ảnh cho 253 khung và chuỗi từng dòng trùng mốc cũ. Sau đó đọc tiếng Anh vẫn trả chữ. Đây là thời gian của một công đoạn, chưa đo lại toàn bộ 5 trang sau tối ưu.

## 7. Kết luận và việc cần kiểm tra tiếp

1. **Giữ Tesseract đã tinh chỉnh.** Bản học thêm giảm lỗi trên ảnh dòng nhưng tăng lỗi từ trên hai đề thi. Ưu tiên kiểm tra đề tối, chữ nhỏ và số đầu mục.
2. **Dùng bố cục mới cho phần đầu trang.** Vẫn cần kiểm tra các trang nhiều cột có ảnh và chú thích. Chữ viết tay hiện chỉ ở mức thử nghiệm.
3. **Ưu tiên tốc độ tự cắt.** Đo riêng bốn lượt tìm hướng rồi so với phương án giảm kích thước ảnh phân tích. Giữ điều kiện bảo toàn khung và nội dung. Chưa có cơ sở quy toàn bộ độ trễ cho RAM.

### Bằng chứng và cách chạy lại

157 kiểm thử tự động đạt. Chưa đo lại thời gian thao tác nhiều trang trên trình duyệt sau khi chuyển Grid.

Từ thư mục gốc với venv, Tesseract có công cụ huấn luyện, PyArrow, dữ liệu và bộ LSTMF cục bộ. Dùng tên lượt mới cho mỗi lần thử.

```powershell
python -X utf8 src/document_scanner/ocr/finetune_vietnamese.py --run-name doi_chieu_a --stage replay
python -X utf8 src/document_scanner/ocr/finetune_vietnamese.py --run-name doi_chieu_b --stage replay-gentle
python -X utf8 src/document_scanner/ocr/finetune_vietnamese.py --run-name doi_chieu_a --stage thresholds
python -X utf8 src/document_scanner/ocr/finetune_vietnamese.py --run-name doi_chieu_a --stage audit
python -X utf8 -m unittest discover -s tests
```

- [Kết quả thử ngưỡng](../artifacts/ocr/vie_review_20261226/thresholds.json) · [Mô hình A](../artifacts/ocr/vie_review_20261226/model_scores.json) · [Mô hình B](../artifacts/ocr/vie_gentle_20261226/model_scores.json) · [Căn chỉnh lỗi](../artifacts/ocr/vie_review_20261226/audit.json).
- [Đối chiếu bố cục](../artifacts/ocr/vie_review_20261226/layout_final.json) · [Đề thi sau xếp dòng, trọng số hiện tại](../artifacts/ocr/vie_review_20261226/de_thi_baseline.txt) · [Kiểm tra worker](../artifacts/ocr/vie_review_20261226/runtime_final.json).
- [Giao diện 5 trang](../artifacts/ocr/vie_review_20261226/ui_browser.json) · [Bộ nhớ](../artifacts/ocr/vie_review_20261226/ui_process_memory.json). Ảnh và dữ liệu thực nghiệm nằm trên máy dự án.

## Phụ lục lịch sử ngày 09/12 · Lỗi ký tự trước các thay đổi mới

Phạm vi: 6 trang tiếng Việt, dự đoán đã lưu của Tesseract fine-tune; so với văn bản chuẩn chưa kiểm chứng độc lập. Đây là thống kê OCR thô trước xử lý bố cục, chưa gồm các lượt giao diện mới nhất; không phải lượt OCR hoặc tập test mới.

Tổng cộng 97 nhóm lỗi, 134 lần: 89 thay sai, 25 thiếu và 20 thừa. Giữ đủ chữ, dấu, số, dấu câu và khoảng trắng; không chỉ liệt kê các lỗi xuất hiện nhiều nhất.

Quy ước: “(rỗng)” là không có ký tự; “(dấu cách)” là một khoảng trắng. Thiếu: có trong nhãn nhưng OCR bỏ sót; thừa: OCR chèn thêm. Một lần căn chỉnh không nhất thiết chỉ phản ánh lỗi bộ đọc: crop/thứ tự cũng có thể ảnh hưởng.

| STT | Ký tự chuẩn | OCR đọc ra | Loại lỗi | Số lần |
| ---: | --- | --- | --- | ---: |
| 1 | “1” | “]” | Thay sai | 13 |
| 2 | (rỗng) | (dấu cách) | Thừa | 6 |
| 3 | “,” | “.” | Thay sai | 4 |
| 4 | “–” | “-” | Thay sai | 3 |
| 5 | “,” | (rỗng) | Thiếu | 3 |
| 6 | “.” | (rỗng) | Thiếu | 3 |
| 7 | “+” | “1” | Thay sai | 3 |
| 8 | (dấu cách) | (rỗng) | Thiếu | 2 |
| 9 | “→” | “—” | Thay sai | 2 |
| 10 | “h” | (rỗng) | Thiếu | 2 |
| 11 | (rỗng) | “]” | Thừa | 2 |
| 12 | (rỗng) | “°” | Thừa | 2 |
| 13 | “đ” | “d” | Thay sai | 2 |
| 14 | “c” | (rỗng) | Thiếu | 2 |
| 15 | “à” | “ằ” | Thay sai | 2 |
| 16 | “B” | (rỗng) | Thiếu | 2 |
| 17 | “ã” | “à” | Thay sai | 1 |
| 18 | (rỗng) | “l” | Thừa | 1 |
| 19 | “ị” | “ỉ” | Thay sai | 1 |
| 20 | “h” | “/” | Thay sai | 1 |
| 21 | “í” | “f” | Thay sai | 1 |
| 22 | “k” | (rỗng) | Thiếu | 1 |
| 23 | “u” | (rỗng) | Thiếu | 1 |
| 24 | “à” | (rỗng) | Thiếu | 1 |
| 25 | “1” | (dấu cách) | Thay sai | 1 |
| 26 | “v” | (rỗng) | Thiếu | 1 |
| 27 | “v” | “y” | Thay sai | 1 |
| 28 | “ể” | “ê” | Thay sai | 1 |
| 29 | “ắ” | “á” | Thay sai | 1 |
| 30 | “ấ” | “ẩ” | Thay sai | 1 |
| 31 | “ể” | “ế” | Thay sai | 1 |
| 32 | (rỗng) | “r” | Thừa | 1 |
| 33 | (rỗng) | “ị” | Thừa | 1 |
| 34 | (rỗng) | “t” | Thừa | 1 |
| 35 | (rỗng) | “i” | Thừa | 1 |
| 36 | “t” | “i” | Thay sai | 1 |
| 37 | “t” | “H” | Thay sai | 1 |
| 38 | “h” | “H” | Thay sai | 1 |
| 39 | (dấu cách) | “O” | Thay sai | 1 |
| 40 | “n” | “A” | Thay sai | 1 |
| 41 | “g” | “R” | Thay sai | 1 |
| 42 | “I” | “L” | Thay sai | 1 |
| 43 | “e” | “c” | Thay sai | 1 |
| 44 | “o” | “ô” | Thay sai | 1 |
| 45 | “á” | “A” | Thay sai | 1 |
| 46 | “g” | “H” | Thay sai | 1 |
| 47 | (dấu cách) | “E” | Thay sai | 1 |
| 48 | “m” | “Z” | Thay sai | 1 |
| 49 | “n” | “Z” | Thay sai | 1 |
| 50 | “y” | (rỗng) | Thiếu | 1 |
| 51 | “ế” | “Z” | Thay sai | 1 |
| 52 | “h” | “ữ” | Thay sai | 1 |
| 53 | “à” | “ã” | Thay sai | 1 |
| 54 | (dấu cách) | “ã” | Thay sai | 1 |
| 55 | “ạ” | “Z” | Thay sai | 1 |
| 56 | “i” | “Z” | Thay sai | 1 |
| 57 | “ị” | “i” | Thay sai | 1 |
| 58 | “-” | “.” | Thay sai | 1 |
| 59 | “ợ” | “ọ” | Thay sai | 1 |
| 60 | “-” | “ˆ” | Thay sai | 1 |
| 61 | “ự” | “ữ” | Thay sai | 1 |
| 62 | (rỗng) | “,” | Thừa | 1 |
| 63 | “c” | “n” | Thay sai | 1 |
| 64 | “u” | “ù” | Thay sai | 1 |
| 65 | “ố” | “ậ” | Thay sai | 1 |
| 66 | “o” | (rỗng) | Thiếu | 1 |
| 67 | “,” | “ô” | Thay sai | 1 |
| 68 | “ầ” | “ằ” | Thay sai | 1 |
| 69 | “-” | (rỗng) | Thiếu | 1 |
| 70 | “,” | “›” | Thay sai | 1 |
| 71 | “Ử” | “Ủ” | Thay sai | 1 |
| 72 | “ử” | “ứ” | Thay sai | 1 |
| 73 | “t” | (rỗng) | Thiếu | 1 |
| 74 | “h” | “#” | Thay sai | 1 |
| 75 | “ợ” | “ố” | Thay sai | 1 |
| 76 | “l” | (rỗng) | Thiếu | 1 |
| 77 | “ư” | “t” | Thay sai | 1 |
| 78 | “*” | ““” | Thay sai | 1 |
| 79 | “a” | (rỗng) | Thiếu | 1 |
| 80 | (rỗng) | “»” | Thừa | 1 |
| 81 | “-” | “=” | Thay sai | 1 |
| 82 | “v” | “V” | Thay sai | 1 |
| 83 | “ẵ” | “ă” | Thay sai | 1 |
| 84 | “r” | (rỗng) | Thiếu | 1 |
| 85 | “ù” | “ừ” | Thay sai | 1 |
| 86 | (rỗng) | “-” | Thừa | 1 |
| 87 | (rỗng) | “_” | Thừa | 1 |
| 88 | “ả” | “ầ” | Thay sai | 1 |
| 89 | (rỗng) | “®” | Thừa | 1 |
| 90 | “.” | “K” | Thay sai | 1 |
| 91 | “ầ” | “â” | Thay sai | 1 |
| 92 | “u” | “n” | Thay sai | 1 |
| 93 | “h” | “b” | Thay sai | 1 |
| 94 | “í” | “i” | Thay sai | 1 |
| 95 | “ơ” | “a” | Thay sai | 1 |
| 96 | “6” | “ố” | Thay sai | 1 |
| 97 | “B” | “Đ” | Thay sai | 1 |

Tổng số lần: **134**. Nguồn: `artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/error_audit.json`.
