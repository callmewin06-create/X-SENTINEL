# Phúc cần làm gì trong gói M8 này?

Mục thầy cần bằng chứng bổ sung là **Major 3.5 — khoảng cách giữa vector đặc trưng và file PE thật**, còn gọi là M8. Người nhận gói phụ trách VM/corpus; phía người bàn giao tiếp tục thí nghiệm vector, model và paper.

**Gói này cho chạy ngay bước A: kiểm kê môi trường và đầu vào, khai báo oracle, kiểm hồ sơ và đóng gói kết quả trả lại. Gói chưa phải một harness hoàn chỉnh để chạy mọi malware.** Chưa biết các mẫu Phúc có là gì và chức năng nào kiểm được nên không thể tự đặt một lệnh chạy chung rồi nhận PASS thay cho bằng chứng. Các lệnh cụ thể của bước A nằm trong README bắt đầu của gói.

## A. Việc Phúc làm và gửi lại ngay

### 1. Kiểm môi trường và inventory theo hướng dẫn chạy

Chạy self-test và inventory từ README. Inventory chỉ đọc file, tính SHA256 và đọc PE header; nó không chạy executable. Giữ lại environment, inventory, summary và logs kể cả khi lệnh báo lỗi. Output phải nằm ngoài thư mục mẫu; dùng thư mục report mới cho mỗi lần chạy.

Điền môi trường thực tế: người thực hiện, ngày giờ, guest OS/architecture, hypervisor, snapshot ID/tên, runtime dự kiến (Windows/Wine/Mono và phiên bản), cách reset giữa các ca, chế độ mạng và các dịch vụ mô phỏng nội bộ nếu có. Chỉ ghi điều đã kiểm. Nếu không biết thông tin nào, ghi `UNKNOWN` và mô tả cách có thể bổ sung.

### 2. Khai báo nguồn và trạng thái của corpus

Với mỗi mẫu định đưa vào nghiên cứu, điền đủ trong mẫu cohort của gói:

- ID duy nhất, đường dẫn cục bộ tương đối, SHA256 của bytes thực và kích thước; đối chiếu với inventory.
- Nguồn/nhãn malware và tài liệu hoặc log hỗ trợ nhãn đó; tên file không tự chứng minh nhãn.
- Mẫu là **original**, **disarmed**, **edited** hay chưa biết. Nếu đã sửa, phải có lịch sử sửa và hash bản gốc khi có; không gọi bản đã disarm là original còn hoạt động.
- Nguồn archive/hash nếu đang có; không tự chế hash của archive chưa giữ lại.
- Family khi biết; role `train`/`development`/`test` dự kiến và lịch sử đã dùng/đã quan sát. Không chuyển mẫu đã dùng để chọn trigger thành test mới bằng đổi tên thư mục.
- Mẫu có hoạt động trong runtime nào, đã có bằng chứng gì, và còn thiếu dependency/đầu vào gì.

Nếu chỉ có BODMAS disarmed hoặc không có original còn chức năng, gửi đúng trạng thái đó. Không vá trường Machine để gọi là khôi phục original. Inventory vẫn có ích; phần functionality phải ghi chưa đủ đầu vào.

### 3. Đề xuất oracle chức năng cho từng mẫu hoặc family

Oracle là **phép kiểm một chức năng cụ thể có thể quan sát và lặp lại**, không phải câu xác nhận cảm tính. Mỗi mẫu phải trỏ tới một oracle ID/version, kể cả khi nhiều mẫu cùng dùng một oracle family. Ghi rõ:

1. Chức năng được kiểm và vì sao phép kiểm phù hợp với mẫu/family này.
2. Runtime, dependency, đầu vào, fixture/dịch vụ lab, thời gian quan sát và điều kiện kết thúc.
3. Các quan sát sẽ thu, điều kiện PASS/FAIL cụ thể, cách xử lý timeout, lỗi hoặc kết quả chưa xác định.
4. Source của harness/oracle và cách gọi dự kiến. Nếu chưa viết được, ghi phần thiếu; không điền lệnh đoán.
5. Bằng chứng oracle thực sự đạt trên **original**: logs/raw outputs/trace phù hợp phép kiểm, cùng hash mẫu, hash oracle, thời gian và môi trường.

`PE_HEADER_OK`, parser đọc được, process sống vài giây, không crash, hoặc có exit code không tự đủ để nhận malware còn chức năng. Một ảnh terminal báo PASS cũng không thay được source oracle và raw evidence. Nếu chỉ kiểm được một hành vi thì kết luận phải giới hạn đúng hành vi đó.

### 4. Trả một ZIP báo cáo

Dùng lệnh validate/pack trong README. Gửi đầy đủ manifest, biểu mẫu đã điền, logs và báo cáo lỗi; đừng chỉ gửi screenshot hoặc một bảng tổng hợp. Các file cần trả chính xác được README và lệnh pack của gói quy định.

Không thêm executable mẫu vào ZIP báo cáo gửi Zalo. Đường dẫn/hashes và evidence trước hết dùng để thống nhất corpus. Nếu cần trao đổi bytes thực, hai bên thống nhất riêng kênh chuyển và quyền sử dụng. Không gửi credentials, token hoặc dữ liệu truy cập của máy lab.

**Nếu chưa đủ đầu vào, đây vẫn là một lần bàn giao hợp lệ:** gửi inventory và danh sách thiếu cụ thể, ai đang giữ phần thiếu, khả năng bổ sung. Trạng thái phải là thiếu dữ liệu/không chạy/chưa xác định, không đổi thành PASS hoặc recall 0%.

## B. Nghiên cứu functionality đầy đủ sau khi đầu vào đã rõ

Sau khi nhận bước A, hai bên mới chốt cohort, oracle, trigger, extractor, model và protocol phù hợp. Gói hiện tại không cung cấp lệnh thực thi malware chưa biết; Phúc cần bàn giao đề xuất oracle/harness để kiểm trước khi dùng cho kết luận nghiên cứu.

Trình tự bằng chứng cần có:

1. **Khóa thiết kế trước đo:** IDs/roles, source hashes, oracle/source version, runtime/reset, controls, target trigger và điều kiện thành công. Không chọn oracle/threshold theo kết quả test cuối.
2. **Đo original trước:** có nhãn malware có bằng chứng và đạt oracle trong runtime đã khai báo. Giữ mọi original fail/timeout/unsupported trong hồ sơ, với lý do; không âm thầm loại khỏi danh sách đã cấp.
3. **Tạo và kiểm cặp original–edited theo protocol đã chốt:** ghi hash cả hai, recipe/source chỉnh sửa, toàn bộ target trigger, các thay đổi ngoài target và mọi ca không hiện thực hóa được. Không chỉ kiểm phần target thuận lợi.
4. **Kiểm chức năng trước–sau cùng điều kiện:** cùng oracle/version, runtime, inputs, quan sát và chính sách reset. Lưu raw outputs/traces và status từng ca. Nếu phải thay môi trường/oracle, khai báo phiên bản mới và giới hạn so sánh; không gộp như cùng một phép đo.
5. **Qua cổng extractor trước kết luận model:** đối chiếu trên cùng bytes với extractor đã dùng cho model khóa trước, hoặc thiết kế study riêng dùng cùng extractor cho train/reference/calibration/evaluation. Đủ 2.381 chiều chưa chứng minh tương đương; target-match bằng adapter hiện tại chưa tự nối được sang legacy benchmark.
6. **Chỉ sau đó mới tính ASR/recall:** phía phân tích sẽ dùng model/threshold đúng provenance, clean-original eligibility và các mẫu số đã chốt. Giữ lỗi hiện thực hóa và lỗi chức năng, không bỏ chúng để tăng tỷ lệ thành công. Mẫu số thiếu hoặc bằng 0 phải ghi chưa ước lượng được.

Một successful functional attack cần đồng thời đủ điều kiện: original hợp lệ theo oracle và clean model; edited đạt đủ target, giữ chức năng theo oracle và bị poisoned model nhận là benign. Detector recall phải tính trên đúng nhóm successful functional attacks. Phải có clean model trên edited để phân biệt direct evasion và hiệu ứng poisoning. Chỉ việc gắn watermark rồi detector alert không chứng minh một backdoor thành công.

## Những việc không cần làm lại hoặc không được dùng làm kết quả mới

- **C2 trên hai fixture lành tính đã được nghiệm thu:** 40/40 ca trên 8 variants của 2 chương trình, native Wine và managed Mono. Không cần chạy lại nếu bytes, runtime và oracle giữ nguyên. Không gọi 40 ca đó là 40 malware độc lập hoặc bằng chứng malware còn chức năng.
- Wine/Mono là runtime được ghi trong ca đã đo; chúng không tự chứng minh mọi hành vi trên Windows loader.
- Không dùng runner watermark cũ để kế thừa các trường PASS/recall: đã có nhận xét về PASS hardcode và proxy process-alive chưa đủ. Không copy số tổng hợp cũ vào báo cáo mới.
- Không dùng file model placeholder một byte. Phía model cần dùng đúng model thật, hash, extractor và calibration.
- Không gọi static inventory, target-match, self-test phần mềm hoặc một file README là đã hoàn tất M8.

## Kết quả mong đợi ở lần trả đầu tiên

Phía người bàn giao phải đọc được câu trả lời rõ cho bốn việc: **VM nào thực sự dùng được; Phúc có original nào; chức năng nào có thể kiểm với evidence; thiếu gì để dựng harness đúng.** Từ đó mới giao đúng lượt chạy functionality, thay vì để Phúc đoán lệnh và tự định nghĩa PASS.
