# Phúc: gói bàn giao M8 / Major 3.5

Ngày soạn: 28/11/2026. Mục tiêu: lấy đúng thông tin VM, corpus gốc và tiêu chí kiểm chức năng để tiếp tục phần file thật theo góp ý thầy. Phúc chạy trong VM của Phúc rồi gửi lại **một ZIP báo cáo**.

Gói hiện tại chạy được ngay phần kiểm kê tĩnh và đóng báo cáo. Nó không chạy malware, không sửa PE, không đo ASR/recall và không chứa model/malware. Phần kiểm chức năng đầy đủ cần oracle riêng cho mẫu mà Phúc đang có; công việc và điều kiện nghiệm thu ở `02_CONG_VIEC_M8_VI.md`. Nếu chưa có đầu vào, gửi ZIP với lý do thiếu, không tự điền PASS.

## 1. Chuẩn bị

- Giải nén toàn bộ gói, mở terminal tại thư mục có `handoff.py` và file này. Không chạy từ bên trong cửa sổ ZIP.
- Dùng Python 3.8 trở lên. Không cần pip, quyền admin, GPU hoặc tải thêm package để chạy phần kiểm kê.
- Corpus nằm ở thư mục riêng ngoài gói, ví dụ `C:\M8_originals` trong Windows VM hoặc `/home/kali/M8_originals` trong Kali. Đó phải là thư mục file đã có của Phúc; scripts không tải hoặc giải nén corpus.
- Thay đúng đường dẫn corpus trong lệnh bên dưới. Thư mục `../PHUC_REPORT_01` nằm cạnh thư mục gói và phải chưa tồn tại. Mọi output nằm ngoài thư mục gói để giữ manifest nguyên vẹn. Muốn chạy lại, dùng `../PHUC_REPORT_02` cho TẤT CẢ lệnh, giữ lần cũ.
- Chỉ đọc file gốc để kiểm kê. Không bật executable hay thay đổi cấu hình bảo vệ theo hướng dẫn của gói này. Việc chạy mẫu sau đó thuộc quy trình lab cách ly đã thống nhất và oracle đã chốt.

## 2. Lệnh trên Windows VM — PowerShell

Kiểm Python và package:

```powershell
py -3 --version
py -3 handoff.py verify-package --root .
```

Nếu không có launcher `py` nhưng `python --version` chạy được và là Python3.8+, thay `py -3` bằng `python` trong tất cả lệnh. Nếu chưa có Python, ghi blocker `PYTHON_NOT_AVAILABLE` và gửi thông tin OS/VM để xử lý, không tự cài phiên bản ngẫu nhiên.

Kiểm kê corpus (thay `C:\M8_originals` bằng đường dẫn thật trong VM):

```powershell
py -3 handoff.py init --samples "C:\M8_originals" --output "../PHUC_REPORT_01"
py -3 self_test.py > "../PHUC_REPORT_01/evidence/self_test.log" 2>&1
py -3 -m unittest -v test_handoff > "../PHUC_REPORT_01/evidence/handoff_tests.log" 2>&1
```

`init` tạo báo cáo ngay cả khi thư mục mẫu rỗng; nếu chưa có corpus thì tạo một thư mục rỗng rồi trỏ `--samples` vào đó và ghi blocker trong answers; đọc trạng thái in ra. Nếu thư mục đầu vào không tồn tại thì tạo/sửa đúng đường dẫn rồi chạy lại với output mới. Nếu tests lỗi, giữ log, ghi vào `PHUC_ANSWERS.json` rồi vẫn đóng gói báo cáo ở bước5.

Mở hai file để điền:

```powershell
notepad "../PHUC_REPORT_01/PHUC_ANSWERS.json"
notepad "../PHUC_REPORT_01/cohort.csv"
```

## 3. Lệnh trên Kali/Linux

```bash
python3 --version
python3 handoff.py verify-package --root .
python3 handoff.py init --samples "/home/kali/M8_originals" --output "../PHUC_REPORT_01"
python3 self_test.py > "../PHUC_REPORT_01/evidence/self_test.log" 2>&1
python3 -m unittest -v test_handoff > "../PHUC_REPORT_01/evidence/handoff_tests.log" 2>&1
```

Mở `../PHUC_REPORT_01/PHUC_ANSWERS.json` và `../PHUC_REPORT_01/cohort.csv` bằng editor. Không cần sudo/Wine để làm các lệnh này. Kali/Wine không được tự ghi là kiểm bằng Windows loader.

## 4. Phúc phải điền gì?

`PHUC_ANSWERS.json`: điền các trường/mục hỏi đã được script tạo; đặc biệt OS/architecture của guest, tên snapshot, trạng thái mạng lab, nguồn corpus, có còn file gốc hay chỉ disarmed, có log chức năng cũ không, và các blocker. Thông tin snapshot/cách ly do Phúc khai báo, scripts không tự chứng nhận được.

`cohort.csv`: **giữ nguyên** `sample_id`, `original_sha256`, `relative_path`; giữ cả dòng lỗi. Các cột Phúc cần bổ sung:

| Cột | Cách điền |
|---|---|
| `label` | Ghi đúng chữ thường `malware` hoặc `benign` khi có nguồn; chưa biết thì giữ `UNVERIFIED`, không đoán từ tên file. |
| `label_source` | Nguồn/manifest nào chứng minh nhãn; nếu private, mô tả đủ kiểm tra nội bộ. |
| `data_state` | `ORIGINAL_UNALTERED`, `DISARMED`, `ALTERED`, hoặc `UNKNOWN`. Không gọi file đã sửa/disarmed là nguyên gốc. |
| `split_role` | `train`, `development`, `test` nếu role đã chốt có căn cứ; chưa chốt giữ `UNASSIGNED`. Không nhận một role mới là holdout độc lập chỉ vì đổi tên. |
| `oracle_id` | Mã tiêu chí kiểm chức năng, ví dụ một mã do Phúc đặt cho chức năng cụ thể; không lấy tên AV làm oracle. |
| `oracle_description` | Đầu vào, hành vi quan sát mong đợi, runtime, timeout, điều kiện PASS/FAIL và cách lưu log. Chưa xác định thì ghi thiếu ở answers. |
| `original_function_status` | `NOT_RUN`, `PASS`, `FAIL`, `TIMEOUT`, `ERROR`, `BLOCKED_INPUT`. Chỉ PASS khi đã có evidence đúng mẫu. |
| `original_evidence_path` | Đường dẫn tương đối dưới `evidence/` đến JSON kiểm chức năng. Nếu chưa chạy thì để trống. |

Đặt raw logs dạng `.txt/.log/.csv/.json` và source oracle dạng `.py/.ps1/.sh` trong `../PHUC_REPORT_01/evidence/` nếu đã có; xem allowlist thực tế trong CLI. Không đưa EXE/DLL/SYS, pcap/dump, corpus, archive chứa samples hay secrets vào thư mục báo cáo. File lớn/định dạng khác chỉ kê khai và gửi qua kênh riêng được thống nhất sau.

Có evidence chức năng thì xem `templates/ORIGINAL_EVIDENCE_TEMPLATE.json` và `03_EVIDENCE_SCHEMA_VI.md`; template không phải kết quả chạy. Nếu chưa có, hoàn toàn có thể gửi lại một gói báo cáo chưa đủ đầu vào với blocker chính xác.

## 5. Kiểm và tạo ZIP gửi lại

Windows:

```powershell
py -3 handoff.py validate --report "../PHUC_REPORT_01"
py -3 handoff.py pack --report "../PHUC_REPORT_01" --output "../PHUC_GUI_LAI_01.zip"
```

Kali/Linux:

```bash
python3 handoff.py validate --report "../PHUC_REPORT_01"
python3 handoff.py pack --report "../PHUC_REPORT_01" --output "../PHUC_GUI_LAI_01.zip"
```

`RETURNABLE_INCOMPLETE` là báo cáo còn thiếu có thể gửi lại, không phải M8 đã đạt. `INPUTS_READY_FOR_REVIEW` chỉ có nghĩa đủ cấu trúc để người nhận kiểm tiếp. Lỗi hash, sửa ID, path escape hoặc file bị cấm phải sửa nguyên nhân; không bỏ các dòng mẫu thất bại để làm báo cáo xanh. Lệnh pack không ghi đè ZIP cũ.

**Gửi lại người bàn giao file `../PHUC_GUI_LAI_01.zip` qua Zalo**, kèm một câu: guest OS gì, có bao nhiêu original malware có nguồn, và blocker chính là gì. Không gửi executable samples qua Zalo trong gói này.

## 6. ZIP trả lại có những gì?

- `environment.json`, `binary_inventory.csv`, `summary.json`: môi trường và kết quả đọc tĩnh.
- `cohort.csv`, `PHUC_ANSWERS.json`: thông tin mẫu/oracle/VM do Phúc điền.
- `evidence/`: logs/source oracle và JSON chức năng nếu có; giữ cả thất bại.
- Receipt nguồn gói và `VALIDATION.json`, `RETURN_MANIFEST.json`: trạng thái, blockers và hashes do collector tạo.

Người nhận sẽ kiểm hashes, nhãn/nguồn, nguyên gốc/disarmed và oracle trước khi dựng harness theo mẫu cụ thể. Sau đó mới chốt cohort/controls/trigger/extractor và làm original–edited functionality cùng model scoring. Không dùng kết quả kiểm kê hoặc tests phần mềm làm ASR, recall hay chứng nhận malware giữ chức năng.
