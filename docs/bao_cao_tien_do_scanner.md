# Báo cáo tiến độ Project 1 Document Scanner

Sinh viên: Nguyễn Đức Nguyên — MSSV: 202416305

Cập nhật đến ngày 12/12/2026

## Các vấn đề tuần trước

1. Chưa giải thích rõ thuật toán và mô hình học sâu: cần phân biệt mạng đã huấn luyện sẵn với phần code tiền/hậu xử lý; làm rõ heatmap được đổi thành góc như thế nào.

2. Nhánh tăng tương phản/làm trắng chỉ phục vụ xem ảnh, không phải đầu vào OCR được chọn; chưa có bằng chứng phù hợp để giữ thêm nhánh này.

3. Crop có thể mất tiêu đề, chân trang hoặc dấu sát mép; khung giấy nhìn hợp lý chưa đủ chứng minh giữ được toàn bộ nội dung.

4. OCR có dòng đọc xen giữa các cột, đoạn bị ngắt; tiếng Việt còn nhầm ký tự, dấu và ký hiệu đầu dòng.

5. Báo cáo dài, chưa gắn phương pháp với số liệu và ảnh minh họa. Cần trình bày vấn đề, cách làm, kết quả và hạn chế ngay cạnh nhau.

## 1. Công việc đã thực hiện

### HUSTACK

Hoàn thành tiến độ hustack W8

### Project 1 Document Scanner

Trong đợt này, em tập trung giữ đủ nội dung khi crop, cải thiện OCR tiếng Việt và sửa thứ tự đọc. DocAligner và RapidOCR tiếng Anh là phương án đã chọn từ đợt trước.

| Nội dung | Trước đợt cải tiến | Hiện tại |

| --- | --- | --- |

| Crop | Có thể mất tiêu đề, chân trang | Bảo vệ hộp chữ và ghép khối trên cùng giấy |

| Ảnh đầu vào OCR | Có nhánh tăng cường riêng để xem | Bỏ nhánh đó; dùng ảnh màu sau scan |

| Nhận chữ Việt | Tesseract vie_best gốc | Thử VietOCR; chọn Tesseract LSTM fine-tune |

| Bố cục | Có đọc xen cột, ngắt đoạn | Chia vùng theo khe cột; đọc từng vùng và ghép đoạn |

| Giao diện | Chủ yếu chạy CLI | Có Streamlit local; ưu tiên demo một ảnh |

| Nhiều trang | Chưa hoàn thiện | Còn chậm/lệch luồng; tạm hoãn xử lý |

Phạm vi báo cáo: phương pháp đang dùng, số liệu đã lưu, ví dụ thực tế và giới hạn. Các bản sửa giao diện nhiều trang vừa thử đã được discard, không tính là kết quả hoàn thành.

## 2. Scanner: thuật toán và lựa chọn mô hình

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

| Cùng 8 trang FUNSD phát triển | Trước sửa | Sau sửa |

| --- | --- | --- |

| Hộp từ được giữ đủ | 1.288/1.583 (81,36%) | 1.578/1.583 (99,68%) |

| Hộp chưa được giữ đủ | 295 | 5 |

| 10 ảnh chụp / 3 ROI âm | 10 nhận / 0 nhận nhầm | 10 nhận / 0 nhận nhầm |

![Hình 3. Dòng cuối Trang2: trước sửa bị cắt sát mất phần dưới; sau sửa giữ đủ vùng dòng. Đây là ảnh thật trước/sau, không sửa lại chữ.](../artifacts/scanner_dev/crop_guard_20261208/Trang2_comparison.jpg)

Giữ hộp nghĩa là giữ vùng hình học chứa chữ; không chứng minh OCR nhận đúng ký tự. Mẫu đã dùng để phát triển, có cache; không phải kiểm thử độc lập hoặc phép đo tốc độ. Trường hợp ảnh không đủ tin cậy vẫn cần chỉnh tay.

Bằng chứng: artifacts/scanner_dev/crop_guard_20261208/comparison_spatial.json (complete: true).

## 4. OCR tiếng Anh và ảnh đầu vào đã thống nhất

Luồng đang dùng: ảnh màu sau cắt/nắn → chuẩn bị kích thước/viền nếu cần → RapidOCR tìm dòng và nhận chữ → xử lý bố cục → TXT/JSON. Mô hình PP-OCRv6 small đã có sẵn; dự án không huấn luyện lại nhánh RapidOCR tiếng Anh.

Trước sửa: có thêm bản làm trắng/tăng tương phản để xem, còn OCR dùng bản màu; vì vậy phải duy trì hai nhánh nhưng chưa chứng minh được lợi ích phù hợp với luồng đã chọn.

Đã thay đổi: bỏ nhánh tăng cường riêng, dùng một scan.png màu sau cắt/nắn cho xem và OCR. Chỉ tạo ocr_input.png khi cần phóng/thêm viền. Ví dụ ảnh đã đủ lớn thì OCR đọc từ scan.png; không tự tăng độ đậm của chữ. Chưa có phép đo để kết luận tiết kiệm bao nhiêu giây.

| 30 trang FUNSD validation | CER ↓ | WER ↓ |

| --- | --- | --- |

| Tesseract/funsd_eng, PSM 11 | 19,41% | 42,29% |

| RapidOCR/PP-OCRv6 small | 6,80% | 28,65% |

Chọn RapidOCR vì có lỗi thấp hơn trên cùng đầu vào. Đây là phép đo đã có từ đợt trước, không phải thành tích mới của tuần này. Chấm trong vùng nhãn sau suy luận; không dùng nhãn để crop ảnh đưa vào OCR.

![Hình 4. Ví dụ FUNSD và khung dòng RapidOCR. Khung dòng để đọc chữ khác với bốn góc mép giấy của DocAligner.](../artifacts/ocr/report_20261123/11_form_input.png)

![Hình 5. Trích TXT của ví dụ FUNSD lịch sử. Minh họa đầu ra form, không phải bằng chứng đã xử lý tốt mọi biểu mẫu.](../artifacts/ocr/report_20261123/12_form_text.png)

CER/WER đếm ký tự/từ thay, thiếu, thừa rồi chia số ký tự/từ trong nhãn; càng thấp càng tốt. Điểm confidence của mô hình không thay cho CER/WER và không so trực tiếp giữa hai bộ đọc.

Bằng chứng: artifacts/ocr/funsd_validation_20261122/results.json (complete: true).

## 5. OCR tiếng Việt: so sánh và fine-tune LSTM

Nhánh Việt dùng RapidOCR khoanh dòng, nắn từng polygon dòng trên ảnh màu và thêm viền; Tesseract LSTM đọc dòng bằng PSM 7. PSM 13 chỉ được thử khi dòng rỗng. Chuẩn hóa Unicode NFC; không tự thêm dấu hoặc sửa chính tả theo ngữ cảnh.

| Cùng 6 trang, khung và thứ tự dòng | CER ↓ | WER ↓ |

| --- | --- | --- |

| Tesseract vie_best gốc | 1,50% | 4,77% |

| VietOCR không thêm viền | 1,83% | 5,92% |

| VietOCR thêm viền 12 px | 2,86% | 10,44% |

| Tesseract LSTM fine-tune cục bộ (chọn) | 1,24% | 3,88% |

VietOCR chưa tốt hơn trong phép thử này nên không đưa vào mặc định. Kết luận chỉ áp dụng cấu hình và mẫu đã thử, không khẳng định VietOCR luôn kém hơn Tesseract.

Thay đổi ở bộ nhận chữ: giữ RapidOCR tìm khung dòng và cách nắn dòng màu, nhưng thay trọng số Tesseract vie_best bằng bản LSTM fine-tune cục bộ. PSM 7 vẫn đọc từng dòng; chỉ dùng PSM 13 nếu dòng rỗng. Không đổi bố cục để làm đẹp điểm so bộ đọc.

Fine-tune hoạt động thế nào: tiếp tục cập nhật trọng số mạng LSTM từ mô hình gốc bằng ảnh dòng tổng hợp và chuỗi chữ tương ứng, giữ nguyên bộ ký tự. Pilot dùng 288 dòng train, 72 validation khác câu/font; normal:focus 5:1, learning rate 0,0001, tối đa 200 vòng. Checkpoint chọn theo lỗi train; không train bằng sáu trang thật.

Ví dụ kết quả: trên cùng sáu trang, số lỗi ký tự giảm 162 → 134, tương ứng CER 1,50% → 1,24%. Tuy nhiên “THỬ” vẫn có thể thành “THỦ” như hình bên dưới. Chọn bản fine-tune vì lỗi trung bình thấp hơn trên mẫu đã thử, không phải vì đã sửa hết dấu Việt.

![Hình 6. Ảnh gốc và TXT hiện tại ở phần đầu Trang1: OCR vẫn có THỦ thay THỬ, thứ thay thử. Trích nguyên kết quả, không sửa tay để làm đẹp.](../artifacts/report_update_20261212/figure_06.png)

Sáu trang cùng một tài liệu đã xem, nhãn tham chiếu chưa được rà độc lập; crop cũ được giữ cố định để so bộ đọc. Fine-tune giảm lỗi trung bình nhưng vẫn phát sinh lỗi mới, có trang kém hơn; chưa giải quyết dấu Việt tổng quát.

Bằng chứng: artifacts/ocr/vietocr_20261208/results.json; artifacts/ocr/vie_finetune/vie_focus_pilot_20261208/summary.json, real_results.json và default_promotion.json.

## 6. Bố cục: đọc từng vùng và ghép đoạn

Trước sửa: sắp dòng chủ yếu theo vị trí dọc có thể lấy một dòng cột trái rồi một dòng cột phải. Ví dụ hai cột lần lượt là A1, A2 và B1, B2 có thể bị xuất thành A1 → B1 → A2 → B2, làm đứt nội dung.

Bước 1 – Chia vùng đọc: từ các khung dòng đã OCR, tìm khe khoảng trắng cục bộ kiểu XY-cut để tách cột, kể cả trang có tiêu đề bắc ngang. Dùng độ nghiêng trung vị của polygon để hiệu chỉnh tọa độ sắp dòng; không gộp các dòng chồng nhau theo trục x.

Bước 2 – Đọc hết từng vùng: với ví dụ trên, xuất A1 → A2 rồi mới B1 → B2. Đây là sắp xếp sau nhận dạng; chưa phát hiện/chia vùng trước OCR và không tự sửa chữ nhận sai.

![Sơ đồ thứ tự đọc hai cột: A1, A2 thuộc cột trái; B1, B2 thuộc cột phải. Chỉ đổi thứ tự các hộp đã OCR, không tự sửa chữ.](../artifacts/report_update_20261212/layout_principle.png)

Bước 3 – Ghép dòng thành đoạn: xét khoảng cách, lề và dấu đầu mục đã đọc được; nối bằng dấu cách trong cùng đoạn, giữ đầu mục mới và khoảng cách lớn. Ví dụ Trang2: “Dự trù thường quy…” và dòng tiếp “tồn <tồn tối thiểu…” được nối để nội dung liền mạch, không đổi ký tự.

| Cùng dự đoán OCR đã lưu | CER trước | CER sau |

| --- | --- | --- |

| 6 trang Việt (WER 6,95% → 3,84%) | 4,31% | 1,20% |

| Tạp chí Magazine5_4, hai cột | 69,57% | 16,60% |

| Tạp chí Magazine2_316, hai cột | 71,78% | 6,25% |

| Tạp chí Magazine5_5, hai cột | 67,08% | 26,07% |

![Hình 7. Đối chiếu vùng/cột thực tế sau sửa thứ tự đọc. Chia vùng hiện tại dùng các hộp đã nhận dạng, chưa phải phát hiện vùng trước OCR.](../artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/region_check.jpg)

Kết quả giảm lỗi lớn ở đây chủ yếu do đổi thứ tự dòng, không phải nhận đúng thêm từng ký tự. Không cộng mức giảm này với mức giảm do fine-tune. Ghép khoảng trắng trong đoạn giữ nguyên văn bản chuẩn hóa; dòng xuống trong ảnh minh họa còn phụ thuộc bề rộng hiển thị.

Bằng chứng: artifacts/ocr/regions_paragraphs_20261209/reading_order_fix_20261209/error_audit.json và paragraph_join_check.json (complete: true).

## 8. Giao diện

Luồng sử dụng: tải ảnh → tự cắt → xem/chỉnh bốn góc → xác nhận → OCR → sửa nội dung nếu cần → tải PNG/TXT. Streamlit chạy local, không cần database.

![Ảnh giao diện thực tế](../artifacts/review_ui_20261213/ui_upload_report.png)

Giao diện thật ngày 13/12: tải nhiều ảnh, chọn tiếng Việt hoặc English. Có hỗ trợ tải nhiều ảnh; xử lý nhiều trang vẫn đang kiểm thử.

1. Xem và xác nhận ảnh cắt

Bên trái là ảnh gốc và bốn góc chỉnh tay; bên phải là ảnh sau cắt. Xác nhận chỉ lưu ảnh đang xem. OCR nhận ảnh đã xác nhận, không gọi scanner lần hai.

![Ảnh giao diện thực tế](../artifacts/review_ui_20261213/crop_trang1_saved_comparison.png)

Đối chiếu Trang1: ảnh gốc với khung đã xác nhận và scan.png của cùng lượt. Hình ghép từ tệp thật, không phải ảnh chụp canvas chỉnh góc; không sửa nội dung ảnh scan.

2. Xem nội dung và lỗi hiện tại

![Ảnh giao diện thực tế](../artifacts/review_ui_20261213/ui_ocr_trang1_report.png)

Kết quả thật của Trang1 trên giao diện: thông tin và đầu mục được tách dòng; vẫn còn nhầm THỬ thành THỦ và một số dấu. Ảnh chụp giữ nguyên TXT, chưa sửa tay.

Rà ngày 13/12 trên 19 bộ dự đoán (6 trang Việt, 3 trang hai cột, 10 lượt giao diện): sửa nhận đầu mục a./a)/a,/a› chỉ tách đoạn; giữ nguyên thứ tự, ký tự và mỗi dòng xuất hiện một lần. CER/WER chuẩn hóa không đổi. Đây là kiểm tra lại dự đoán đã lưu, không phải 19 ảnh độc lập hoặc lượt OCR mới.

Sáu trang Việt đã lưu có CER lần lượt 0,54%; 1,41%; 0,83%; 1,44%; 1,84%; 1,09%. Ba trang hai cột vẫn còn CER 16,60%; 6,25%; 26,07%, nhất là quanh ảnh/chú thích. Nhãn chưa được kiểm chứng độc lập; không coi đây là mức chất lượng chung của giao diện.

Riêng Trang2, lượt tự cắt trên giao diện có CER 1,97%, còn lượt cắt tay cũ 1,12%; hai lượt dùng crop khác nhau, cùng model. Chạy lại đúng scan.png qua cùng lời gọi pipeline trả 42 dòng giống hệt bản trên web (30,8 giây; không gồm upload/detect). Khung dòng đầu lấy lẫn nét dòng bên cạnh ở cả hai lượt; cần kiểm tra khung dòng/phép nắn, chưa quy toàn bộ chênh lệch cho một nguyên nhân.

3. Cách lưu trữ hiện tại

Khi tải lên: ảnh gốc đã giải mã, khung cắt và ảnh xem trước được giữ trong RAM của phiên Streamlit. App không tự chép ảnh gốc vào data/raw. Reload/đóng phiên có thể làm mất phần đang chỉnh chưa lưu; không làm mất kết quả đã ghi trên ổ đĩa.

Khi xác nhận: mỗi trang được cấp một thư mục data/processed/app/<thời_gian>_<mã_ngẫu_nhiên>/. scan.png là ảnh màu đã xác nhận; metadata.json lưu tên/hash ảnh gốc, góc, ma trận biến đổi, ngôn ngữ và trạng thái. Đây là lưu tệp cục bộ, không dùng database hay dịch vụ lưu trữ ngoài.

Sau OCR: text_raw.txt giữ chữ trước bố cục; text.txt giữ bản đã ghép đoạn và có thể lưu phần người dùng sửa; ocr.json giữ chữ, polygon dòng, điểm và thông tin model. ocr_input.png chỉ có khi cần phóng/thêm viền. Cắt/xác nhận lại hoặc chạy OCR lại cập nhật các đầu ra do app quản lý trong cùng thư mục, không tạo phiên bản riêng cho mỗi thao tác. Cần tải lại ảnh gốc nếu muốn cắt lại từ lịch sử.

4. Lịch sử kết quả đã lưu

Nút “Kết quả đã lưu” mở mục “Kết quả đã lưu trên máy”. App đọc metadata.json, chỉ liệt kê trang đã xác nhận và còn scan.png; hiển thị tối đa 10 lượt có mã thời gian mới nhất. Chọn theo tên ảnh và mã lượt để xem ảnh/TXT, tải lại PNG/TXT. Nếu OCR chưa hoàn tất thì chỉ có ảnh và thông báo trạng thái; ô TXT lịch sử chỉ để xem.

![Lịch sử kết quả trên máy](../artifacts/review_ui_20261213/ui_history_trang1_report.png)

Lịch sử trên giao diện thật: chọn Trang1, lượt 20261213_090500_1dea0215; ảnh bên trái, TXT bên phải và nút tải TXT. Đây là kết quả đã lưu, không phải một lượt OCR mới.

Lịch sử giúp xem lại sau khi khởi động lại app và phân biệt các lần chạy cùng ảnh. Nó không tự áp dụng model hoặc thuật toán mới vào TXT cũ. Không có cơ chế tự xóa khi vượt 10 lượt: giới hạn 10 chỉ là số lượt hiển thị; dữ liệu cũ vẫn còn trên máy.

5. Vì sao xử lý một trang hoặc nhiều trang còn chậm?

Một trang — có thời gian tính toán thật: scan còn tìm dòng để kiểm tra mất chữ, có thể chạy nhánh crop dự phòng. Mỗi lần gọi RapidOCR hiện tạo tiến trình Python riêng và khởi tạo model trong worker. Với tiếng Việt, Tesseract được gọi tuần tự cho từng dòng; trang nhiều dòng cần nhiều lượt nhận dạng. Đây là hành vi đã xác minh từ code, chưa đo riêng thời gian từng bước.

Nhiều trang — công việc và bộ nhớ tăng: các ảnh gốc/xem trước cùng nằm trong RAM; trang chưa xử lý phải tự cắt khi được mở. Nút OCR nhiều trang chạy lần lượt, nên thời gian chờ cộng dồn theo số trang. Streamlit chạy lại script khi thao tác: đọc/hash tệp tải lên, dựng thumbnail, mã hóa ảnh canvas, đọc lịch sử; khu vực tải ZIP hiện còn tạo lại ZIP khi render. Các bước này có thể làm giao diện nặng thêm, nhưng chưa có phép đo xác định bước tốn nhất.

Chậm xử lý khác với chậm hiển thị: script gọi scan/OCR đồng bộ nên có thể phải chờ trước khi hiện kết quả. Việc bấm lại tên trang tạo lượt chạy lại, không chứng minh detector cắt nhanh hơn. Đã sửa cờ khởi tạo đặt quá sớm và bỏ lượt rerun thừa sau detect; chưa khẳng định đã hết lag. Trong phiên đã kiểm tra, Trang1/Trang2 đều OCR xong và chuyển trang giữ đúng kết quả. Khi chuyển Trang2 sang Trang1 còn quan sát thấy canvas bên trái giữ ảnh trang trước; cần rà riêng việc cập nhật component.

Bằng chứng thời gian: lượt Trang2 trên web ghi đầu vào lúc 09:09:47 và hoàn tất lúc 09:10:11 (khoảng 24 giây theo file). Chạy lại đúng scan.png qua cùng pipeline mất 30,8 giây, trả 42 dòng giống hệt. Hai con số không cùng phép đo và không gồm cùng các bước; chưa dùng để kết luận web chậm hơn terminal. Cần đo riêng tải/giải mã → detect/kiểm tra chữ → OCR → ghi tệp/hiển thị trên cùng ảnh, tách lần đầu và các lần sau.

Hướng xử lý: đo từng bước trước; sau đó thử tái sử dụng worker/model, cache ảnh xem trước/thumbnail và chỉ tạo ZIP khi cần, rồi kiểm tra cách chạy tác vụ dài. Đây là phương án dự kiến, chưa triển khai trong lần cập nhật báo cáo này. 123 kiểm thử hiện đạt không thay thế kiểm thử tải/chuyển nhiều trang trên trình duyệt.

### Việc cần làm tiếp

Ưu tiên rà nhãn và lỗi ký tự trên tài liệu mới; chấm riêng thứ tự đọc ở trang có ảnh/chú thích; kiểm tra crop ngoài tập đã xem. Sau đó mới xử lý tiếp quản lý trạng thái/tác vụ nhiều trang. Chưa mở rộng sang bảng trước khi luồng cơ bản ổn định.

### Các file để mở khi trình bày

Thuật toán: scanner/docaligner.py, scanner/content_scan.py, scanner/geometry.py, ocr/rapid_reader.py, ocr/vietnamese.py, ocr/layout.py (tính từ src/document_scanner/). Giao diện: app.py và ui/workspace.py. Các ảnh đã được đặt ngay sau phần phân tích; đường dẫn bằng chứng dùng tra lại số liệu.

## 7. Kết quả hiện tại và vấn đề còn tồn đọng

### 7.1. Kết quả đạt được tuần này

Scan: giữ DocAligner đã huấn luyện sẵn; bổ sung kiểm tra hộp chữ để bảo vệ tiêu đề/chân trang. Trên 8 trang phát triển, giữ đủ 1.288 → 1.578/1.583 hộp từ (99,68%); còn 5 hộp thiếu. Đây là chỉ số giữ nội dung, không phải độ chính xác OCR.

OCR: giữ RapidOCR cho tiếng Anh; tiếng Việt dùng RapidOCR tìm dòng và Tesseract fine-tune đọc dòng. Trên cùng 6 trang/khung đã thử, CER 1,50% → 1,24%, WER 4,77% → 3,88%; nhãn chưa được kiểm chứng độc lập và vẫn còn lỗi dấu/ký tự.

Bố cục: đọc lần lượt theo vùng/cột, ghép dòng thành đoạn và giữ riêng đầu mục như a›Công việc. Rà 19 bộ dự đoán: bản sửa đầu mục không làm mất/lặp dòng hoặc đổi ký tự; chưa giải quyết hoàn toàn trang có ảnh/chú thích.

Giao diện: đã nối tải ảnh → cắt/chỉnh tay → xác nhận → OCR → tải PNG/TXT; có lịch sử kết quả lưu cục bộ. Đã kiểm tra Trang1/Trang2 và 123 kiểm thử tự động đạt; chưa coi luồng nhiều trang đã ổn định.

### 7.2. Các vấn đề ưu tiên hoàn thiện trong tuần cuối

1. Ổn định giao diện và bộ nhớ: sửa canvas còn giữ ảnh trang trước; bảo đảm ảnh xem trước, ảnh xác nhận và ảnh OCR cùng một trang. Đo từng bước, chỉ tải ảnh đầy đủ của trang đang xem, giữ thumbnail/kết quả cũ và tránh tạo ZIP hoặc nạp model lặp không cần thiết.

2. Giảm lỗi ký tự và khung dòng: kiểm tra dòng bị lấy lẫn nét, cắt sát dấu hoặc lẫn nền; ưu tiên các lỗi THỬ/THỦ, thử/thứ và ký hiệu đầu mục. So trước/sau trên cùng ảnh; không tự xóa ký tự rác hoặc thay từ bằng suy đoán.

![Ví dụ lỗi ký tự còn lại trên Trang1](../artifacts/report_update_20261212/figure_06.png)

3. Hoàn thiện bố cục cơ bản: giữ các ý đầu mục riêng, nối đúng câu/đoạn và tránh xen hai cột; rà vùng ảnh/chú thích. Giữ raw_text và ID dòng để phát hiện thiếu/lặp; chưa mở rộng xử lý bảng phức tạp trong tuần cuối.

4. Kiểm thử và bàn giao: dùng một tập nhỏ Anh/Việt mới, có văn bản chuẩn được rà; kiểm tra ảnh không có tài liệu và các lượt 1/5/10 trang. Ghi CER/WER, thời gian, RAM và lỗi; hoàn thiện README, cài đặt, ảnh demo và danh sách giới hạn còn lại.

### 7.3. Mục tiêu chốt dự án

Ưu tiên luồng cơ bản chạy ổn định, không tráo trang hoặc mất nội dung đã xác nhận; xuất đúng ảnh/TXT và mở lại được lịch sử. Chốt bằng bộ demo tái hiện được và kết quả đo, không đặt mục tiêu nhận dạng đúng tuyệt đối hoặc đổi mô hình khi chưa có bằng chứng tốt hơn.

## Phụ lục. Bảng đầy đủ lỗi ký tự tiếng Việt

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
