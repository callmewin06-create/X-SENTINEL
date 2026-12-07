# Kết quả triển khai đợt 1 JSTIS

## Kết luận

Đã hoàn tất audit tĩnh trigger và giao diện kiểm saved evidence sau merge. Có module/tests/source package và đã chạy trên artifacts cục bộ. Đây là hoàn tất A0/A1/A2 trong phạm vi audit cục bộ, chưa phải hoàn tất thí nghiệm Reduced-aware, sanitization, extractor parity hay anonymous release trên mạng.

Không sửa bytes runner/evaluator khoa học cũ, models, scores, locks hoặc threshold. Không training/inference, thực thi PE, sửa database, push hoặc upload. Paper review đã bàn giao vẫn là phiên bản cũ; kết quả audit mới này chưa được ghép vào paper.

## Kết quả tĩnh thực tế

| Nhóm | Theo logical endpoints | Theo unique specifications |
| --- | ---: | ---: |
| Có hard contradiction dưới assumptions đã nêu | 18 | 6 |
| Construction chưa được xác lập | 50 | 36 |
| Chưa tìm thấy contradiction theo rules hiện có | 34 | 15 |
| Tổng | 102 | 57 |

102 endpoints gồm 54 frozen, 36 static và 12 adaptive winners. Fingerprint dùng schema fingerprint và sorted index/value float32. 57 không phải số model, số source files hay số attack độc lập.

Sáu specifications có contradiction gồm ba trường hợp file-size/section-table floor và ba trường hợp section subset vượt giới hạn conforming Windows image. Các flags hash/histogram/cross-view được giữ ở nhóm unresolved. Không tái khẳng định claim 63/102 impossible từ ZIP. Các rules chỉ nói về conforming image với các raw features được faithfully parsed; không phải mọi malformed parser artifact. Không-contradiction không chứng nhận feasibility hoặc functionality.

Kết quả từng endpoint, từng specification, từng rule/evidence và input hashes nằm tại `outputs/jstis_self_service_2026_11_26/packaged_trigger_audit/` (`REPORT.json`, `endpoints.csv`, `unique_specs.csv`).

## Source đã thêm

- `research/scripts/audit_research_release.py`: CLI với source-root, artifact-root, fresh output và ba audit modes.
- `research/src/xsentinel/revision/trigger_invariants.py`: inventory/canonicalization, preconditions và semantic rules.
- `research/src/xsentinel/revision/saved_evidence_audit.py`: adapter kiểm saved scores/locks từ lượt audit độc lập, bỏ hardcode layout; thêm kiểm runner code hash.
- `research/tests/test_trigger_invariants.py`: synthetic and failure-path tests.
- `research/docs/RESEARCH_RELEASE_AUDIT.md`: môi trường, lệnh chạy, phạm vi PASS và giới hạn.

## Kiểm chứng

- 13 tests passed trên source workspace và source package riêng.
- Preflight đúng môi trường NumPy 1.26.4, LightGBM 4.6.0, scikit-learn 1.6.1.
- Saved-evidence audit: 4.737 assertions, 1.399 hash comparisons trên 1.301 unique files; 48 attempt records, 240 method records, 216 frozen-primary files và 927 locked artifacts không có mismatch.
- Chép source sang đường dẫn khác có Unicode/spaces, giữ artifact-root bên ngoài: scientific counters và role summaries giống nhau; full saved-evidence PASS. CLI từ working directory package khác workspace cũng audit đúng 102/57 inventory.
- Negative integration check: chỉ thêm bytes vào bản copy runner làm audit FAIL đúng sáu runner-hash checks. Source/evidence gốc không đổi. Missing input, path escape, schema mismatch, duplicate target và output collision có kiểm tra từ chối; lỗi không được báo PASS.
- Có một lỗi indent trong adapter mới ở lượt build trung gian; đã sửa, chạy lại tests và cả hai full audits thành công. Các reports FAIL trung gian được giữ, không thay bằng PASS.

Reports hoàn tất dùng `release_saved_audit_v2/REPORT.json`, `release_portable_saved_audit_v2/REPORT.json`, `packaged_trigger_audit/REPORT.json`. `tamper_expected_fail/REPORT.json` là negative check có chủ đích. Các thư mục không có hậu tố release là lịch sử phát triển, không thay trạng thái nghiệm thu.

## Gói bàn giao

`outputs/jstis_self_service_2026_11_26/X_SENTINEL_Audit_Release_Stage1.zip` chứa source/configs, runner/evaluator cần kiểm hash, requirements, tests, hướng dẫn và SHA256 manifest. Source đã khóa được giữ nguyên bytes; gói không có `.venv`, corpus, models lớn hoặc database dumps.

Gói nhỏ có thể chạy synthetic tests khi dependencies sẵn có. Full-evidence mode vẫn cần cung cấp đúng artifact-root chứa data/model/score/lock files cũ. Không gọi source-only smoke package là reproduction đầy đủ. Chưa audit ẩn danh hoặc công bố remote repository.

## Bước tiếp theo

Đợt B0/B1: kiểm ledger dữ liệu đã sử dụng, chốt threat model surrogate Reduced-aware và data access; đo profile training/embedding một worker. Chỉ sau khi đủ held-out và tài nguyên mới chạy matrix chính thức. Kết quả đợt 1 không tự giải quyết yêu cầu direct Reduced-aware hoặc training-time defense evaluation.
