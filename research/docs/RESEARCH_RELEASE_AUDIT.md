# Audit nghiên cứu sau merge

CLI `scripts/audit_research_release.py` dùng hai root độc lập: source-root chứa `src`, `scripts`, `configs`; artifact-root chứa `data`, `outputs`. Không có train, inference, database access hoặc thực thi binary trong ba mode audit.

Từ workspace hiện tại, dùng Python môi trường nghiên cứu (NumPy 1.26.4, LightGBM 4.6.0, scikit-learn 1.6.1). Không dùng môi trường V3 NumPy 2.

```powershell
& '.venv/Scripts/python.exe' research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/jstis_self_service_<run>/preflight --mode preflight
& '.venv/Scripts/python.exe' research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/jstis_self_service_<run>/saved --mode saved-evidence
& '.venv/Scripts/python.exe' research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/jstis_self_service_<run>/triggers --mode trigger-invariants
```

Thay `<run>` bằng tên thực. Output phải mới; không trỏ vào source/data hoặc evidence cũ. Namespace `jstis_self_service_` cho phép thêm thư mục kết quả con, nhưng không ghi đè thư mục đã tồn tại. Khi chạy từ working directory khác, truyền các đường dẫn tuyệt đối đã quote. Không thay input path trong manifests bằng dữ liệu khác chỉ để audit qua.

## Các mức kiểm chứng

- Preflight: versions, file/manifest presence và tài nguyên; PASS không có nghĩa toàn bộ evidence đã kiểm.
- Saved-evidence: riêng study EMBER ngày 09/11/2026; kiểm 48 attempt records, 240 method records, masks/count/n/strict thresholds và recorded hashes. Không chạy lại learner hoặc prediction, không xác thực timestamp bên ngoài.
- Trigger-invariants: inventory 54 frozen + 36 static + 12 adaptive endpoints; canonicalize theo schema fingerprint và targets float32. Chỉ kiểm necessary constraints có preconditions. Output có endpoints CSV, unique-spec CSV, JSON chứa từng rule/evidence và manifests. Không dùng số endpoint làm số trigger độc lập.

`HARD_CONTRADICTION` nghĩa mâu thuẫn dưới giả định conforming Windows PE và extractor đọc đúng các raw coordinates được target. `UNRESOLVED_REALIZATION` chưa có construction; `NO_CONTRADICTION_FOUND` không chứng nhận khả thi. `NOT_APPLICABLE` ở cấp rule là thiếu preconditions. Histogram/hash và cross-view changes không tự là impossibility proofs. Những file parser lỗi hoặc is_pe=0 cần phân tích riêng. Nguồn cấu trúc: [Microsoft PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).

## Chạy smoke tests

Từ thư mục `research`, với môi trường đã có dependencies:

```powershell
& '../.venv/Scripts/python.exe' -m pytest tests/test_trigger_invariants.py -q
```

Trong gói audit riêng, chạy `python -m pytest tests/test_trigger_invariants.py -q` tại root gói. Tests dùng synthetic targets và metadata tạm; không cần corpus, không chạy malware. Smoke PASS chỉ xác nhận các hành vi được test. Full saved-evidence mode cần corpus arrays, model/score/lock artifacts tương ứng ở artifact-root, vốn không có trong Git và không nằm trong gói code nhỏ.

Source audit mới nằm cạnh source đã khóa; không sửa lại các file runner/evaluator cũ để khớp hashes. Gói source mới phải giữ nguyên các assets/license đi kèm. Đây là gói tái lập cục bộ, chưa được coi là anonymous repository đã xuất bản.
