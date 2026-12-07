# Evidence chức năng gốc — trường hợp Phúc đã có

Đây là hợp đồng dữ liệu để gửi log kiểm được về, không phải một oracle chung cho mọi malware. Nếu chưa có phép kiểm chức năng theo mẫu, để trạng thái NOT_RUN/BLOCKED_INPUT, điền kế hoạch/thiếu gì và gửi lại report trước.

1. Copy `templates/ORIGINAL_EVIDENCE_TEMPLATE.json` vào `../PHUC_REPORT_01/evidence/<sample_id>_original.json`.
2. Thay mọi giá trị trống bằng dữ kiện từ lần chạy thực. `sample_id`, `original_sha256`, `oracle_id` phải khớp `cohort.csv`; khai báo phiên bản oracle/source và runtime thật.
3. Mỗi check có tên, `criterion_kind`, expected, observed và passed. Các loại được validator nhận là phép kiểm hành vi cụ thể, xem danh sách trong `handoff.py`; parser-only, process-alive, exit-code-only không đủ để xác nhận chức năng malware.
4. `raw_logs` chỉ trỏ đến file nằm dưới `evidence/`, kèm SHA256 tính từ bytes thật. Gửi cả source oracle/harness riêng nếu có và ghi cách chạy trong mô tả oracle. Expected phải định trước; không chép observed sang expected sau khi xem kết quả để làm PASS.
5. Với PASS, mọi check phải có observed khớp expected và `passed: true`, có logs tồn tại/hashes đúng. Với FAIL/TIMEOUT/ERROR, giữ evidence và trạng thái thực tế; không đổi thành PASS vì process đã khởi động.
6. Dữ liệu/log cũ phải ghi đúng thời điểm và thiết kế cũ; không backdate thành pre-registered study mới. Dùng cùng bytes/runtime/inputs khi làm cặp original–edited sau này.

PowerShell tính SHA256:

```powershell
(Get-FileHash -LiteralPath "../PHUC_REPORT_01/evidence/sample_original.log" -Algorithm SHA256).Hash.ToLower()
```

Kali/Linux:

```bash
sha256sum "../PHUC_REPORT_01/evidence/sample_original.log"
```

Validator chỉ kiểm cấu trúc, tính nhất quán và hashes. Nó không trực tiếp quan sát VM, không xác minh độc lập nhãn mẫu, nội dung log hoặc việc phép kiểm đó đủ chứng minh chức năng. Người nhận còn phải review bằng chứng và phương pháp. Screenshots có thể bổ trợ, không thay raw logs theo mẫu.
