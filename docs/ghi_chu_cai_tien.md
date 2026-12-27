# Ghi chú cải tiến dự án

Ngày bắt đầu: 23/12/2026. File ghi lại vấn đề, cách giải thích và việc cần kiểm chứng; bổ sung tiếp khi xử lý từng phần.

## 1. Làm rõ lỗi mất tiêu đề/chân trang sau xoay và cắt

### Giải thích bằng một ví dụ

Một trang có ba phần: **tiêu đề – thân bài – chân trang**.

1. Ảnh chụp nằm ngang vẫn chứa đủ ba phần.
2. Xoay ảnh 90° cho đúng hướng đọc vẫn giữ đủ ba phần, giống như xoay tờ giấy trên bàn.
3. Sau đó chương trình chọn một khung để cắt. Nếu khung chỉ bao thân bài, tiêu đề và chân trang nằm ngoài khung sẽ bị bỏ khỏi ảnh kết quả.

**Vì vậy cần phân biệt: “mất chữ sau khi chạy luồng xoay/cắt” chưa có nghĩa là “phép xoay làm mất chữ”. Trong ví dụ này, bước gây mất nội dung là chọn khung cắt quá hẹp.**

![Sơ đồ phân biệt xoay và cắt](../artifacts/history/ocr/paragraph_join_example_20261215/xoay_va_cat_mat_noi_dung.png)

*Sơ đồ nguyên lý, không phải kết quả thực nghiệm. Ảnh nằm cục bộ trong artifacts.*

### Khung cắt quá hẹp xuất hiện ở đâu?

- **Nhánh bốn góc DocAligner:** nếu góc dự đoán nằm vào trong tờ giấy, phép nắn phối cảnh chỉ đưa phần bên trong tứ giác đó sang ảnh đầu ra. Chữ ngoài tứ giác không được giữ trong ảnh scan.
- **Nhánh vùng chữ dự phòng:** chương trình tìm các cụm chữ và chọn vùng chính. Thân bài có nhiều dòng gần nhau; tiêu đề/chân trang thường ít chữ và cách xa thân bài. Nếu chưa ghép được những cụm này vào vùng chính, khung cắt có thể chỉ bao thân bài.

Đây là hai khả năng cần kiểm tra, chưa phải kết luận nguyên nhân của mọi ảnh lỗi. Việc xoay đầu vào còn có thể làm kết quả detector thay đổi; nếu xảy ra, cần đối chiếu các khung dự đoán trước khi quy lỗi cho phép xoay.

### Code hiện tại xử lý việc xoay như thế nào?

- Xoay 90° dùng `np.rot90`, giữ toàn bộ pixel và đổi chiều rộng/chiều cao tương ứng.
- Chỉnh nghiêng góc nhỏ ở nhánh dự phòng tính kích thước ảnh đầu ra lớn hơn trước khi `warpAffine`, tránh dùng khung cũ làm cắt mất các góc ảnh.
- Sau xoay, bước chọn vùng và cắt vẫn cần kiểm tra riêng. Giữ đủ ảnh sau xoay chưa bảo đảm khung cắt sau đó giữ đủ nội dung.

### Bản sửa crop đã bổ sung gì?

Trước đây kiểm tra số lượng ký tự vẫn có thể bỏ lọt lỗi: thân bài chứa nhiều chữ nên dù mất một tiêu đề ngắn, tổng số chữ còn lại vẫn tương đối lớn.

Hiện tại có thêm kiểm tra **vị trí hộp chữ vùng chính**:

1. Tìm những hộp chữ đáng tin cần giữ trên ảnh nguồn, gồm các cụm tiêu đề/chân trang ghép được với trang chính.
2. Dùng ma trận `T_source_to_scan` đổi vị trí các hộp sang hệ tọa độ ảnh scan. Bước này tính vị trí; không vẽ lại hay phục hồi chữ đã mất.
3. Kiểm tra hộp có nằm đủ trong giới hạn ảnh đầu ra không. Hộp nằm ngoài hoặc bị cắt thiếu là dấu hiệu khung cần xem xét lại.
4. Nếu phát hiện vấn đề, thử khung vùng chữ dự phòng; khi nắn vùng này tiếp tục bảo vệ các hộp đáng tin.

Ví dụ: tìm được hộp tiêu đề ở ảnh nguồn, nhưng sau biến đổi hộp nằm phía trên mép ảnh scan. Điều đó cho biết khung đang bỏ tiêu đề, dù phần thân bài vẫn đọc được nhiều chữ.

**Giới hạn:** nếu bộ tìm chữ đã bỏ sót tiêu đề ngay ở ảnh nguồn, hoặc ghép nhầm vùng chính, bước kiểm tra này vẫn có thể bỏ lọt lỗi. Không ép giữ mọi chữ trên bàn vì có thể lấy cả giấy bên cạnh.

### Khi giáo viên hỏi, trình bày ngắn như sau

> “Phép xoay 90 độ hiện tại vẫn giữ toàn bộ ảnh. Nội dung có thể mất ở bước chọn khung và cắt sau đó: khung bốn góc nằm vào trong trang, hoặc vùng chữ chính chưa gom được tiêu đề và chân trang ở xa thân bài. Em bổ sung kiểm tra vị trí các hộp chữ sau biến đổi để phát hiện khung cắt thiếu. Với từng ảnh lỗi, em cần xem ảnh sau xoay và khung cắt để xác định đúng bước gây mất chữ.”

### Việc cần kiểm chứng tiếp — chưa thực hiện trong lượt ghi chú này

- Dùng cùng một ảnh ở bốn hướng 0°, 90°, 180°, 270°.
- Lưu ảnh sau xoay, khung được chọn và ảnh sau cắt; đánh dấu tiêu đề/dòng cuối để đối chiếu.
- Xác định nội dung mất trước khi cắt, nằm ngoài khung, hay đã có trong ảnh scan nhưng OCR không đọc được.
- Nếu cần sửa tiếp, chỉ thay bước đã xác định gây lỗi rồi so sánh lại trên cùng ảnh.

### Mở code để giải thích

- [orientation.py](../src/document_scanner/scanner/orientation.py): xoay 90° và chọn hướng đọc.
- [geometry.py](../src/document_scanner/scanner/geometry.py): `build_scan`, nắn phần trong tứ giác sang ảnh đầu ra.
- [content_scan.py](../src/document_scanner/scanner/content_scan.py): `select_content_region`, `join_same_paper_blocks`, `page_crop_seems_wrong`, `crop_content`, `refine_content_perspective`.
- [scan_image.py](../src/document_scanner/scanner/scan_image.py): nối các bước, kiểm tra khung và xem xét nhánh dự phòng.

## 2. Xử lý năm hộp còn thiếu trong mốc crop — 23/12/2026

### Nguyên nhân xác định được

Năm hộp còn thiếu trong mốc 1.578/1.583 đều là **mã số in dọc ở lề phải của năm trang FUNSD**. Không phải năm tiêu đề/chân trang bị mất. Bộ tìm chữ không cung cấp đủ hộp cho các mã dọc này; vùng cắt theo thân bài bỏ chúng ở ngoài hoặc cắt mất một phần.

### Phương pháp sửa

- Dùng nét ảnh black-hat đã có, nối các nét theo chiều dọc bằng dilation.
- Chỉ giữ cụm có ít nhất bốn thành phần giống ký tự, kích thước tương đối đồng đều và hình dạng dài theo chiều dọc. Một đường kẻ liền không đủ điều kiện.
- Cụm phải ở sát lề vùng chính và trên cùng vùng giấy sáng liên thông. Kiểm tra liên thông dùng phép close nhỏ để tránh lấp khe bàn tối hẹp giữa hai tờ giấy.
- Mở rộng khung để giữ cụm này; bảo vệ cả khi kiểm tra khung DocAligner và nắn lại vùng dự phòng. Không thêm nội dung vào TXT, không dùng mã số hay tọa độ nhãn để chọn khung.

Hàm mới: `marginal_text_regions` trong `scanner/content_scan.py`. Thông tin vùng được lưu ở `region_selection.protected_marginal_regions` để truy vết.

### Kết quả giữ hộp trên cùng tám trang đã xem

**1.578/1.583 → 1.583/1.583 hộp có ít nhất 98% diện tích nằm trong ảnh scan.** Năm hộp trước đây thiếu đều đã nằm đủ trong ảnh đầu ra.

Hai lượt đối chiếu đủ 21 mẫu đều hoàn tất: 10/10 ảnh chụp vẫn được chấp nhận, 3/3 ROI âm vẫn bị từ chối. 125 kiểm thử tự động đạt, gồm kiểm tra cụm chữ bên kia khe tối không được ghép và đường kẻ dọc không bị coi là chữ. Các ROI âm là mẫu phụ thuộc đã xem, không đại diện mọi ảnh không có tài liệu.

Đây là phép đo giữ nội dung trên tập phát triển đã xem, không phải điểm OCR hoặc bằng chứng mọi ảnh mới đều cắt đúng. Giữ được mã số trong ảnh cũng chưa bảo đảm bộ OCR đọc đúng mã in dọc.

![Năm mã số dọc trước và sau sửa](../artifacts/scanner_dev/crop_guard_20261223/so_sanh_5_ma_doc.png)

Ảnh đối chiếu dùng ảnh scan thật và khung chiếu về ảnh nguồn. Nhãn màu cam chỉ phục vụ đánh giá sau khi scanner chạy; không đưa vào detector.

Kết quả và snapshot mã nguồn từng lượt nằm tại `artifacts/scanner_dev/crop_guard_20261223/`: `before/`, `after_final/` và bảng tổng hợp `comparison.json`. Cả hai lượt có `complete: true`. Bằng chứng chữ được cache theo pixel; không dùng thời gian lượt này làm phép đo tốc độ.

## 3. Kiểm tra và hạn chế lỗi dấu tiếng Việt — 23/12/2026

### Nguyên nhân đã kiểm tra trực tiếp

Ảnh dòng tiêu đề Trang1 vẫn có dấu của chữ **THỬ**, nhưng Tesseract trả **THỦ**. Với ví dụ này, không phải scanner làm mất tiêu đề hay cắt mất dấu. Kết quả nhạy với cách lấy mẫu và khoảng trống quanh dòng: chuẩn hóa lại ảnh dòng có thể đổi cách nhận dạng dù dùng cùng trọng số.

### Phần sửa đang áp dụng

- Giữ mô hình fine-tune cũ, hash `ca9d2fab17876312165ea399eb280033adadbd1e11611d3694483a0ac135ac2f`.
- Chỉ thử đọc lại dòng **toàn chữ hoa**, điểm trung bình từ Tesseract dưới 90. Dòng thông thường không chạy thêm lượt này.
- Dùng Otsu và thành phần liên thông để tìm biên nét, giữ cả dấu/chấm rời, bỏ đường kẻ mảnh kéo dài. Đây là mặt nạ để tìm biên; ảnh đưa vào OCR vẫn là ảnh màu. Chuẩn hóa vùng nét có thêm lề nhỏ về chiều cao 32 px rồi thêm viền trắng 12 px.
- Chỉ nhận dự đoán mới khi hai chuỗi sau bỏ dấu giống nhau, giữ hoa/thường, số, dấu câu và điểm tăng ít nhất 5. Không dùng nhãn hay từ điển để thay “THỦ” thành “THỬ”. Điểm Tesseract là tín hiệu nội bộ, không phải phần trăm chính xác.
- `ocr.json → lines → recognition_preparation` ghi có thử lại không, cách chuẩn bị ảnh được chọn và điểm đối chiếu. PSM 7 vẫn mặc định; PSM 13 chỉ khi lượt đầu trả rỗng.

Code: `normalize_heading_crop`, `same_base_letters`, `recognize_vietnamese_lines` trong `ocr/vietnamese.py`.

![Ảnh dòng và kết quả trước/sau](../artifacts/ocr/vie_line_fix_20261223/vi_du_sua_dau_tieu_de.png)

### Kết quả và mức cải thiện thực tế

Chạy lại trên cùng sáu trang đã xem, cùng ảnh đầu vào cũ, cùng polygon dòng, cùng mô hình; chỉ đổi cách xử lý dòng chữ hoa điểm thấp:

- **130 → 129 lỗi ký tự** trên 10.797 ký tự: CER **1,2040% → 1,1948%**.
- **90 → 89 lỗi từ** trên 2.346 từ: WER **3,8363% → 3,7937%**.
- Tiêu đề Trang1 đọc đúng **BÁO CÁO THỬ VIỆC**. Các trang còn lại giữ nguyên dự đoán trong lượt này.
- 12 tiêu đề tổng hợp kiểm tra thêm không tăng số lỗi; đây chỉ là kiểm tra phụ, không phải tập ảnh thật độc lập.
- **130 kiểm thử tự động đạt** sau cả thay đổi crop và OCR của ngày này.
- Trên sáu trang này có hai dòng chạy lượt OCR bổ sung; một dòng đổi kết quả. Chưa đo độ trễ giao diện để kết luận về tốc độ.

**Mức cải thiện còn rất nhỏ, mới sửa một ký tự trong sáu trang.** Vẫn còn “thử → thứ” ở dòng thời gian và các lỗi ký tự/dấu khác. Nhãn sáu trang chưa được kiểm chứng độc lập, cùng thuộc một tài liệu; không coi đây là độ chính xác tổng quát.

Kết quả thật: `artifacts/ocr/vie_line_fix_20261223/final_model/Trang1/text.txt` đến `Trang6/text.txt`; tổng hợp `final_model_comparison.json` có `complete: true`.

### Các phương án đã thử nhưng không đưa vào mặc định

- Chuẩn hóa/phóng mọi dòng: CER từ 1,2040% tăng lên 1,3059% với cắt gọn an toàn; 2,7230% với chiều cao nét 32 px; 1,2781% với 48 px; 1,7320% với thu nhỏ 0,75 lần. Không áp dụng cả trang.
- Trong lượt thử đã sửa lỗi tạo mẫu fine-tune: nhóm focus có `index % 6 == 5`, nên `index % 3 == 0` không bao giờ chuyển nhóm này thành chữ hoa; đã thử bộ đếm riêng để khắc phục. **Bản sửa chưa commit này đã hủy ngày 26/12 theo yêu cầu dọn thử nghiệm**, vì không ảnh hưởng model đang dùng. Trước khi train lại phải rà bộ tạo mẫu; không coi mã hiện tại đã có bản sửa này. Đây không có nghĩa mô hình gốc chưa từng học chữ hoa.
- Đã train hai bản thử mới, mỗi bản 288 train/72 validation tổng hợp, 200 vòng, LR 0,0001. Bản cân bằng chữ hoa có **138 lỗi ký tự**, bản thêm mô phỏng giấy xám/nhòe/lấy mẫu có **142 lỗi**, so với 130 của mô hình đang dùng. Không thay trọng số mặc định bằng các bản này. Không train bằng ảnh hoặc TXT của sáu trang thật.

Đã dọn 5.131 file trung gian của riêng các thử nghiệm OCR mới (420,73 MiB), gồm checkpoint, trọng số không được chọn và crop lặp. Giữ kết quả JSON/TXT, log, manifest, ảnh minh họa, tám mẫu mỗi lượt train và bảng điểm; mô hình mặc định/ảnh gốc/nhãn không đổi. Hai manifest train đã đánh dấu `compacted`; muốn huấn luyện lại phải tạo run-name mới. Chi tiết ở `artifacts/ocr/vie_line_fix_20261223/cleanup_plan.json`.

### Khi giáo viên hỏi, trình bày ngắn

> “Em kiểm tra ảnh dòng và thấy một số dấu vẫn còn nhưng Tesseract đọc nhầm. Em thử chuẩn hóa ảnh dòng, nhưng áp dụng toàn trang làm lỗi tăng. Vì vậy em chỉ thử lại các dòng chữ hoa điểm thấp và kiểm soát để kết quả không đổi sang chữ/số/dấu câu khác. Cách này sửa được tiêu đề THỦ thành THỬ, nhưng tổng thể mới giảm một lỗi. Hai bản fine-tune thử tiếp chưa tốt hơn nên em giữ mô hình cũ, chưa khẳng định đã giải quyết hết lỗi dấu.”

## 4. Tìm dữ liệu tiếng Việt có nhãn để fine-tune tiếp

### Nguồn đã kiểm tra ngày 23/12/2026

1. [ademax/ocr_scan_vi_01](https://huggingface.co/datasets/ademax/ocr_scan_vi_01): metadata hiện có **11.003 train / 1.000 test**, ảnh và chuỗi `text`, tổng khoảng 448 MB. Đã tải tám mẫu train: các dòng tài liệu in kiểu hành chính, chữ thường/đậm/nghiêng, khá gần tài liệu dự án. Đây là nhận xét từ mẫu, chưa xác minh toàn bộ nguồn nhãn hoặc khẳng định tất cả là nhãn người duyệt. Card chưa ghi rõ giấy phép và mã trang nguồn.
2. [ademax/ocr_uppercase_vi](https://huggingface.co/datasets/ademax/ocr_uppercase_vi): **12.323 mẫu train**, khoảng 499 MB, có ảnh/chữ và trường metadata. Đã tải bốn mẫu: tiêu đề chữ hoa có dấu, có mẫu lấy lẫn nét dòng phía trên. Phù hợp để khảo sát lỗi tiêu đề, nhưng phải lọc crop/nhãn, kiểm tra nguồn và trùng với bộ scan trước khi trộn.
3. [nrl-ai/vn-ocr-documents-eval](https://huggingface.co/datasets/nrl-ai/vn-ocr-documents-eval): nguồn công bố chín trang scan hành chính thật trong cấu hình `real`; những cấu hình khác phần lớn tổng hợp. Có thể cân nhắc làm đánh giá cuối riêng sau khi rà nguồn/nhãn; chưa tải, chưa chấm hoặc dùng để chọn tham số.

Các nguồn khác: DataStudio/OCR_12k hiện yêu cầu cấp quyền thủ công, không tải qua nguồn bị chặn. MC-OCR có ảnh hóa đơn và nhãn nhưng khác miền văn bản; trang ban tổ chức yêu cầu đăng ký thỏa thuận sử dụng. Mẫu dữ liệu công khai từ repo VietOCR được tác giả mô tả là ảnh tự sinh; không gọi đó là dữ liệu scan thật đã gán nhãn.

### Đã làm và chưa làm

Ở bước khảo sát đã lưu **12 cặp ảnh + `.gt.txt`**, metadata/revision/hash và ảnh đối chiếu tại `artifacts/history/ocr/vietnamese_data_research_20261223/`. Chỉ lấy mẫu từ `train`, chưa lấy `test`. Sau đó người dùng yêu cầu train; lượt pilot được ghi tại mục 5 bên dưới. Mô hình mặc định chưa đổi.

![Ảnh và nhãn mẫu từ hai nguồn](../artifacts/history/ocr/vietnamese_data_research_20261223/anh_va_nhan_mau.png)

### Phương pháp đề xuất

- Fine-tune theo **miền dữ liệu**: dùng crop dòng tài liệu in có nhãn thay vì chỉ lặp câu tổng hợp; không cần đổi sang mô hình VietOCR mới dùng được dữ liệu ảnh/chữ. [Tesseract hỗ trợ fine-tune từ mô hình sẵn có và nhãn mức dòng](https://tesseract-ocr.github.io/tessdoc/tess5/TrainingTesseract-5.html).
- Chấm baseline trên tập phát triển mới; phân loại lỗi dấu hỏi/ngã/sắc, chữ hoa/đậm/nghiêng và lỗi mất nét. Không dùng OCR đang sai làm đáp án đúng.
- **Lấy mẫu khó có kiểm soát:** sau khi rà nhãn, tăng tần suất các mẫu đúng nhãn chứa nhóm hay nhầm; vẫn trộn dòng bình thường để hạn chế làm sai chữ vốn đang đúng. Bắt đầu pilot khoảng 1.000–3.000 dòng đã lọc; đây là quy mô thử đề xuất, không cam kết tăng điểm.
- Tách train/validation theo tài liệu gốc khi có mã nguồn trang; rà trùng ảnh/nhãn giữa các nguồn. Nếu thiếu mã trang, phải ghi rõ chưa chứng minh được chia độc lập theo tài liệu, không báo cáo như đã làm được.
- Chọn checkpoint bằng CER trên validation đã tách, kiểm tra lỗi mới; không chọn chỉ theo lỗi train như lượt pilot cũ. Giữ test để đánh giá cuối sau khi chốt.

Trước khi tải toàn bộ/chốt dữ liệu học: xác minh quyền sử dụng và nguồn nhãn, rà mẫu nhiều vị trí, loại nhãn sai/crop lẫn dòng. Có ảnh và nhãn chưa đủ kết luận dữ liệu sạch hoặc chắc chắn làm mô hình tốt hơn.

## 5. Train pilot từ hai nguồn ảnh dòng công khai

Hồ sơ lịch sử, **không phải phương pháp đang triển khai**. Ngày 26/12 đã bỏ công cụ train công khai và hủy sửa bộ tạo mẫu/test chưa commit theo yêu cầu người dùng. Giữ dữ liệu, model thử, log và số liệu cũ; các đường dẫn công cụ bên dưới chỉ ghi nhận cách từng thực hiện, không phải hướng dẫn chạy bản mã hiện tại. Trọng số và mã scan/OCR đã chốt không đổi.

### Dữ liệu và cách chia

- Đã tải hai shard **train** (khoảng 868 MiB), khóa revision và SHA-256; không tải phần test. Nguồn giữ trong `data/raw/ocr_vi_public/`.
- Chuẩn bị **3.000 dòng duy nhất: 2.400 scan + 600 chữ hoa**. Loại 361 nhãn không phù hợp/ quá ngắn, 1.728 nhãn hoặc dòng trùng, 59 dòng có ký tự ngoài charset, một ảnh sai kích thước. Không xóa ký tự khỏi nhãn để ép model đọc được.
- Hai nguồn thiếu mã trang gốc đáng tin, nên không tách ngẫu nhiên các crop thành train và validation. Mọi dòng chọn từ chúng nằm ở train; **sáu trang riêng của tài liệu dự án nằm cùng validation phát triển**, không dùng để cập nhật trọng số. Rà mẫu trùng văn bản validation trước khi chọn dòng. Chưa chứng minh độc lập theo tài liệu cho split test của nhà cung cấp; chưa dùng split đó.
- Đã xem trực tiếp 16 ảnh/nhãn lấy rải trong bộ chọn, có chữ thường/đậm/nghiêng và chữ hoa. Một số crop chữ hoa lẫn nét nhỏ của dòng bên cạnh. Đây là kiểm tra mẫu, không phải 3.000 nhãn đã được người duyệt đầy đủ.
- Bộ chọn có 3 dòng chứa “thử”, 84 dòng chứa “thủ”, 67 dòng chứa “thứ” (đếm chuỗi không phân biệt hoa/thường). Chưa cân bằng tốt nhóm lỗi mục tiêu; không kỳ vọng chỉ tăng tổng số dòng là đủ sửa hết dấu.

### Thuật toán và quá trình học

Fine-tune mạng LSTM của `vie_best` gốc, giữ nguyên charset. Ảnh dòng màu có viền trắng và nhãn `.gt.txt` được chuyển sang `.box/.lstmf`. Trainer so chuỗi dự đoán với nhãn và cập nhật trọng số; không lấy kết quả OCR làm nhãn. Learning rate 0,0001, OMP một luồng, giới hạn cache ảnh 512 MB.

Đo mốc 200 và 400 trước, sau đó tiếp tục đến 3.000 vòng để tăng mức tiếp xúc với bộ dữ liệu. Mỗi mốc xuất một model và chấm trên cùng ảnh/khung dòng validation. Trong mỗi mốc trainer vẫn giữ checkpoint tốt theo lỗi train; giữa các mốc đã xuất, công cụ chọn **CER validation**, dùng WER khi hòa. Validation là sáu trang đã xem của một tài liệu với nhãn chưa kiểm chứng độc lập; không gọi đây là test hoặc khả năng tổng quát hóa.

Công cụ từng dùng: `ocr/finetune_public_vietnamese.py` (đã bỏ 26/12). Lượt đã hoàn tất: `artifacts/ocr/vie_finetune/vie_public_pilot_20261223/`. Tra `training_status.json`, các `train_*.log`, `validation/<mốc>/results.json` và `selection.json` để xem bằng chứng cũ. Trọng số mặc định không bị thay.

![Mẫu ảnh và nhãn trong bộ train đã chọn](../artifacts/ocr/vie_finetune/vie_public_pilot_20261223/train_preview.png)

### Kết quả đã hoàn tất

| Mô hình | Lỗi ký tự | CER | WER | Lỗi dấu thanh | Lỗi dấu nguyên âm |
| --- | ---: | ---: | ---: | ---: | ---: |
| Đang dùng | 129 | 1,1948% | 3,7937% | 13 | 9 |
| Train 200 vòng | 127 | 1,1763% | 3,7511% | 16 | 12 |
| Train 400 vòng | 121 | 1,1207% | 3,6232% | 18 | 10 |
| Train 3.000 vòng | 173 | 1,6023% | 6,1381% | 38 | 7 |

Tất cả dùng cùng 10.797 ký tự/2.346 từ của sáu trang validation đã xem. Lỗi dấu được đếm sau căn chỉnh Levenshtein tối thiểu: lỗi dấu thanh giữ nguyên chữ nền/dấu nguyên âm, lỗi dấu nguyên âm giữ nguyên chữ nền sau bỏ dấu. Khi có nhiều căn chỉnh tối ưu, cách quy lỗi có thể khác; nhãn tham chiếu vẫn cần người duyệt độc lập.

**Mốc 400 tốt nhất theo CER tổng, nhưng chưa đạt mục tiêu giảm lỗi dấu.** Ví dụ trên Trang1, bản này sửa “dán nhằm sản phẩm” thành “dán nhầm sản phẩm”, nhưng làm tiêu đề đang đúng THỬ thành THỦ và “Điều chuyển” thành “Điều chuyến”. Vì vậy **không thay model mặc định** bằng bản mới.

Mốc 3.000 có lỗi train thấp hơn mốc 400 (BCER train khoảng 3,779% → 2,165%) nhưng lỗi validation tăng rõ. Đây là dấu hiệu khả năng tổng quát hóa giảm khi học tiếp; chưa đủ để quy nguyên nhân duy nhất cho số vòng, lệch miền hay chất lượng nhãn. Train lâu hơn không bảo đảm OCR tốt hơn.

Model thử tốt nhất về CER: `artifacts/ocr/vie_finetune/vie_public_pilot_20261223/models/400/vie.traineddata`, SHA-256 `6831f849583c65345901f5b441c273ec018345b80fcde3633c2bd49d204df016`. Các model 200/3.000, log, manifest và TXT từng mốc vẫn giữ để đối chiếu. `training_status.json`, `selection.json`, `decision.json` đều đã hoàn tất; `decision.json` ghi model mặc định chưa đổi. 132 kiểm thử mã nguồn đạt, không đồng nghĩa độ chính xác OCR đã được bảo đảm.

![Bảng đối chiếu kết quả train](../artifacts/ocr/vie_finetune/vie_public_pilot_20261223/ket_qua_train.png)

Hướng tiếp theo có cơ sở: rà nhãn và crop của nhóm hỏi/ngã/sắc, lấy thêm dòng ảnh chụp gần đầu vào thực tế, cân bằng các nhóm đang ít mẫu; đo riêng lỗi dấu cùng lỗi tổng. Đây là đề xuất từ kết quả pilot, chưa chạy thêm lượt train hoặc cam kết tăng điểm.

## 6. Kiểm tra giả thuyết khung dòng làm thiếu dấu — 24/12/2026

### Đã kiểm tra như thế nào?

Đối chiếu 22 cặp khác nhãn liên quan dấu trên sáu trang đã xem. Dùng khung dòng và ma trận đã lưu để tìm đúng vùng trên ảnh chụp gốc, đặt cạnh crop thực sự đưa vào Tesseract. Chỉ đánh dấu bằng nhãn khi xem/chấm; không truyền nhãn vào bước chọn khung hay sửa nội dung OCR.

Giữ nguyên model mặc định. Thử hai cách cắt ngoại tuyến trên ảnh OCR cũ cố định:

| Cách cắt | Lỗi ký tự theo nhãn tạm | CER | WER |
| --- | ---: | ---: | ---: |
| Bản hiện tại | 129 | 1,1948% | 3,7937% |
| Mở thêm 20% chiều cao ở trên/dưới mọi dòng | 1.288 | 11,9292% | 26,3853% |
| Mở 20%, giới hạn bằng trung điểm tâm dòng lân cận có giao theo x | 134 | 1,2411% | 3,7511% |

Cách thứ hai là prototype: tìm dòng phía trên/dưới có giao theo x, chiếu tâm về hệ tọa độ dòng đang xét rồi dùng trung điểm giới hạn vùng lấy thêm. Chưa tìm khe trắng thực sự, chưa xử lý hết khác biệt độ nghiêng giữa dòng; không coi đây là phương pháp đã chốt. Một số trang tốt hơn nhưng tổng lỗi ký tự vẫn tăng. **Không đổi cách cắt dòng mặc định** trong lượt kiểm tra này.

### Phát hiện cụ thể

1. **Có crop lấy lẫn nét dòng bên cạnh.** Ví dụ vùng quanh “mua”, “hợp”, “hàng” còn có nét dòng phía trên; đây là nhiễu có thể ảnh hưởng nhận dạng. Nới khung mọi dòng làm hiện tượng nặng hơn, không phải cứ mở rộng là giữ dấu tốt hơn.
2. **Nhiều dấu vẫn còn trong crop.** Ví dụ chữ “thử” ở dòng thời gian vẫn thấy dấu trong ảnh nguồn và crop, nhưng OCR đọc “thứ”; “nhầm” vẫn có nét dấu nhưng thành “nhằm”. Ngoài ra hai chỗ “hàm lượng”, “thực tế” bị nét bút gạch đè, không phải chỉ thiếu lề crop.
3. **Trang5 có đầu vào scan cũ thực sự bị cắt mất một phần dòng cuối.** Ảnh OCR cũ dùng trong benchmark/train đã cắt qua dòng “và khuyến mại hàng tháng” trước khi chia dòng. Khung dòng hoặc viền trắng không lấy lại được phần đã mất ngoài ảnh đó.
4. **Scan mới đang giữ đầy đủ dòng cuối.** Đã dùng ảnh `artifacts/scanner_dev/crop_guard_20261223/after_final/Trang5.png` chạy lại nhánh OCR mặc định qua pipeline với `input_type=scan`, không scan lại. Kết quả đọc đúng “và khuyến mại hàng tháng”, thay cho chuỗi ký tự lỗi cũ. Riêng Trang5: **45 → 21 lỗi ký tự** trên cùng 2.450 ký tự tham chiếu tạm; đây là thay đổi scan và khung dò lại, không phải hiệu quả train hoặc phép so sánh chỉ đổi khung dòng.
5. **Nhãn tham chiếu cần rà thêm với ảnh gốc.** Đã đánh dấu tám vị trí nghi khác ảnh, như các cặp “chip/chíp”, “Tiêu/Tiểu”, “Sirô/Siro”; chưa sửa nhãn, chưa coi mọi khác biệt với nhãn là lỗi OCR đã xác minh. Không đổi nhãn theo dự đoán để làm đẹp điểm. Các phép đo trên nhãn tạm ở những mục trước vẫn cần giữ giới hạn này.

![Ảnh dòng cũ và mới ở cuối Trang5](../artifacts/ocr/line_crop_audit_20261224/scan_cu_va_scan_moi.png)

[Xem đối chiếu ảnh chụp và crop từng từ: phần 1](../artifacts/ocr/line_crop_audit_20261224/kiem_tra_dau_1.png), [phần 2](../artifacts/ocr/line_crop_audit_20261224/kiem_tra_dau_2.png), [phần 3](../artifacts/ocr/line_crop_audit_20261224/kiem_tra_dau_3.png).

TXT mới: `data/processed/ocr_crop_audit_20261224/Trang5/text.txt`; ảnh/khung/metadata cùng thư mục. Kết quả và giới hạn: `artifacts/ocr/line_crop_audit_20261224/summary.json`; hai lượt thử khung đều có `complete: true`. Chỉ chạy lại Trang5 với scan mới, không suy ra số lỗi mới cho toàn bộ sáu trang.

**Kết luận:** lỗi đầu vào/crop có ảnh hưởng thật, nhưng chưa chứng minh việc cắt thiếu dấu là nguyên nhân chung. Cần phân biệt ảnh scan đã thiếu chữ, crop dòng lấy lẫn nét, nhận dạng sai dù đủ dấu và nhãn chưa đúng ảnh. Giữ những mốc đầu vào cũ để đối chứng model công bằng; khi nói về luồng hiện tại phải dùng ảnh scan hiện tại, không lấy mốc cũ đại diện thay.

## 7. Kiểm tra đủ sáu trang với scan hiện tại — 24/12/2026

Đã chạy OCR đủ sáu ảnh scan trong `crop_guard_20261223/after_final/`, kiểm tra hash ảnh gốc và mã scanner khớp lượt lưu. Giữ nguyên model mặc định, chạy pipeline với `input_type=scan`, dò lại dòng; không train thêm, không chỉnh thuật toán hay nhãn.

| Trang | Lỗi ký tự cũ | Lỗi ký tự mới | Lỗi từ cũ → mới |
| --- | ---: | ---: | ---: |
| Trang1 | 11 | 11 | 7 → 7 |
| Trang2 | 25 | 35 | 17 → 23 |
| Trang3 | 16 | 16 | 12 → 12 |
| Trang4 | 23 | 23 | 23 → 23 |
| Trang5 | 45 | 21 | 21 → 16 |
| Trang6 | 9 | 9 | 9 → 9 |
| **Tổng** | **129** | **115** | **89 → 90** |

Trên cùng 10.797 ký tự/2.346 từ tham chiếu tạm: **CER 1,1948% → 1,0651%**, giảm 14 lỗi ký tự (10,9%); **WER 3,7937% → 3,8363%**, tăng nhẹ. Trang5 giữ đủ dòng cuối; Trang2 kém hơn; bốn trang còn lại giữ nguyên. Không suy rộng mức giảm riêng Trang5 cho toàn bộ dữ liệu.

### Tách nguyên nhân ở Trang2

Dùng ma trận phối cảnh đã lưu để chuyển khung dòng giữa hai ảnh, không dùng nhãn chọn khung:

| Ảnh và khung dùng thử | Lỗi ký tự |
| --- | ---: |
| Scan cũ + khung cũ | 25 |
| Scan mới + khung mới (kết quả pipeline hiện tại) | 35 |
| Scan mới + khung cũ quy đổi tọa độ | 18 |
| Scan cũ + khung mới quy đổi tọa độ | 34 |

Khung ở các dòng đầu lệch khoảng 1–2 pixel; crop cũ/mới đều có nét dòng lân cận. Phép thử cho thấy nhận dạng nhạy với hình học khung/nắn và lấy mẫu ảnh, **chưa chứng minh đơn thuần bị cắt mất dấu**. Mốc 18 lỗi chỉ là chẩn đoán ngoại tuyến, không phải phương pháp đã triển khai; không cộng vào tổng sáu trang để tạo điểm tốt hơn. Hướng cần thử tiếp: ranh giới dòng theo khe trắng, có kiểm soát độ nghiêng, tránh lấy lẫn nét dòng bên cạnh; đo lại cả lỗi dấu và lỗi tổng trước khi áp dụng.

Kết quả hoàn tất: `artifacts/ocr/line_crop_audit_20261224/six_pages_results.json` và `trang2_factor_check.json`, đều `complete: true`. TXT thực tế: `data/processed/ocr_crop_audit_20261224/Trang1/` đến `Trang6/`. Các ảnh đối chiếu từng trang nằm trong `six_pages_images/` của lượt audit.

![Bảng so sánh sáu trang](../artifacts/ocr/line_crop_audit_20261224/six_pages_comparison.png)

Giới hạn: sáu trang đã xem của một tài liệu, nhãn chưa duyệt độc lập; đây là thay đổi ảnh scan và khung dòng dò lại, không phải hiệu quả học thêm hay test độc lập. Chưa kiểm tra lại giao diện bằng lượt này. Giữ nguyên thuật toán/model mặc định và báo cáo chính.

## 8. Thuật toán cần trình bày khi báo cáo — đối chiếu code 24/12

Mỗi thuật toán trình bày theo **đầu vào → phép xử lý/điều kiện → đầu ra → bằng chứng và giới hạn**. Các ngưỡng hình học dưới đây là quy tắc dự án đang dùng, không phải ngưỡng bảo đảm đúng cho mọi tài liệu. Không gọi việc đổi thứ tự đọc là mô hình học thêm hay nhận dạng ký tự tốt hơn.

### 8.1. DocAligner và nắn phối cảnh

Code: `scanner/docaligner.py → CornerModel.__call__`; `scanner/geometry.py → build_scan`.

1. Đổi kích thước ảnh BGR về 256×256, chia giá trị pixel cho 255; suy luận mạng FastViT-T8 ONNX **đã huấn luyện sẵn**, thu bốn heatmap. Mỗi heatmap là một lưới điểm số cho một loại góc; dự án không tự huấn luyện mạng này.
2. Phóng từng heatmap về kích thước ảnh; bỏ điểm <0,3. Đổi sang uint8 rồi dùng **ngưỡng Otsu trên heatmap**, tìm contour ngoài và chọn contour diện tích lớn nhất. Lấy tâm diện tích bằng moment: `x=m10/m00`, `y=m01/m00`. Đây không phải Canny/Otsu tìm mép trên ảnh gốc như nhánh classic.
3. Đủ bốn tâm thì sắp thứ tự và kiểm tra tính hợp lệ hình học. Nếu thiếu/không hợp lệ, detector không trả tứ giác hợp lệ; luồng scan có thể xét vùng chữ dự phòng. Có bốn góc chưa chứng minh ảnh thực sự có giấy.
4. Từ bốn cặp điểm nguồn/đích tính homography H; với `q=H·[x,y,1]`, tọa độ đích là `(q0/q2,q1/q2)`. `warpPerspective` lấy mẫu pixel để tạo trang thẳng. Tổ hợp các phép xoay/cắt thành T để truy ngược và kiểm tra hộp chữ; không vẽ lại phần chữ đã mất ngoài ảnh.

Giới hạn: bốn góc chỉ mô tả một mặt phẳng; trang cong, thiếu mép, nhiều giấy cạnh nhau cần kiểm tra nội dung/chỉnh tay. Điểm SmartDoc không chứng minh tổng quát hóa độc lập vì chưa xác minh trùng dữ liệu huấn luyện sẵn.

**Chọn hướng trước scan:** `scanner/orientation.py → orient_for_reading` thử 0/90/180/270° trên ảnh phân tích cạnh dài ≤1800 px. Mỗi hướng tính tổng số chữ cái của các khung ngang có ít nhất hai chữ cái và confidence ≥60. Chỉ chọn khi điểm tốt nhất ≥40 và ≥`max(1,8·điểm nhì; điểm nhì+25)`; thiếu chi tiết/bằng chứng thì giữ hướng gốc và cảnh báo. Xoay bằng `np.rot90` kèm ma trận tọa độ, không cắt vào canvas cũ cùng kích thước; nguy cơ mất chữ đến từ khung crop/nắn tiếp theo, không mặc nhiên từ phép xoay 90° này.

**Classic để đối chứng:** `scanner/classic.py → detect_document`, `score_candidate`: Gaussian blur → Canny hoặc Otsu → morphology close → contour → convex hull → xấp xỉ đa giác Douglas–Peucker (`approxPolyDP`) → giữ tứ giác lồi. Có thêm cạnh ảnh xám ngưỡng thấp/kênh Lab b khi cấu hình bật. Lọc diện tích, khoảng cách biên và chiều dài cạnh; lấy 60 điểm mỗi cạnh để đo tỷ lệ gần cạnh Canny. Điểm `4·edge_support+2·fit+area_score`, trong đó fit là tỷ số nhỏ/lớn giữa diện tích contour và tứ giác, area_score bị chặn ở 1. Chọn ứng viên điểm cao nhất; dưới ngưỡng cấu hình thì từ chối. Cấu hình ở `configs/scanner.json`; đây là điểm heuristic, không phải xác suất. Nhánh này không thay DocAligner mặc định.

### 8.2. Bảo vệ nội dung khi crop

Code: `scanner/content_scan.py`, `scanner/scan_image.py`. Dùng các khung chữ được detector đọc ra, chọn vùng chính và ghép các khối gần/cùng giấy sáng liên thông; không lấy mọi chữ trên bàn. Bổ sung các cụm nét dọc giống ký tự sát lề trên cùng giấy bằng connected components và phép dilation; đường kẻ liền không tự được coi là chữ.

Với hộp cần giữ Q, chiếu bốn đỉnh qua T_source_to_scan. `page_crop_seems_wrong` dùng hộp đáng tin (confidence ≥40, ít nhất hai ký tự chữ/số) thuộc vùng chính; đủ ít nhất ba hộp và 40 ký tự mới dùng kiểm tra không gian này. Tính `r=area(T(Q) ∩ khung ảnh)/area(T(Q))`; có hộp r<0,98 thì báo crop thiếu. Kèm vùng nét dọc cần bảo vệ; không ép giữ giấy bên cạnh. Khi có bằng chứng crop thiếu, xem lại khung hoặc crop nội dung dự phòng, đồng thời bảo vệ các hộp đáng tin khi `refine_content_perspective`. Nhãn chỉ chấm sau xử lý, không dùng chọn vùng. Xem mục 2 và 6–7 để phân biệt bảo vệ trang với crop từng dòng OCR.

### 8.3. Chia cột: phân hoạch hình học đệ quy theo khe cục bộ

Code: `ocr/layout.py → prepare_items`, `split_regions`, `whitespace_cuts`. **Đầu vào là polygon/khung và chữ đã OCR**, không phải chia ảnh thành cột rồi mới OCR. Phương pháp lấy ý tưởng phân hoạch đệ quy XY-cut, bổ sung khe cột cục bộ và xử lý tiêu đề bắc ngang; không trình bày như bản XY-cut chuẩn hoặc mô hình DL phát hiện bố cục.

Ký hiệu: H là trung vị chiều cao hộp; W là chiều rộng vùng. Với cạnh trên mỗi polygon, tính `s=(y1-y0)/(x1-x0)` khi dx>10 và |s|<0,3; lấy trung vị s. Tọa độ dùng sắp dòng: `read_y=cy-s·cx`. Chỉ hiệu chỉnh tọa độ đọc, không xoay lại ảnh hay đổi ký tự.

```text
ChiaVung(items, H, depth):
    Nếu ít hơn 4 hộp hoặc depth >= 12: trả vùng hiện tại
    Lấy các vị trí ứng viên ở giữa hai cạnh x liên tiếp của các hộp
    Với mỗi vị trí c:
        Phân hộp hoàn toàn bên trái/phải; tìm hộp cắt ngang c
        Hộp cắt ngang rộng < 0,65W: gán theo tâm, cộng phạt mức lấn khe/H
        Hộp còn lại: giữ là ứng viên tiêu đề bắc ngang
        Kiểm tra số hộp hai bên, độ rộng hộp, dòng gần nhau và độ phủ theo y
        Tính điểm S; giữ ứng viên có S lớn nhất
    Nếu có khe hợp lệ:
        Không có tiêu đề ngang: chia đệ quy trái rồi phải
        Có tiêu đề ngang: tách dải trước tiêu đề, tiêu đề, dải sau tiêu đề;
                           áp dụng chia vùng lại trong từng dải
    Nếu không có khe: xét khoảng trắng ngang >= 0,8H để chia trên/dưới
    Nếu không chia được: trả vùng hiện tại
```

Điều kiện khe đứng thực tế:

- Mỗi phía có ít nhất `max(2; 0,15N)` hộp; hộp bắc ngang không quá `max(1; 0,12N)`.
- Trung vị chiều rộng hộp mỗi phía ≥2H, tránh coi dấu đầu dòng/số thứ tự là một cột.
- Tạo cặp hộp trái/phải khi `|read_y_L-read_y_R|<H` và khoảng cách `x_left_R-x_right_L≥0,25H`.
- Có ít nhất `max(2; 0,25·min(nL,nR))` cặp; dải y hai phía giao nhau ít nhất H.
- `S=2·min(nL,nR)+nPairs−3·nSpan−intrusion+min(median(gap)/H;3)`.

Ví dụ số **chỉ minh họa**: H=20 px, 10 hộp mỗi cột, 8 cặp gần hàng cách nhau 30 px, một tiêu đề ngang, không lấn khe: `S=20+8−3+1,5=26,5`. Thuật toán xét các khe hợp lệ rồi chọn điểm lớn nhất, không chỉ thấy khe rộng là tách. Ba cột được tách bằng đệ quy trên một phía; không bảo đảm mọi trang ba cột đều đúng. `columns` dùng XY-cut toàn vùng đơn giản hơn, khác `auto` mặc định.

### 8.4. Gom mảnh cùng hàng và ghép đoạn

Code: `region_rows`, `starts_item`, `group_paragraphs` trong `ocr/layout.py`.

1. Trong từng vùng, sắp theo `(read_y,x_left)`. Ghép các mảnh khi chênh y với trung vị hàng ≤0,3H **và không chồng theo trục x với bất kỳ thành viên hàng**. Sau đó đọc mảnh trái → phải, hàng trên → dưới. Điều kiện không chồng x giúp tránh gom hai dòng nghiêng của cùng cột vào một hàng.
2. Bắt đầu đoạn mới nếu là đầu mục OCR đã đọc được (`-`, `+`, `•`, `1.`, `a)`…), trường ngắn có dấu hai chấm, hoặc tiêu đề ngắn. Không tự thêm lại dấu đầu dòng đã nhận dạng mất.
3. Với dòng kế, xét khe dọc >0,9H, đổi lề >0,75H, dòng trước ngắn <0,65W và nhãn kết thúc bằng dấu hai chấm. Dòng tiếp bắt đầu chữ thường/ngoặc và dòng tiếp của đầu mục được nới điều kiện đổi lề/dòng ngắn; vẫn giữ khoảng cách lớn. Nhánh công thức giữ phép tính tiếp dòng.
4. Nếu cùng đoạn, nối đúng chữ đã OCR bằng một dấu cách; nếu đoạn mới, chèn hai ký tự xuống dòng. Giữ ID dòng trong `layout.blocks` để kiểm tra thiếu/lặp. Không suy luận bảng hoặc tự sửa ký tự.

Ví dụ: hai dòng “Dự trù thường quy … tồn” / “tối thiểu, cần gọi hàng …” được nối nếu cùng vùng và không thỏa điều kiện đoạn mới. Đầu mục tiếp theo vẫn riêng. Đổi xuống dòng không sửa “thứ” thành “thử”; CER có thể giảm do thứ tự đúng, không chứng minh nhận dạng nét tốt hơn.

### 8.5. Đọc dòng tiếng Việt và giới hạn sửa dấu

Code: `ocr/rapid_reader.py → run_worker`, `ocr/vietnamese.py → crop_text_line`, `recognize_vietnamese_lines`.

RapidOCR suy luận mô hình PP-OCRv6 đóng gói để tìm polygon dòng. Nhánh Anh giữ chữ của RapidOCR; nhánh Việt dùng polygon đó để nắn dòng màu bằng homography, lấy chiều rộng/cao từ cạnh đối diện dài hơn, nội suy cubic. Mốc 24/12 luôn thêm viền trắng 12 px; cập nhật 25/12 chỉ giữ viền khi không thuộc trường hợp nền tối ở mục 11. Tesseract LSTM đọc PSM 7 (một dòng); chỉ thử PSM 13 khi rỗng. Không chọn PSM bằng điểm tự tin.

LSTM là mạng đã học biến đặc trưng ảnh dòng thành chuỗi ký tự; chạy OCR không cập nhật trọng số. Fine-tune là bước riêng dùng ảnh dòng và nhãn đúng để cập nhật trọng số LSTM từ vie_best, giữ charset. Mô hình đang dùng vẫn có hash cố định; kết quả train công khai mới chưa được đưa vào mặc định.

Dòng chữ hoa có điểm <90 được thử lại với nét chuẩn hóa cao 32 px. Otsu và connected components chỉ dùng tìm biên nét để resize ảnh màu; giữ thành phần dấu nhỏ ≥2 pixel, loại đường ngang rất dài/mảnh. Chỉ nhận kết quả mới khi điểm tăng ≥5 và chuỗi sau bỏ dấu giữ nguyên chữ nền/hoa thường/số/dấu câu. Đây là điều kiện thử có giới hạn, không phải bảo đảm dấu mới đúng.

### 8.6. Xác định lỗi ký tự đến từ đâu, không quy hết cho model

Phương pháp kiểm tra: giữ cùng ảnh/nhãn và hash model; thay riêng khung hoặc scan khi có thể. Đối chiếu ảnh gốc → ảnh scan → crop thực đưa vào Tesseract → chuỗi dòng → thứ tự xuất. `ocr/metrics.py` chuẩn hóa Unicode NFC và gom khoảng trắng, giữ hoa/thường và dấu câu. Căn chỉnh Levenshtein với chi phí thêm/xóa/thay đều bằng 1, lấy số phép ít nhất; `CER=(S+D+I)/N`, WER dùng cùng phép tính trên danh sách từ. Khác nhãn chỉ là sai so tham chiếu, chưa đủ xác định nguyên nhân.

| Nguồn sai | Bằng chứng đã có | Giải pháp và trạng thái |
| --- | --- | --- |
| Mất pixel ở bước scan | Trang5 cũ cắt qua dòng cuối; scan hiện tại đọc lại được, 45→21 lỗi | Bảo vệ hộp chữ qua T và crop dự phòng đã có; dùng scan hiện tại khi đánh giá toàn luồng |
| Khung/nắn dòng nhạy với nét lân cận | Trang2: mới+mới 35; mới+khung cũ 18; cũ+khung mới 34 lỗi. Lệch 1–2 px, vẫn có nét dòng cạnh | Cần thử ranh giới bằng khe trắng, có xét độ nghiêng; **chưa triển khai**. Không dùng khung cũ cố định làm giải pháp sản phẩm |
| Đủ dấu nhưng nhận dạng nhầm | Crop “thử/nhầm” vẫn có nét dấu nhưng ra “thứ/nhằm” | Giữ ảnh dòng màu; thử lại chữ hoa đã sửa được một tiêu đề. Cần dữ liệu cùng miền, nhãn đã rà và kiểm tra lỗi dấu riêng; chưa biết hết các trường hợp do model hay độ phân giải/lấy mẫu |
| Ảnh bị bút gạch đè | Các vị trí “hàm lượng”, “thực tế” trong bộ đối chiếu | Ảnh rõ/chụp lại khi có thể; cảnh báo để người dùng sửa TXT. Không hứa khôi phục chữ bị che |
| Nhãn tham chiếu có thể lệch ảnh | Tám vị trí nghi vấn đã ghi ở mục 6 | Người duyệt đối chiếu ảnh độc lập; chưa tự đổi nhãn hay trừ chúng khỏi lỗi |
| Đọc sai thứ tự | Hai cột bị đan xen trong kết quả lịch sử | Chia vùng đệ quy và đọc từng vùng đã có; không làm ký tự vốn đọc sai trở thành đúng |

Chưa có bằng chứng để gán toàn bộ 115 lỗi hiện tại thành tỷ lệ phần trăm theo từng nguyên nhân. Các ví dụ và phép hoán đổi khung chỉ chứng minh những trường hợp cụ thể.

**Thuật toán dự kiến để thử khe dòng, chưa áp dụng:** đưa dòng và các láng giềng về hệ tọa độ theo cạnh dòng; tạo mặt nạ nét để đo tổng nét mỗi hàng `P(y)=Σx ink(x,y)`. Giới hạn vùng tìm giữa tâm dòng đang xét và tâm dòng trên/dưới có giao theo x. Tìm dải liên tiếp có P(y) thấp gần mép trên/dưới; chọn biên trong dải trắng, giữ các thành phần dấu gắn gần thân chữ, không loại riêng chấm/dấu nhỏ. Không có khe đủ tin cậy thì giữ polygon gốc. Ảnh đưa OCR vẫn màu. Thử độc lập rồi so CER, lỗi dấu, tỷ lệ cắt thiếu/lẫn nét trên cả sáu trang và tài liệu mới; chỉ áp dụng sau khi đo. Khác với prototype trung điểm đã thử thất bại: phương án này sẽ xét nét ảnh và độ nghiêng, không chỉ nới 20% theo tâm.

## 9. Giao diện và tối ưu bộ nhớ — đã sửa 24/12

Luồng giữ nguyên: tải ảnh → tự cắt trang đang mở → xem/chỉnh góc → xác nhận → OCR chính ảnh đã xác nhận → PNG/TXT. Không đổi model hoặc thuật toán crop/nhận dạng/bố cục trong lượt tối ưu giao diện này.

- **Lazy decode theo trang:** `ui/workspace.py → source`, `release_images`; `ui/page_queue.py → release_inactive`. Chỉ trang đang xem giữ nguồn BGR và preview dạng mảng. Trang khác giữ nguồn nén, PNG preview nén không mất dữ liệu và thumbnail; mở lại giải mã đúng pixel, không detect lần nữa. Chưa lưu bản cuối trước xác nhận; RAM vẫn chứa file upload nén do Streamlit quản lý.
- **Cache có phạm vi:** thumbnail, JPEG canvas ≤1300 px và ảnh hiển thị preview ≤1600 px được tái sử dụng. Ảnh tải xuống/đưa OCR vẫn bản đầy đủ; đổi góc/xoay làm mất hiệu lực preview/xác nhận/OCR cũ. Canvas có key theo hash ảnh và revision để bỏ trạng thái cũ khi chuyển ảnh.
- **ZIP theo yêu cầu:** bấm “Chuẩn bị ZIP để tải” mới nén. Chỉ giữ một ZIP cho phiên; chữ/ảnh/thứ tự/ngôn ngữ đổi thì bản chuẩn bị không còn hợp lệ. Không tạo ZIP ở mọi lần rerun. Lịch sử chỉ đọc khi người dùng mở, dùng kết quả đã lưu.
- **Một worker RapidOCR local tái sử dụng:** `ocr/worker_pool.py`; UI gọi trong `use_worker`. Model PP-OCR nạp một lần trong process; khóa tuần tự không cho hai yêu cầu cùng chạy engine, không chuyển model sang UI thread. Phản hồi qua JSON, có timeout và báo lỗi, không fallback model. Sau 300 giây không dùng tự đóng process để nhả model; yêu cầu sau khởi động lại. CLI vẫn chạy worker riêng. **Tesseract vẫn khởi tạo cho từng dòng**, chưa tối ưu/chuyển API đọc dòng trong lượt này.
- **Thời gian thực tế:** metadata app ghi thời gian giải mã/thumbnail, scan và OCR. Đây chưa tách toàn bộ chi phí render/browser/ghi đĩa và chưa phải đo tải nhiều phiên đồng thời.

Phép đo nhỏ hoàn tất ở `artifacts/review_ui_20261224/runtime_results.json`:

- Cùng một ảnh: RapidOCR Anh worker riêng 6,60 s; worker giữ model lần đầu 6,42 s, lần tiếp 3,60 s. JSON đầu ra trùng hoàn toàn. Một lượt Việt có cùng chữ và polygon như kết quả hiện tại, cùng hash model; Anh/Việt dùng cùng PID. Yêu cầu ảnh lỗi được báo và yêu cầu kế tiếp vẫn trả đúng. Đây là phép đo một ảnh/một máy, không hứa mọi trang nhanh tương tự.
- Với 1/5/10 trang mẫu, sau khi lần lượt mở mọi trang chỉ một nguồn còn decoded. Mảng nguồn+preview đang giữ khoảng 17,99 MiB; nguồn giải mã của cách giữ mọi trang trước đây riêng phần nguồn là 9/45/90 MiB. Hai cột không cùng thành phần: không suy ra phần trăm giảm tổng RAM. Chưa tính upload/PNG nén, cache Streamlit, engine, hệ điều hành; **không phải RSS/peak RAM** và allocator có thể giữ vùng nhớ để tái sử dụng.
- 137 kiểm thử đạt, gồm pixel/góc giữ nguyên khi nhả ảnh, sửa trang lạnh không lấy preview cũ, xác nhận/chuyển trang, lưu TXT/ZIP và lỗi model. AppTest dùng giả lập model cho hợp đồng UI, không chấm chất lượng. Đã mở app thật; công cụ trình duyệt không kết nối được browser host, còn native UI bị chặn thao tác hộp chọn file. **Chưa xác nhận luồng tải/chỉnh/OCR 5–10 trang trên trình duyệt thật đã ổn định**, chưa có ảnh minh họa của lượt nhiều trang mới. Không dùng ảnh cũ giả làm kết quả kiểm thử mới.

Kiểm chứng bổ sung đã hoàn tất: `worker_lifecycle.json` xác nhận hai yêu cầu đồng thời được xử lý tuần tự, kết quả `use_cls=False` trùng worker riêng; worker tự đóng khi idle (dùng thời gian rút ngắn cho test) và khởi động PID mới khi gọi lại. `app_flow_results.json` dùng AppTest với hai upload thật, **replay scan đã lưu và OCR thật**: chuyển trang không gọi lại scan, chỉ một nguồn còn decoded, TXT Trang1/2 trùng hiện tại, PNG xác nhận nguyên pixel, ZIP chứa đúng trang/TXT và không tạo lại khi điều hướng; mở lịch sử thành công. Không thay cho kiểm thử chuột/canvas và tải nhiều trang trên trình duyệt thật.

Chạy lại bằng `python -m streamlit run app.py`. Muốn đo tiếp: cùng bộ 1/5/10 ảnh, tách cold/warm, ghi working set/peak của cả app và worker cùng thời gian chuyển trang/OCR/ZIP. Kết quả lưu cục bộ trên đĩa không tự chiếm hết RAM; RAM tăng chủ yếu khi nạp/giữ chúng trong phiên hoặc cache.

## 10. Ảnh đề thi mới: viền dòng trắng gây chuỗi rác — 24/12

Nguồn người dùng gửi: `c787c0e3-f2c6-4341-9012-8b2c2b4f3eab_scan.png`, 1053×1368. Đọc trực tiếp cùng PNG qua bước chuẩn bị OCR hiện tại, dùng nhánh Việt/model mặc định: **TXT tái hiện đúng nội dung tải xuống**, có 36 khung dòng. Không sửa code sản phẩm hoặc model trong lượt chẩn đoán.

Phép thử tách yếu tố:

1. Cùng ảnh và cùng khung, đổi model hiện tại sang vie_best gốc vẫn ra nhiều chuỗi rác: không đủ cơ sở nói riêng fine-tune làm hỏng ảnh này.
2. Cùng ảnh chuẩn bị nhưng đọc cả trang bằng PSM 6 cho chữ dễ đọc hơn nhiều; tuy nhiên phần đầu có hai khối có thể bị ghép ngang, nên không chọn ngay PSM 6 toàn trang thay pipeline bố cục.
3. Với ba crop dòng, giữ đúng pixel vùng lõi, model hiện tại và PSM 7; chỉ thay viền: trắng 12 px / không viền / viền màu trung vị pixel mép. Không dùng nhãn hay chọn bằng confidence để triển khai.

| Dòng | Viền trắng hiện tại | Không viền |
| --- | --- | --- |
| Tên trường | `iBATHGCBACHKIHOA HA NỔI` | `ĐẠI HỌC BÁCH KHÔA HÀ NỔI` |
| Đầu mục A | `EE7TNEGEGRPUE§U GftEm…` | `A- Tạu lập cơ sử dữ liệu có tến…` |
| Điểm | `ng aămỹ` | `(2 điểm)` |

Các crop thực đã xem giữ được nét chữ. **Viền trắng quanh nền giấy xám là yếu tố làm đầu ra sai nặng ở ba dòng này**; nó tạo biên sáng/tối không có trong dòng gốc và tác động đến xử lý ảnh nội bộ của Tesseract. Chưa cô lập cụ thể toàn bộ tác động trong nhị phân hóa/phân đoạn của Tesseract. Viền màu nền cũng tốt hơn viền trắng trong các mẫu nhưng không phải lúc nào tốt nhất. Kết quả không viền vẫn còn sai `KHÔA/NỔI`, `Tạu/cơ sử…`; ảnh nhìn đọc được nhưng nét thực tế vẫn mềm và nền không đều. Không kết luận bỏ viền sẽ giải quyết hết dấu hoặc tốt hơn trên mọi tài liệu.

Hướng sửa có cơ sở: kiểm thử chính sách viền theo nền dòng hoặc bỏ viền trên nền tối/xám, giữ nhánh hiện tại làm đối chứng. Trước áp dụng phải chấm lại sáu trang cũ cùng ảnh đề mới có nhãn được duyệt, đo ký tự/dấu và lỗi mới. Nhánh chuẩn hóa heading cũng đang giả định có viền 12 px, cần sửa đồng bộ nếu đổi chính sách; không chỉ xóa một dòng `copyMakeBorder`. Đây là phát hiện mới, **chưa deploy**.

Bằng chứng tại `artifacts/history/ocr/exam_audit_20261224/`: `summary.json`, `line_border_results.json` đều hoàn tất; `default/base.json`, TXT dòng/toàn trang và `probe_<dòng>_<kiểu_viền>.png`. Không có nhãn chuẩn cho toàn đề nên chưa báo CER/% chính xác. Lượt app còn ghi lỗi quyền truy cập khi thay `metadata.tmp → metadata.json`; đó là lỗi lưu riêng, không giải thích chuỗi OCR vì chạy ngoài UI đã tái hiện đúng TXT xấu.

## 11. Áp dụng sửa viền theo nền, giữ kết quả cũ — 25/12

Theo yêu cầu đổi sang cách đọc được tên trường ở ảnh đề thi. Không đổi model, PSM, khung dòng hay scanner. Sửa `ocr/vietnamese.py → prepare_line_border`, gọi trước Tesseract; `normalize_heading_crop` nhận số pixel viền thật để không cắt nhầm 12 px vào chữ khi crop không viền.

**Thuật toán:** với ảnh OCR màu, tính `M_page=median(gray(image))`. Với từng dòng nắn màu, lấy lõi bên trong viền nhân tạo 12 px và tính `M_edge=median(gray(pixel trên bốn cạnh lõi))`. Nếu `M_page<180` và `M_edge<180` thì dùng nguyên pixel lõi, không viền; ngược lại giữ crop có viền trắng như trước. Quyết định trước OCR, không dùng đáp án hoặc chọn theo confidence. Không tăng tương phản/làm trắng/nối thêm chữ.

Ngưỡng 180/255 là quy tắc ảnh thận trọng được chọn trong quá trình phát triển sau khi xem mức nền và hồi quy trên mẫu đã biết, không phải ngưỡng chuẩn hoặc được chứng minh tổng quát. Trang cũ có median 190–198, đề mới 141; các mép dòng của đề mới 124–164. Tài liệu mới khác ánh sáng vẫn cần kiểm tra.

**Đã loại cách bỏ viền quá rộng:** lượt `artifacts/history/ocr/line_border_fix_20261225/results.json`, dùng chênh trắng–mép >32, bỏ viền mọi dòng của sáu trang: lỗi ký tự 115→113 nhưng lỗi từ 90→104; Trang1 11→21, Trang5 21→31. Không dùng cách này làm mặc định.

**Cách áp dụng có điều kiện:** `artifacts/ocr/line_border_gray_20261225/results.json`, `complete: true`, cùng ảnh/khung/hash model:

| Mẫu | Trước → sau |
| --- | --- |
| Trang1–6, lỗi ký tự | 11/35/16/23/21/9 → giữ nguyên |
| Tổng lỗi ký tự / lỗi từ | 115/90 → 115/90; không có dòng nào đổi chữ |
| Đề thi | 36 dòng được đọc lại không viền; tên trường bỏ được chuỗi `iBATHGC…`; `(2 điểm)` thay `ng aămỹ` |

Kết quả nguyên văn tên trường vẫn là **`ĐẠI HỌC BÁCH KHÔA HÀ NỔI`**, chưa đúng hoàn toàn `KHOA/HÀ NỘI`. Các từ khác còn sai và có chuỗi lỗi ở cuối trang; không nói đã giải quyết hết nhận dạng tiếng Việt. Không có nhãn toàn đề được duyệt nên không đưa phần trăm chính xác. Nhãn sáu trang vẫn là nhãn tạm, cùng một tài liệu đã xem, không phải test độc lập.

Đã chạy pipeline thật với `input_type=scan`, không scan lại PNG người dùng gửi. Đầu ra mới: `data/processed/ocr_border_20261225/de_thi/scan.png`, `text.txt`, `ocr.json`, `metadata.json`. Giữ kết quả cũ để đối chiếu. `recognition_preparation.line_border` ghi mức nền, ngưỡng và số pixel viền từng dòng. Sau cập nhật cần khởi động lại app rồi OCR lại; mở lịch sử cũ vẫn trả TXT cũ.

141 kiểm thử tự động đạt. `pipeline_check.json` xác nhận worker tái sử dụng mà UI gọi trả đúng TXT như pipeline mới trên ảnh đề thi; model/hash không đổi. Phép này kiểm tra backend, không thay cho kiểm thử thao tác canvas trên trình duyệt.

## 12. Đo tỷ lệ lỗi của ảnh đề thi — nhãn tạm 25/12

Theo yêu cầu tự kiểm tra, đã chép nội dung từ ảnh bằng quan sát sau khi dự đoán được lưu; **bản chép do AI thực hiện, chưa có người duyệt độc lập**. Giữ 36 vùng chữ, gồm tên trường, đề, câu hỏi và ba dòng lược đồ. Không chép số lượng dấu chấm điền họ tên và nét kẻ trang trí; giữ `&&&`. Dấu ngoặc kép, vài dấu câu và chuỗi tên CSDL cần đối chiếu ảnh gốc độ phân giải cao trước khi dùng làm điểm báo cáo chính thức. Không dùng bản chép để sửa/chọn đầu ra OCR.

Chuẩn hóa NFC/khoảng trắng, giữ hoa/thường/dấu câu. WER dùng các đơn vị tách bằng khoảng trắng (với tiếng Việt không tương đương hoàn toàn từ ngôn ngữ học). Đã xác minh ảnh OCR, polygon và hash model hai lượt giống nhau.

| Cách chấm | Trước sửa viền | Sau sửa viền |
| --- | ---: | ---: |
| TXT xuất cuối so với thứ tự đọc tham chiếu — CER | 714/1.552 = 46,01% | 225/1.552 = 14,50% |
| TXT xuất cuối — WER | 260/305 = 85,25% | 122/305 = 40,00% |
| Cộng lỗi từng dòng đã ghép đúng vùng — CER | 687/1.517 = 45,29% | 175/1.517 = 11,54% |
| Cộng lỗi từng dòng — WER | 259/305 = 84,92% | 111/305 = 36,39% |

Hai cách có mẫu số ký tự khác nhau do cách chấm từng dòng không tính khoảng trắng nối giữa các dòng. Không lấy hiệu số làm số lỗi bố cục chính xác: căn chỉnh Levenshtein thay đổi khi thứ tự thay đổi. TXT cuối còn đưa Họ tên/Mã SV lên trước tiêu đề đề thi; lỗi nhận dạng vẫn chiếm phần lớn và không thể sửa chỉ bằng đổi thứ tự đọc.

Ví dụ còn sai ảnh hưởng nghĩa: `60 → 50 phút`, `365 → 165 ngày`, `3 → 1 phòng`, `NGAYBATDAU → NGAYHATDAU`, `≤ → =/#`, ngoài các cặp dấu `ê → ế`, `à → ã`, `Đ → D`. Dòng tên trường còn `KHOA/NỘI → KHÔA/NỔI`. Kết quả tốt hơn nhiều so với bản chuỗi rác, nhưng **chưa đủ tốt để tin nội dung mà không rà lại**. Không suy từ CER thành tỷ lệ đúng toàn tài liệu hay chất lượng toàn dự án.

Bằng chứng: `artifacts/ocr/exam_error_audit_20261225/reference_provisional.json`, TXT tham chiếu theo nội dung, `results.json` (`complete: true`), `line_errors.csv`, `confusions.csv`. Các file chỉ chấm dự đoán đã có, không chạy/sửa model, scanner hay bố cục. Chưa cập nhật báo cáo chính.

## 13. Đối chiếu 13 thay đổi chưa commit với bản đã push — 25/12

Đã chạy lại bộ đọc Việt từ commit `1d6b9f7` và bộ đọc đang sửa trên **cùng bảy ảnh OCR đã lưu, polygon và hash model**. Dùng module bản cũ riêng trong artifacts, trỏ cùng trọng số hiện tại; không checkout/reset file làm việc. Cả hai dùng cùng bố cục đang có. Đây là so riêng bộ đọc, không trộn tác dụng của ảnh scan khác nhau.

| Ảnh | Lỗi ký tự: bản đã push | Lỗi ký tự: bản đang sửa |
| --- | ---: | ---: |
| Trang1 | 12 | 11 |
| Trang2 | 35 | 35 |
| Trang3 | 16 | 16 |
| Trang4 | 23 | 23 |
| Trang5 | 21 | 21 |
| Trang6 | 9 | 9 |
| Tổng sáu trang cũ | 116 | 115 |
| Đề thi mới | 714 | 225 |

Sáu trang: CER 1,0744% → 1,0651%; WER 3,8789% → 3,8363%. Chỉ sửa thêm một ký tự ở tiêu đề Trang1; các trang còn lại không đổi. Đề thi: CER 46,0052% → 14,4974%, WER 85,2459% → 40%; nhãn là bản chép nhìn ảnh do AI tạo, còn tạm. Không có ảnh tăng lỗi trong bảy mẫu này; không suy ra mọi dữ liệu khác đều tốt hơn.

Sửa crop được kiểm chứng riêng từ audit hoàn tất: mã `content_scan.py` trước khớp bản GitHub sau khi chuẩn hóa LF/CRLF, mã sau khớp file đang sửa, cùng danh sách ảnh/hash nguồn. Giữ đủ hộp từ FUNSD 1.578 → 1.583/1.583 trên tám trang; năm hộp thêm là mã dọc ở lề. Cùng 10 ảnh chụp vẫn được chấp nhận, ba ROI âm vẫn bị từ chối. Đây là audit dùng bằng chứng chữ cache, **không phải lượt OCR hoặc đo tốc độ mới**.

Kết luận về các file chờ: giữ sửa `vietnamese.py`, `content_scan.py`, mô tả phương pháp và kiểm thử tương ứng vì có bằng chứng. Công cụ fine-tune/tạo mẫu phục vụ nghiên cứu/tái hiện, **không trực tiếp tạo ra cải thiện đang dùng**; các trọng số công khai mới vẫn chưa deploy. Tài liệu ghi kết quả, không đổi đầu ra. Chưa chạy lại toàn FUNSD/RDTAG/SmartDoc hoặc tài liệu độc lập.

Kết quả: `artifacts/history/ocr/pending_changes_compare_20261225/results.json` và `summary.json`, đều `complete: true`. TXT nguyên văn hai bản từng trang trong các thư mục `committed/`, `working/`.

![Bảng đối chiếu bản đã push và bản đang sửa](../artifacts/history/ocr/pending_changes_compare_20261225/comparison.png)

[TXT đề thi trước/sau dưới dạng ảnh](../artifacts/history/ocr/pending_changes_compare_20261225/de_thi_txt.png) · [TXT Trang1 trước/sau](../artifacts/history/ocr/pending_changes_compare_20261225/Trang1_txt.png). Chỉ xuống dòng vừa khung, không sửa chữ để minh họa.

## 14. Nội dung bổ sung tiếp

Ghi thêm từng vấn đề theo thứ tự: hiện tượng → nguyên nhân đã kiểm chứng → phương pháp sửa → kết quả trước/sau → giới hạn còn lại.
