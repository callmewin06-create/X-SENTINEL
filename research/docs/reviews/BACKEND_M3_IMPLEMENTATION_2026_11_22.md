# Backend M3 — triển khai cục bộ ngày 22/11/2026

## Phạm vi

Web dùng được nghiên cứu fresh-data M3 đã chốt ngày 10/11/2026. Đây là tích hợp
kết quả và inference, không phải huấn luyện thêm hoặc cải thiện khả năng phòng thủ.
Các trường hợp attacker VMC-aware vượt qua detector và các cấu hình không đạt
confirmation vẫn được giữ. Không suy diễn thành kiểm chứng chức năng malware PE.

## Đã thay đổi

- API catalog giữ nguyên ID của 108 bundle primary cũ và bổ sung 48 profile
  fresh-data: 36 static, 12 adaptive, 40/48 confirmed. Mỗi bundle mới hỗ trợ cả
  Reduced, Full, VMC, TADR, raw-kNN; variant của bundle là `multi_method`.
- `/v1/studies` và `/v1/studies/{study_id}` trả kết quả từng profile, ASR,
  recall/FPR/post-defense ASR, count/n, CP95 pointwise và tổng hợp theo seed.
  Macro là trung bình cell, SD mẫu giữa seed; không gộp ID lặp thành thử độc lập.
  Các kết quả này không được tạo thành AnalysisJob giả.
- Định dạng `xsentinel-jstis-runtime-v1` chứa main model đã train, chỉ model
  Behavioral sạch, reference ranks, ngưỡng khóa, trạng thái raw-kNN dạng NPZ
  không dùng pickle. Không yêu cầu huấn luyện thêm Structural/Metadata models.
- Adapter không sửa công thức hoặc ngưỡng. Một vector được nhân đôi nội bộ rồi
  bỏ dòng lặp để giữ thứ tự cộng số thực như batch đánh giá; cách này khắc phục
  đổi cờ cảnh báo ở điểm bằng ngưỡng. Vẫn dùng strict `score > tau`.
- Lưu study/profile/domain/selector/objective/confirmation/fingerprint và hashes
  vào provenance của kết quả/lịch sử. False confirmation không bị mất thành null.
- Migration cộng thêm `0003_research_scores` cho phép `raw_knn_top32`.
  Không sửa migration 0001/0002; history cũ được đọc từ kết quả đã lưu.
- Dashboard API-mode dùng catalog/ID/demo của server, không cần nạp model cục bộ.
  Có summary M3 mới, mẫu original/triggered, ví dụ FP/missed attack khi có trong
  cache. Nhãn demo phải khớp hash; upload bất kỳ không được tự gán ground truth.
- Compose mount riêng release read-only; không mount toàn bộ corpus huấn luyện.

## Release và mức kiểm chứng

Release nằm tại `outputs/releases/jstis-m3-v1`, khoảng 459 MiB, được Git ignore.
Khi chuyển máy cần chuyển thư mục này cùng source/primary bundles; image không
chứa model/corpus. Release đã publish không được exporter ghi đè. Muốn tạo bản
khác phải dùng `--output` mới và cập nhật root/mount tương ứng.

- 48/48 profile qua parity: 33.900 phép so sánh điểm trên mẫu phủ đều/sát ngưỡng,
  thêm 1.920 kiểm tra điểm/cờ vector đơn sát ngưỡng.
- Kiểm toàn bộ cached count/n của ASR, recall, FPR, paired-new recall,
  unmodified-malware alerts, post-defense ASR; giữ ngưỡng calibration gốc.
- Đây **không phải** tính lại SHAP trên toàn bộ final/calibration. Nếu cần replay
  toàn bộ, chạy exporter với `--full-replay --output <thư mục release mới>`.
- 216 artifact primary trước đó giữ nguyên SHA256.
- 39 test API/scoring/dashboard/provenance/regression passed, không skip;
  XML tại `outputs/backend_acceptance/regression.xml`.
- Đối chiếu trong container Linux cũng pass đủ 48 profile, 33.900 điểm batch và
  1.920 kiểm tra vector đơn, giữ đúng cờ strict-threshold so với cache nghiên cứu.
  Report tại `outputs/backend_acceptance/PLATFORM_LINUX.json`; pack kiểm tra
  `platform_cases.npz` chỉ chứa mẫu coverage/boundary cần cho acceptance.
- Build Compose thành công; dependency layer cache được dùng; `pip check` pass.
- Migration 0003 chạy thật trên PostgreSQL. Trước và ngay sau migration đều có
  168 jobs, 168 results, 914 detector scores; digest nội dung results giữ nguyên.
- Live API→DB→history pass với 10 demo jobs (2 dataset × 5 method): identical
  retry, readback, 409 conflict, 404 bundle lạ, 422 sai dimension/method, PDF.
  Sau acceptance có 178 jobs/results, 924 scores. Toàn bộ 168 results cũ vẫn
  giữ digest. Không xóa volume hoặc tự commit/push.
- Image bàn giao cuối đã được chạy lại; cả 10 demo jobs vẫn đọc được sau khi
  recreate container. Backend/dashboard/PostgreSQL healthy, migrate exited 0.

## Bằng chứng và chạy lại

Cập nhật UI sau phản hồi ảnh chụp: Giới thiệu đọc catalog API để hiển thị
48 cấu hình M3 mới/108 bundle archive riêng; sửa tương phản link GitHub,
opacity caption, mũi tên dropdown và bỏ khoảng trống divider trong menu.
23 test UI/scoring liên quan passed (`UI_FIX.xml`); kiểm tra thêm bằng trình
duyệt thật. Các sửa này không thay đổi detector/ngưỡng hoặc dữ liệu lịch sử.

Trong `outputs/backend_acceptance` có `DB_BEFORE.json`,
`DB_AFTER_MIGRATION.json`, `DB_AFTER_ACCEPTANCE.json`, `LIVE.json`,
`PLATFORM_LINUX.json`, `RESTART.json`, `regression.xml`, `BUILD.log` và backup
`pre_backend_20261122.dump`.
Backup chứa dữ liệu database, chỉ giữ nội bộ.

Từ PowerShell tại root project:

```powershell
docker compose ps
docker compose logs --tail=40 backend
```

Web: <http://localhost:8501>. API: <http://localhost:8000/docs>.
Trong Nghiên cứu chọn đợt `M3 fresh-data · 10/11/2026`.

Kiểm release không huấn luyện lại:

```powershell
.venv\Scripts\python.exe scripts/export_jstis_runtime.py
```

Kiểm tích hợp lại (mỗi lần thành công tạo thêm 10 demo jobs):

```powershell
.venv\Scripts\python.exe scripts/verify_research_service.py --base http://localhost:8000
```

Sau khi sửa source, build rồi up; giữ nguyên volume lịch sử:

```powershell
docker compose --progress plain build
docker compose up -d --no-build --wait --wait-timeout 90
```

Không dùng `docker compose down -v`. Không tự đổi ngưỡng theo final hoặc diễn
giải 1% calibration thành bảo đảm FPR tương lai. Bản này chưa được push/deploy
lên máy từ xa và không thay thế phần manuscript/layout nộp báo.
