# Báo cáo tiến độ Project 1 Document Scanner

**Sinh viên:** Nguyễn Đức Nguyên — **MSSV:** 202416305
**Đơn vị:** Đại học Bách khoa Hà Nội — **Cập nhật nội dung:** 23/11/2026
**Mục đích:** Chuẩn bị trình bày trong buổi báo cáo tuần tới, dựa trên kết quả hiện có. Ngày báo cáo cụ thể chưa chốt.

## 1 Công việc đã thực hiện

### Hustack

Hoàn thành tiến độ hustack W8 (giữ nội dung người dùng đã cập nhật trong bản Word).

### Project 1 Document Scanner

Em đã cải thiện Canny/Otsu bằng cạnh xám và kênh Lab, sau đó tích hợp DocAligner FastViT-T8 đã huấn luyện sẵn. Qua so sánh cùng dữ liệu, em chọn DocAligner làm detector mặc định.

Khi thiếu khung giấy, scanner chọn vùng chữ chính để cắt dự phòng: scan riêng dùng Tesseract, pipeline dùng RapidOCR. Vùng chọn được nắn nếu đủ bằng chứng, kiểm tra chất lượng và làm rõ; bản màu vẫn được giữ để đối chiếu.

Scanner chạy riêng hoặc nối OCR Anh/Việt. Báo cáo gồm phương pháp, ảnh/TXT thực tế, kết quả và lỗi còn tồn tại.

## 2 Sản phẩm đạt được

| Sản phẩm | Trạng thái hiện tại |
| --- | --- |
| Scanner Canny/Otsu cải tiến | Giữ mã nguồn và kết quả làm đối chứng |
| Detector DocAligner đã huấn luyện sẵn | Là phương pháp mặc định, suy luận ONNX bằng OpenCV |
| Hai lượt detect toàn SmartDoc | Cả hai detect đủ 24.889 ảnh; DocAligner đã chấm test cuối |
| Scan một ảnh và cắt dự phòng | Đã nối chung trong scanner, thử trên hai ảnh viết tay |
| Ảnh minh họa cho báo cáo | 9 hình scanner và 8 hình OCR đặt ngay tại phần phân tích |
| Đầu ra để kiểm tra | Ảnh scan, ảnh màu, vùng chọn và metadata; OCR có văn bản riêng |

Có khung hoặc xuất được ảnh scan chưa đồng nghĩa kết quả đúng. Kiểm thử độc lập trên ảnh mới và ảnh không có giấy còn thiếu.

<!-- PAGEBREAK -->

## 3 Đánh giá và thảo luận kết quả

### 3.1 Dữ liệu và cách đánh giá

SmartDoc có 24.889 ảnh, 30 tài liệu và 5 nền; chia train/validation/test: 17.495/3.192/4.202 ảnh. Các frame cùng tài liệu thuộc một tập. Nhãn chỉ dùng đánh giá sau dự đoán.

IoU là diện tích giao chia diện tích hợp của khung dự đoán và nhãn; ngưỡng đạt ≥ 0,9. Ảnh không có khung tính 0. Test DocAligner đã chấm cuối ngày 19/11, không dùng chỉnh cấu hình; classic test chưa chấm.

| Chỉ số | Canny/Otsu cải tiến | DocAligner FastViT-T8 |
| --- | ---: | ---: |
| Trả được bốn góc toàn dữ liệu | 20.503/24.889 | 24.889/24.889 |
| Train đạt IoU ≥ 0,9 | 13.366/17.495 (76,40%) | 17.493/17.495 (99,99%) |
| Validation đạt IoU ≥ 0,9 | 2.424/3.192 (75,94%) | 3.192/3.192 (100%) |
| Test đạt IoU ≥ 0,9 | Chưa chấm | 4.201/4.202 (99,98%) |
| IoU trung bình validation | 0,7503 | 0,9893 |

Đã chấm 24.889 bộ góc lưu sẵn; test đạt 99,98%, mean IoU 0,9889. Hash nguồn, cấu hình và trọng số được kiểm tra, không chạy lại detector. Kết quả chỉ đánh giá bốn góc, chưa gồm fallback, làm rõ ảnh và OCR; DocAligner không được huấn luyện trên train của dự án.

### 3.2 Scanner truyền thống và các cải tiến

classic.py thu ảnh về cạnh dài tối đa 1.000 px → làm xám/mượt → Canny/Otsu → closing nối khe → lấy contour, bao lồi và xấp xỉ tứ giác.

Contour là đường bao vùng nhị phân, có thể thuộc giấy hoặc vật khác. Tứ giác được chấm theo diện tích, hình học, vị trí và cạnh; điểm này dùng xếp hạng, không phải xác suất đúng.

Bổ sung Canny ngưỡng thấp và cạnh Lab b giúp tìm mép giấy nhạt. Khung yếu bị từ chối; tỷ lệ validation đạt IoU ≥ 0,9 tăng 60,49% → 75,94%, nhưng vẫn còn nhầm vật thể và khung trong trang.

Classic đạt lần lượt 782/797, 747/780, 746/751, 149/515 và 0/349 ảnh validation ở nền 1–5; DocAligner đạt toàn bộ. Nền 4–5 là hạn chế rõ nhất của classic.

Sau cải tiến, số ảnh thiếu khung giảm 6.318 → 4.386. Trong 200 ảnh phân tích ban đầu: 98 đạt, 24 có khung gần đúng, 78 không có ứng viên IoU ≥ 0,5. Chưa thấy khung đạt IoU ≥ 0,9 bị lọc hoặc xếp sai; điểm nghẽn chính là tạo ứng viên trong mẫu này.

<!-- PAGEBREAK -->

Ảnh so sánh: trái Canny/Otsu, phải DocAligner; xanh lá là nhãn, đỏ là dự đoán. Các ca được chọn để minh họa lỗi.

### 3.2.1 Chọn nhầm bìa sách

Classic chọn bìa sách thay tờ giấy, trạng thái uncertain, IoU = 0.

Bìa sách có cạnh rõ nên có thể được chấm cao hơn giấy. Cần xét bằng chứng từng cạnh, không chỉ diện tích.

![Chọn nhầm bìa sách](../artifacts/scanner_dev/comparison/01_wrong_book_corners.jpg)

**Hình 1. Chọn nhầm bìa sách.** **Ảnh:** `background05/patent003/frame_0030.jpeg`. **IoU classic:** 0.0000; **DocAligner:** 0.9920.

### 3.2.2 Giấy có vật thể che và cạnh bị gián đoạn

Classic không có khung được chấp nhận (no_candidate); DocAligner vẫn tìm được trang.

Vật che làm đứt mép giấy và tạo thêm contour. Cần dữ liệu chẩn đoán để biết lỗi ở bước tạo hay lọc ứng viên.

![Giấy có vật thể che và cạnh bị gián đoạn](../artifacts/scanner_dev/comparison/02_occluded_page_corners.jpg)

**Hình 2. Giấy có vật thể che và cạnh bị gián đoạn.** **Ảnh:** `background05/letter001/frame_0001.jpeg`. **IoU classic:** 0.0000; **DocAligner:** 0.9880.

<!-- PAGEBREAK -->

### 3.2.3 Giấy gần màu mặt bàn

Classic không tìm được khung (no_candidate) khi mép giấy gần màu nền.

Tương phản thấp khiến Canny/Otsu khó tách giấy khỏi bàn; kênh màu chỉ cải thiện một phần.

![Giấy gần màu mặt bàn](../artifacts/scanner_dev/comparison/03_paper_similar_to_table_corners.jpg)

**Hình 3. Giấy gần màu mặt bàn.** **Ảnh:** `background04/letter001/frame_0001.jpeg`. **IoU classic:** 0.0000; **DocAligner:** 0.9915.

### 3.2.4 Chọn khung bên trong và mất lề

Classic chọn khung nằm trong trang (uncertain), làm mất lề sau nắn.

Đường kẻ hoặc vùng in rõ hơn mép giấy có thể gây chọn nhầm. Cần xem cả khung và ảnh sau nắn.

![Chọn khung bên trong và mất lề](../artifacts/scanner_dev/comparison/04_inner_frame_lost_margin_corners.jpg)

**Hình 4. Chọn khung bên trong và mất lề.** **Ảnh:** `background04/tax002/frame_0001.jpeg`. **IoU classic:** 0.6416; **DocAligner:** 0.9922.

<!-- PAGEBREAK -->

### 3.2.5 Khung trong trên một nền khác

Trên background02, classic vẫn chọn khung nhỏ hơn trang (uncertain), IoU dưới 0,9.

Cần kiểm tra tiêu đề, chân trang và chữ sát mép để phát hiện crop thiếu nội dung.

![Khung trong trên một nền khác](../artifacts/scanner_dev/comparison/05_inner_frame_background02_corners.jpg)

**Hình 5. Khung trong trên một nền khác.** **Ảnh:** `background02/tax002/frame_0169.jpeg`. **IoU classic:** 0.7587; **DocAligner:** 0.9869.

### 3.2.6 Từ chối khung yếu dù ảnh có giấy

Classic từ chối khung yếu (low_confidence); IoU tính 0 dù ảnh có giấy.

Từ chối giúp giảm khung sai nhưng có thể bỏ sót giấy thật; cần đo cả bỏ sót và nhận nhầm.

Classic từ chối điểm < 5,0; điểm 5,0–<5,75 cảnh báo khung yếu. Scan thử vùng chữ nếu khung không đạt, báo thất bại khi thiếu bằng chứng hoặc ảnh kém chất lượng. Chưa bảo đảm loại hết bìa sách có chữ.

![Từ chối khung yếu dù ảnh có giấy](../artifacts/scanner_dev/comparison/06_weak_frame_rejected_corners.jpg)

**Hình 6. Từ chối khung yếu dù ảnh có giấy.** **Ảnh:** `background01/tax002/frame_0001.jpeg`. **IoU classic:** 0.0000; **DocAligner:** 0.9885.

<!-- PAGEBREAK -->

### 3.3 DocAligner và luồng scan hiện tại

DocAligner FastViT-T8 của DocsaidLab đã huấn luyện sẵn, chạy ONNX bằng OpenCV. Em tích hợp và đánh giá, chưa tự huấn luyện/tinh chỉnh. Chưa xác minh trùng dữ liệu pretrain với SmartDoc, nên chưa kết luận tổng quát hóa độc lập.

Ảnh BGR → resize 256 × 256, chia 255 → mạng xuất 4 heatmap. Adapter loại giá trị < 0,3, dùng Otsu, lấy trọng tâm vùng lớn nhất rồi đổi góc về ảnh gốc để kiểm tra/nắn. Chưa kiểm chứng tương đương số học toàn bộ upstream.

Canny/Otsu tìm ứng viên trực tiếp trong classic. DocAligner không dùng Canny tìm góc; Otsu chỉ giải mã heatmap. Nhánh dự phòng dùng Canny/Hough chỉnh nghiêng và Otsu tạo mặt nạ giấy/nét chữ.

Trái: khung đỏ và góc vàng trên ảnh gốc. Phải: 4 heatmap, vùng nóng có giá trị cao. H1–H4 là kênh mạng; TL/TR/BR/BL là thứ tự góc sau sắp xếp, không mặc định trùng nhau.

![DocAligner và bốn heatmap ví dụ 1](../artifacts/scanner_dev/comparison/docaligner_heatmap_01.jpg)

Hình 7. Có bìa sách cạnh tranh: DocAligner dự đoán khung tờ giấy, IoU = 0,9920; classic chọn nhầm sách, IoU = 0. Ảnh background05/patent003/frame_0030.jpeg.

![DocAligner và bốn heatmap ví dụ 2](../artifacts/scanner_dev/comparison/docaligner_heatmap_02.jpg)

Hình 8. Giấy gần màu bàn: DocAligner dự đoán đủ bốn góc, IoU = 0,9915; classic không trả khung. Ảnh background04/letter001/frame_0001.jpeg.

Heatmap do mạng dự đoán; Otsu và trọng tâm chỉ giải mã góc sau đó. Hai hình đã đối chiếu tọa độ lưu sẵn, không phải phép đánh giá toàn tập mới.

### 3.4 Cắt vùng chữ dự phòng và giữ nội dung chính

anh_thu.png từng mất mục 3 do chỉ giữ cụm chữ lớn nhất. Đã nối các đoạn gần nhau trên nền giấy sáng liên tục, giữ được mục 3 và hai dòng cuối. Đây mới là sửa trên mẫu phát triển, chưa khắc phục toàn bộ lỗi FUNSD.

Luồng chung: ảnh → DocAligner → nắn nếu góc hợp lệ → tìm vùng chữ chính nếu thiếu khung hoặc ảnh nắn không đạt kiểm tra → kiểm tra chất lượng → làm rõ ảnh → lưu kết quả.

content_scan.py chọn vùng chữ lớn có đủ hỗ trợ, gom vùng gần nhau và thêm lề; không bao toàn bộ chữ quanh ảnh. Scan riêng dùng hộp từ Tesseract, pipeline dùng khung dòng RapidOCR. Hai vùng gần bằng nhau được cảnh báo; chưa hiểu ngữ nghĩa trang cần chọn.

Vùng chữ chỉ được nắn thêm khi khung hợp lệ và giữ nội dung; nếu không, giữ crop đã chỉnh nghiêng. Ma trận quy về ảnh gốc để nắn một lần. Đây là khung ước lượng theo nội dung, không phải DocAligner tìm góc thành công; phần ngoài ảnh được đệm trắng.

<!-- PAGEBREAK -->

### 3.5 Kiểm tra chất lượng và làm rõ ảnh

appearance.py kiểm tra kích thước, vùng giấy sáng, lượng nét chữ và độ nét trước tăng cường; có thể từ chối ảnh trắng, tối hoặc quá mờ. Bộ lọc này chưa thay cho kiểm thử ảnh âm độc lập.

Ảnh đạt được bù nền Lab, làm đậm/sắc nhẹ và giữ màu mực; mức sắc 0,45, sigma 0,7 trong configs/scan.json. Cần đối chiếu bản màu để kiểm tra nét mảnh. Chưa xử lý cong trang; chọn hướng đọc được trình bày ở mục 4.1.

anh_viet.jpg được nắn bằng khung DocAligner. anh_2.jpg có điểm khoảng 0,0374, bị từ chối khung và dùng vùng chữ dự phòng để nắn; quan sát thấy nền sáng, chữ đậm và trang thẳng hơn.

![Trước và sau nắn vùng chữ dự phòng](../artifacts/history/scan_report_20261118/comparison.jpg)

**Hình 9. Ảnh viết tay có nhiều tờ giấy.** Trái: kết quả trước bổ sung nắn phối cảnh cho vùng chữ; phải: kết quả sau cải thiện. Đây là mốc ảnh đã lưu; cấu hình hiện tại đã chỉnh nhẹ độ sắc thêm sau mốc này.

anh_2.jpg thiếu một phần trang ngay từ ảnh gốc; kết quả còn đệm trắng và có thể sót giấy phụ. Hai ảnh chưa có nhãn góc/TXT nên chỉ kiểm tra chức năng, chưa có IoU/CER/WER hoặc kết luận tương đương CamScanner.

Không phục hồi được chữ ngoài ảnh, bị che hoặc mất nét. Cần đối chiếu bản màu và bản tăng cường để kiểm tra dấu, nét mảnh.

<!-- PAGEBREAK -->

### 3.6 Bảng tiêu chí đánh giá scanner

Audit ngày 19/11/2026 dùng cấu hình đã chốt, không chỉnh theo kết quả. Đây là tiêu chí nội bộ dự án, không phải chứng nhận công nghiệp.

| Tiêu chí và phép đo | Kết quả đã kiểm tra | Đánh giá và phạm vi |
| --- | --- | --- |
| Đúng khung trang bằng IoU ≥ 0,9 | Test SmartDoc đạt 4.201/4.202 ảnh (99,98%); mean IoU 0,9889 | Đạt trên SmartDoc; chưa xác minh trùng dữ liệu huấn luyện sẵn |
| Sai số vị trí bốn góc | Test: trung bình 2,38 px; trung vị sai số chuẩn hóa 0,098%; P95 0,190% đường chéo ảnh | Đã đo 4.202 ảnh; đối chiếu chu kỳ đỉnh, không đánh giá hướng đọc |
| Giữ nội dung sau cắt/nắn | 8 trang FUNSD: giữ đủ 864/1.583 hộp từ (54,58%); đủ nghĩa là ≥98% diện tích hộp nằm trong ảnh đầu ra | Chưa đạt mục tiêu giữ đầy đủ trang; nhánh dự phòng có thể cắt mất các khối chữ khác |
| Hình học và hướng ảnh | 24.889 khung qua bộ kiểm tra hình học; kiểm thử màu bốn góc, chống lật gương, ma trận xoay và giảm nghiêng đều đạt | Đã kiểm tra hình học và mẫu tổng hợp; chưa đo hướng đọc, cong trang và dấu tiếng Việt trên tập thực tế |
| Từ chối ảnh không phù hợp | 6/6 vùng ảnh không có tờ giấy chính bị từ chối; thêm 2/2 ảnh trắng/tối và 1/1 ảnh mờ tổng hợp bị từ chối | Mẫu nhỏ; 6 vùng âm cùng lấy từ một ảnh train, chưa phải tỷ lệ tổng quát |
| Làm rõ ảnh trước OCR | Hai ảnh tiếng Anh có TXT: ảnh tăng cường CER 0,57%, WER 4,08%; ảnh màu CER 2,76%, WER 7,14% | Có lợi trên hai ảnh cũ; chưa đủ kết luận cho tài liệu mới hoặc tiếng Việt |
| Tốc độ và độ ổn định | 14 ảnh có tài liệu: trung vị 1,095 giây, P95 3,004 giây; toàn lượt 23 mẫu không lỗi xử lý ngoài dự kiến; 51 kiểm thử đạt | Thời gian scan đã làm nóng, 1 luồng OpenCV; không gồm đọc/ghi file hoặc OCR cuối; chưa đo bộ nhớ |

Detector đạt tốt trên SmartDoc nhưng toàn luồng còn crop mất khối chữ. Ảnh được chấp nhận chưa chắc giữ đủ trang; cần sửa và kiểm thử độc lập. Điểm detector SmartDoc giữ nguyên.

<!-- PAGEBREAK -->

### 3.6.1 Cách kiểm tra và bằng chứng bổ sung

Sai số góc: lấy trung bình khoảng cách 4 đỉnh, ghép theo 4 dịch chu kỳ cùng chiều; chia đường chéo ảnh khi chuẩn hóa. Train/val/test: 2,38/2,34/2,38 px. P95 là phân vị 95, không phải cực đại; phép đo không kiểm tra hướng đọc.

Giữ chữ: chọn trước 8 trang FUNSD, chiếu hộp nhãn qua ma trận T sau scan; ảnh bị từ chối tính giữ 0. Cả 8 ảnh được nhận nhưng chỉ giữ đủ 54,58% hộp. Mẫu 82200067_0069 giữ 27/167 hộp do mất các khối ngoài vùng giữa; chưa đo nét mực sau tăng cường.

Ảnh lỗi: artifacts/scanner_dev/scanner_quality_20261119/samples/content_loss_example.jpg. Đỏ là vùng cắt, xanh là hộp nhãn chỉ dùng chấm sau scan. FUNSD ở đây kiểm tra giữ trang khi chưa khai báo đầu vào đã scan sẵn.

Từ chối: 6 ROI âm từ cùng một frame train đều bị từ chối, chưa đại diện tập độc lập. Thêm 2 ảnh trắng/tối và 1 ảnh mờ tổng hợp cũng bị loại. 14/14 ảnh có tài liệu được nhận, nhưng chưa bảo đảm giữ đủ chữ.

Mốc Tesseract 19/11: so sánh anh.jpg và anh_test_02.jpg trên cùng crop, funsd_eng/PSM 11. Chuẩn hóa NFC/khoảng trắng, giữ hoa/thường/dấu câu; cộng lỗi hai ảnh rồi chia tổng ký tự/từ nhãn.

| Đầu vào OCR trên cùng crop | CER | WER |
| --- | ---: | ---: |
| Ảnh màu sau nắn | 2,76% | 7,14% |
| Ảnh xám | 3,85% | 10,88% |
| Ảnh tăng cường hiện tại | 0,57% | 4,08% |

Hai ảnh là mẫu phát triển, không chỉnh lại tham số theo điểm. Bằng chứng ở artifacts/scanner_dev/scanner_quality_20261119/: results.json, summary.json và additional_metrics.json. Dùng sai số góc ghép chu kỳ trong additional_metrics, không dùng chỉ số đỉnh thô ở summary.


<!-- PAGEBREAK -->

## 4 OCR tiếng Anh và tiếng Việt cùng kết quả minh họa

### 4.1 Luồng scan và OCR đang sử dụng

Luồng hiện tại: chọn hướng → DocAligner → nắn hoặc crop vùng chữ → giữ ảnh màu → OCR dòng → gom bố cục → TXT/JSON. DocAligner, RapidOCR và Tesseract tiếng Việt đều dùng trọng số có sẵn, chưa tự huấn luyện/tinh chỉnh trong giai đoạn này.

OCR đọc ảnh màu sau cắt/nắn; ảnh nhỏ phóng tối đa 2x, nhắm cạnh dài 1.800 px và thêm viền 12 px. scan.png tăng cường chỉ để xem. Ba ảnh “In the Evening” bị phân mảnh nhiều hơn khi OCR bản tăng cường; chưa suy rộng cho mọi tài liệu.

![Hình 10. Ảnh chụp tiếng Anh sau scan và trích TXT thực tế. Đoạn văn đã đọc được nhưng vẫn có “qpiet”, “sipter”, “thą w ay”; ảnh rõ bằng mắt chưa đồng nghĩa OCR đúng.](../artifacts/ocr/report_20261123/10_english_input_text.png)

*Hình 10. Ảnh chụp tiếng Anh sau scan và trích TXT thực tế. Đoạn văn đã đọc được nhưng vẫn có “qpiet”, “sipter”, “thą w ay”; ảnh rõ bằng mắt chưa đồng nghĩa OCR đúng.*

| File | Vai trò |
| --- | --- |
| scan_color.png / ocr_input.png | Bản màu đã cắt/nắn / bản chuẩn bị thực sự đưa vào OCR khi cần. |
| scan.png | Bản tăng cường để xem; không phải đầu vào OCR cuối của luồng RapidOCR. |
| text_raw.txt / text.txt | Nội dung trước / sau gom bố cục; giữ nguyên cả từ đọc sai. |
| ocr.json / metadata.json | Khung dòng, cấu trúc bố cục / nguồn ảnh, hướng xoay, mô hình và cảnh báo. |

Ba lần chụp cùng trang đã tự xoay 90° theo chiều kim đồng hồ. Chưa có TXT chuẩn nên chỉ nhận xét trực quan. Hình TXT được dựng từ file thật, giữ cả lỗi đọc.

<!-- PAGEBREAK -->

### 4.2 OCR tiếng Anh và ví dụ biểu mẫu FUNSD

RapidOCR 3.10.0/PP-OCRv6 small được chọn cho tiếng Anh; Tesseract/funsd_eng PSM 11 làm đối chứng. So sánh dùng cùng 30 trang FUNSD validation, đọc toàn trang đã chuẩn bị, không chạy scanner hoặc cắt theo nhãn.

| Bộ đọc trên cùng đầu vào | CER | WER |
| --- | --- | --- |
| RapidOCR — được chọn | 6,80% | 28,65% |
| Tesseract/funsd_eng PSM 11 | 19,41% | 42,29% |

CER/WER = số ký tự/từ thay, thiếu, thừa chia số ký tự/từ nhãn; càng thấp càng tốt. Chấm 1.649 vùng sau suy luận; 88 từ RapidOCR và 559 từ Tesseract ngoài vùng được đếm riêng. Đây là validation phát triển, chưa đo thứ tự đọc hay hiểu form.

![Hình 11. Trích đầu biểu mẫu 0000971160 và khung dòng RapidOCR. Khung chữ dùng đọc nội dung; khác khung bốn góc mép giấy của DocAligner.](../artifacts/ocr/report_20261123/11_form_input.png)

*Hình 11. Trích đầu biểu mẫu 0000971160 và khung dòng RapidOCR. Khung chữ dùng đọc nội dung; khác khung bốn góc mép giấy của DocAligner.*

![Hình 12. Trích file trước/sau gom bố cục: Date và 9/3/92 được ghép cùng hàng; Name/Phone Ext. được giữ gần giá trị.](../artifacts/ocr/report_20261123/12_form_text.png)

*Hình 12. Trích file trước/sau gom bố cục: Date và 9/3/92 được ghép cùng hàng; Name/Phone Ext. được giữ gần giá trị.*

Hình 12 minh họa cách gom hàng đã thử trước đây. **Cập nhật 30/11:** auto hiện chọn cách trình bày theo hình học: trang một cột/chưa rõ giữ gốc; cột đoạn văn rõ đọc theo vùng; form/bảng nghi vấn giữ TXT gốc và lưu vị trí khối. Không dựng lại form hoặc ghép nhãn–giá trị. `layout.blocks` lưu vùng, `layout.document_type` và `decision_reason` ghi loại ước lượng/lý do; `layout.fields` rỗng. Bộ đọc không thay đổi. Đây chưa phải bộ phân loại tài liệu được kiểm định độc lập.

#### Ví dụ thực tế lỗi thứ tự đọc trước xử lý bố cục

Ví dụ dùng ảnh thật data/raw/rdtag_sample/images/5_Magazine6_110_in_ni_y_70.jpg. Ảnh dưới đây đặt đầu vào OCR sau scan cạnh nội dung OCR gốc để thấy lỗi thứ tự đọc khi chưa xử lý bố cục.

![Hình 12a. Ảnh RDTAG 5_Magazine6_110_in_ni_y_70 và trích OCR trước sắp xếp bố cục. Dòng xanh thuộc cột trái, dòng cam thuộc cột phải; thứ tự gốc đọc xen hai cột. Ảnh và TXT từ lượt đã lưu, không chạy lại nhận dạng.](../artifacts/ocr/report_real_layout_20261201/12a_raw_reading_order.jpg)

*Hình 12a. Ảnh RDTAG 5_Magazine6_110_in_ni_y_70 và trích OCR trước sắp xếp bố cục. Dòng xanh thuộc cột trái, dòng cam thuộc cột phải; thứ tự gốc đọc xen hai cột. Ảnh và TXT từ lượt đã lưu, không chạy lại nhận dạng.*

Trong cột trái, câu “While petrol and diesel are expected to remain the” phải nối với “mainstay to meet the fuel demand of the country for at”. Nhưng TXT gốc chèn dòng cột phải “corporate, information systems and” vào giữa, khiến đoạn văn đứt mạch dù nhiều chữ đã đọc được.

Đây là lỗi sắp xếp dòng, khác lỗi nhận dạng ký tự. Hình giữ nguyên cả chữ sai, không sửa tay. Riêng mẫu phát triển này, CER toàn trang của thứ tự gốc là 57,67%, gồm cả ảnh hưởng scanner cũ và nhận dạng; không coi đó là tỷ lệ lỗi riêng bố cục.

Auto hiện chỉ đọc theo vùng khi có bằng chứng cột đoạn văn tách rõ; trang một cột hoặc form/bảng chưa rõ giữ thứ tự OCR gốc và vị trí khối. Cách này chưa bảo đảm đúng mọi tài liệu. text_raw.txt giữ gốc, text.txt theo nhánh đã chọn.

Nguồn TXT đầy đủ: `artifacts/ocr/regions_larger_20261130/rdtag/5_Magazine6_110_in_ni_y_70/raw.txt`; khung dòng thật ở `ocr.json` của lượt `data/processed/rdtag/rdtag_rapidocr_20261122/5_Magazine6_110_in_ni_y_70/20261122_163716_879680/`.

#### Kết quả đối chiếu cách sắp xếp

Đối chiếu auto trên cùng 57 dự đoán phát triển: RDTAG 20 ảnh CER/WER **68,44%/79,97%**, FUNSD 30 trang giữ **6,80%/28,65%** trong vùng nhãn, 6 trang Việt giữ **1,50%/4,77%** và 1 ảnh Anh giữ 7,03%/16,06%. Auto đổi thứ tự ở 2 trang RDTAG có bằng chứng cột rõ, còn lại giữ gốc; không dùng nhãn để chọn từng ảnh. RDTAG gồm 5 scan cũ thất bại, FUNSD chưa chấm thứ tự toàn trang, TXT Việt chưa kiểm chứng độc lập. Các mốc ép chia vùng bên dưới được giữ làm đối chứng. Kết quả `artifacts/ocr/layout_auto_20261130/results.json`, `review.html`; 94 kiểm thử đạt.

Trên cùng 7 dự đoán ngày 3, sáu trang Việt giảm CER/WER từ 4,54%/7,76% ở cách gom cũ xuống **1,56%/4,86%** khi chia vùng; một ảnh Anh giữ 7,03%/16,06%. TXT tham chiếu do trợ lý chép, chưa kiểm chứng độc lập; sáu trang Việt cùng một báo cáo. Đây là đối chiếu thứ tự trên dòng OCR đã lưu, không chạy lại mô hình. Raw Việt 1,50%/4,77% vẫn thấp hơn một chút; chia vùng chưa bảo đảm đúng mọi tài liệu. Lỗi crop cuối Trang2/Trang5 còn tồn tại. Minh chứng: `artifacts/ocr/regions_20261130/evaluation/review.html`, ảnh vùng và TXT trong `pages/` cùng lượt.

Kiểm tra thêm 50 ảnh phát triển tiếng Anh trên cùng dự đoán đã lưu: RDTAG 20 ảnh giảm CER/WER raw **72,52%/84,02% → 67,70%/78,94%** khi chia vùng; FUNSD 30 trang chấm văn bản trong vùng nhãn lại tăng **6,80%/28,65% → 7,52%/29,47%**. RDTAG giữ 5 scan thất bại trong mẫu số và dùng scanner cũ; FUNSD giữ đủ dòng nhưng chưa chấm thứ tự đọc toàn trang. Do đó chưa kết luận chia vùng tốt hơn đồng đều hoặc tổng quát sang tiếng Việt. Chi tiết ba cách và TXT đối chiếu: `artifacts/ocr/regions_larger_20261130/review.html`, số liệu `results.json`.

<!-- PAGEBREAK -->

### 4.3 Kiểm tra giới hạn trên tài liệu khó RDTAG

Đã chạy 20 cặp ảnh–TXT RDTAG từ train gốc để phát triển: 15 xuất kết quả, 5 bị từ chối. Ảnh lỗi tính văn bản rỗng và giữ trong mẫu số; 15/20 không phải độ chính xác.

| Cách đọc trên 20 mẫu | CER toàn trang | WER toàn trang |
| --- | --- | --- |
| RapidOCR trước gom bố cục | 72,52% | 84,02% |
| Tesseract trên đúng đầu vào đó | 82,38% | 96,61% |
| RapidOCR sau gom lại bố cục đã lưu | 69,19% | 80,82% |

Chuẩn hóa NFC/khoảng trắng, diễn giải ký hiệu xuống dòng trong nhãn; giữ hoa/thường/dấu câu. Bố cục chỉ sắp lại dự đoán đã lưu, một số trang kém hơn. Mẫu đã xem, chưa là test độc lập; nhãn có dấu câu bất thường vẫn được giữ khi chấm.

![Hình 13. Book13 và TXT trước gom bố cục: nhiều khối lời thoại bị xen thứ tự, có từ sai. Đây là ví dụ đầu ra thô, không phải TXT sau sắp xếp; bảng phía trên ghi riêng kết quả hai bước.](../artifacts/ocr/report_20261123/13_rdtag_limit.png)

*Hình 13. Book13 và TXT trước gom bố cục: nhiều khối lời thoại bị xen thứ tự, có từ sai. Đây là ví dụ đầu ra thô, không phải TXT sau sắp xếp; bảng phía trên ghi riêng kết quả hai bước.*

Còn lỗi crop, chữ và thứ tự ở trang nhiều cột/tranh/nền màu; bộ lọc giấy sáng có thể từ chối nền đậm. FUNSD đo theo vùng trên ảnh scan sẵn, RDTAG đo toàn trang qua scanner, nên không so hai điểm như cùng phép thử.

<!-- PAGEBREAK -->

### 4.4 Bổ sung bộ đọc tiếng Việt có dấu

Trang1–Trang6 thuộc cùng một báo cáo. Bộ đọc PP-OCRv6 small cục bộ thiếu nhiều chữ Việt như ệ, ị, ộ, ợ, ạ, ế và dấu tổ hợp. Latin v5 đã thử cũng chưa giải quyết; không thêm từ điển khi thiếu trọng số tương ứng.

--lang vie: RapidOCR khoanh dòng → cắt/nắn từ ảnh màu, thêm viền 12 px → Tesseract tessdata_best/vie PSM 7; chỉ dòng rỗng thử PSM 13. Chuẩn hóa NFC, không tự thêm dấu/sửa chữ. Nhánh Anh và DocAligner giữ nguyên.

![Hình 14. Cùng pixel đầu vào Trang1: bộ đọc cũ mất dấu; bộ đọc tiếng Việt đọc được “Họ tên”, “Đỗ Thị Lan Anh”. Từ “thử” vẫn bị đọc thành “thứ”, được giữ nguyên trong hình.](../artifacts/ocr/report_20261123/14_vietnamese_before_after.png)

*Hình 14. Cùng pixel đầu vào Trang1: bộ đọc cũ mất dấu; bộ đọc tiếng Việt đọc được “Họ tên”, “Đỗ Thị Lan Anh”. Từ “thử” vẫn bị đọc thành “thứ”, được giữ nguyên trong hình.*

| Mẫu phát triển | Dòng giữ lại | Dòng còn rỗng sau thử lại |
| --- | --- | --- |
| Trang1 / Trang2 / Trang3 | 38 / 42 / 39 | 0 / 0 / 0 |
| Trang4 / Trang5 / Trang6 | 39 / 42 / 16 | 0 / 0 / 0 |
| Tổng | 216 | 0 |

Sáu ảnh dùng cùng pixel OCR với lượt cũ, đều qua content_fallback; 216 dòng không rỗng chưa có nghĩa đọc đúng toàn bộ. Một trang FUNSD tiếng Anh giữ nguyên TXT; 72 kiểm thử đạt nhưng không thay phép đo độ chính xác.

<!-- PAGEBREAK -->

### 4.5 Đối chiếu trực tiếp ảnh và TXT tiếng Việt

Ví dụ Trang1 tại data/processed/pipeline/20261123_000320_142991/: trái là ảnh OCR, phải trích nguyên text.txt, giữ cả từ sai.

![Hình 15. Trang1 sau cắt/nắn và văn bản OCR thực tế. Dấu và đoạn văn phần lớn đã xuất hiện; các lỗi “thứ việc”, “a›Công” và “nhằm” vẫn cần kiểm tra.](../artifacts/ocr/report_20261123/15_vietnamese_input_text.png)

*Hình 15. Trang1 sau cắt/nắn và văn bản OCR thực tế. Dấu và đoạn văn phần lớn đã xuất hiện; các lỗi “thứ việc”, “a›Công” và “nhằm” vẫn cần kiểm tra.*

| Nội dung cần đọc | Kết quả TXT | Nhận xét |
| --- | --- | --- |
| Họ tên: Đỗ Thị Lan Anh | Họ tên: Đỗ Thị Lan Anh | Đọc đúng cụm có dấu và tên riêng trong mẫu này. |
| Vị trí thử việc | Vị trí thứ việc | Nhầm dấu hỏi thành dấu sắc. |
| tránh dán nhầm sản phẩm | tránh dán nhằm sản phẩm | Đổi dấu làm thay nghĩa; không tự sửa. |
| hàm lượng / thực tế | hàm ống / tức tế | Lỗi gần nét chữ ký đè lên chữ cuối trang. |

Trang1 có text_raw.txt = text.txt; gom bố cục không sửa từ. JSON ghi polygon và backend rapidocr_detection_tesseract_vie. Confidence không phải độ chính xác và không so trực tiếp giữa hai bộ đọc Anh/Việt.

<!-- PAGEBREAK -->

### 4.6 Đánh giá thủ công Trang1 và lỗi mất nội dung

Trang1 được chấm bằng bản chép thủ công của trợ lý, chưa kiểm chứng độc lập. Đây là kết quả sơ bộ một trang; chưa có nhãn chuẩn cho cả sáu trang.

| Phạm vi so sánh | Lỗi ký tự / nhãn | CER | Lỗi từ / nhãn | WER |
| --- | --- | --- | --- | --- |
| Toàn chữ nhìn thấy ở ảnh gốc | 34 / 2.213 | 1,54% | 17 / 496 | 3,43% |
| Chỉ thân bài còn trong ảnh scan | 17 / 2.196 | 0,77% | 13 / 492 | 2,64% |

Chấm chữ nhìn thấy trên trang: NFC, gộp khoảng trắng, giữ dấu/hoa thường/dấu câu, bỏ chấm tròn đầu dòng. Điểm toàn trang tính cả chữ crop mất; điểm thân bài chỉ tách lỗi bộ đọc.

![Hình 16. Ảnh gốc có “BÁO CÁO THỬ VIỆC”; ảnh OCR bắt đầu từ “Họ tên”. Đây là lỗi chọn vùng scan, OCR không thể đọc chữ đã bị cắt bỏ.](../artifacts/ocr/report_20261123/16_crop_and_ink_errors.png)

*Hình 16. Ảnh gốc có “BÁO CÁO THỬ VIỆC”; ảnh OCR bắt đầu từ “Họ tên”. Đây là lỗi chọn vùng scan, OCR không thể đọc chữ đã bị cắt bỏ.*

![Hình 17. Nét ký đè lên chữ cuối trang đi kèm lỗi “hàm ống” và “tức tế” trong TXT. Cần giữ ảnh gốc để kiểm tra khi nội dung quan trọng.](../artifacts/ocr/report_20261123/17_vietnamese_error_detail.png)

*Hình 17. Nét ký đè lên chữ cuối trang đi kèm lỗi “hàm ống” và “tức tế” trong TXT. Cần giữ ảnh gốc để kiểm tra khi nội dung quan trọng.*

Tiếng Việt đã cải thiện trên mẫu này, nhưng cần giữ đủ tiêu đề/khối chữ trước khi chốt. Tham chiếu và số lỗi: artifacts/ocr/vietnamese_20261123_manual/Trang1_reference.txt và evaluation.json.

<!-- PAGEBREAK -->

### 4.7 Các vấn đề còn tồn tại và kế hoạch kiểm chứng

| Ưu tiên | Vấn đề và bằng chứng | Việc cần làm tiếp |
| --- | --- | --- |
| 1 | Crop mất tiêu đề Trang1; audit 8 FUNSD chỉ giữ đủ 864/1.583 hộp từ. | Kiểm tra vùng nội dung so với toàn trang; mở rộng giữ các khối cùng tờ giấy, đo lại trên tập độc lập. |
| 2 | Nhầm dấu và mất nét khi chữ ký đè lên chữ; mới có tham chiếu thủ công một trang. | Rà soát TXT chuẩn cả sáu trang; thêm tài liệu Việt độc lập và chấm CER/WER có dấu. |
| 3 | Bố cục form mới gom theo hình học; nhiều cột/lời thoại còn đảo thứ tự. | Gán thứ tự đọc và cặp trường–giá trị riêng; đo đúng hàng/cột, không chỉ CER theo vùng. |
| 4 | Giấy nền màu và ảnh không có tài liệu chưa kiểm thử đủ. | Thêm ảnh âm độc lập, giấy tối/nhiều giấy/bóng/mờ; đo nhận nhầm và từ chối nhầm. |
| 5 | Chưa đánh giá đầy đủ chữ viết tay, công thức và bảng nhiều dòng. | Tách khỏi cam kết hiện tại; định nghĩa phạm vi demo là văn bản in Anh/Việt. |
| 6 | Số liệu SmartDoc chỉ phản ánh detector trên tập đã xem test; trùng tập pretrain chưa rõ. | Giữ cấu hình đã chốt; không chỉnh theo test cũ. Đánh giá toàn luồng bằng tài liệu mới. |

DocAligner đạt tốt trên SmartDoc; RapidOCR tốt hơn Tesseract trên FUNSD validation; tiếng Việt dùng RapidOCR tìm dòng + Tesseract vie đọc chữ. Toàn luồng đã chạy nhưng còn thiếu nội dung và sai bố cục; số dòng/file hay confidence không phải độ chính xác.

Bằng chứng: artifacts/ocr/funsd_validation_20261122/results.json; rdtag_rapidocr_20261122/results.json; layout_validation_20261122/results.json; vietnamese_20261122/pipeline_results.json. Chỉ dùng lượt complete: true; các tập đã dùng phát triển.

Mô hình: DocsaidLab/DocAligner, RapidAI/RapidOCR, tesseract-ocr/tessdata_best trên GitHub. Hạn chế ký tự mục 4.4 chỉ áp dụng trọng số cục bộ; hash lưu trong JSON từng lượt.

<!-- PAGEBREAK -->

### 4.8 Demo và vị trí kết quả cần mở

Chạy từ gốc dự án, kích hoạt venv. Ảnh scan sẵn thêm --input-type scan. Pipeline tạo thư mục từng lượt; scan riêng cập nhật theo ảnh, thêm --new-run để lưu mốc mới.

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/Trang1.jpg" --lang vie
```

```powershell
python -X utf8 src/document_scanner/pipeline.py --image "data/raw/thu_ocr/anh.jpg" --lang eng
```

| Nội dung trình bày | Thư mục / file cần mở |
| --- | --- |
| Tiếng Việt Trang1 — ảnh và TXT cùng lượt | data/processed/pipeline/20261123_000320_142991/<br>ocr_input.png, scan.png, text.txt, ocr.json |
| Form tiếng Anh trước/sau gom bố cục | data/processed/pipeline/20261122_171500_479711/<br>text_raw.txt, text.txt, ocr.json |
| Ảnh chụp tiếng Anh “In the Evening” | data/processed/pipeline/20261122_171659_754649/<br>ocr_input.png, text.txt |
| Đánh giá thủ công Trang1 | artifacts/ocr/vietnamese_20261123_manual/<br>Trang1_reference.txt, evaluation.json |

| Thành phần cần giải thích | Mã nguồn trong src/document_scanner/ |
| --- | --- |
| Luồng ảnh chụp → scan → OCR | pipeline.py; scanner/scan_image.py |
| Khung giấy / Canny và Otsu đối chứng | scanner/docaligner.py / scanner/classic.py |
| Hướng đọc, vùng dự phòng, tăng cường | scanner/orientation.py; content_scan.py; appearance.py |
| Đầu vào OCR / RapidOCR tiếng Anh | ocr/prepare_image.py / ocr/rapid_reader.py |
| Nhận dạng tiếng Việt từng dòng | ocr/vietnamese.py |
| Gom hàng form và chia cột | ocr/layout.py |

Demo: ảnh gốc → ảnh OCR → text.txt → chỉ một cụm đúng và một lỗi. Với Trang1 cần nêu lỗi mất tiêu đề; mở metadata/ocr.json khi giải thích phương pháp.

<!-- PAGEBREAK -->
