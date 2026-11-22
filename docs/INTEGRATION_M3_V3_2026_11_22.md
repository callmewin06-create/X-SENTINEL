# Tích hợp M3 và V3 trực tiếp trên main

## Nguồn và cách ghép

- Bản cục bộ: `c381422`, M3/UI đã kiểm chứng, có 108 primary bundle và 48
  fresh-data profile. Backup ref: `codex/backup-m3-ui-20261122`; ZIP trước tích
  hợp vẫn ở `output/teacher_system_2026_11_22/`.
- Bản bạn cùng nhóm: `e20e404`, V3 Detection Core + SQL Server + Jev AI.
- Root giữ cấu trúc V3; `research/` giữ runtime/migrations/source M3 và artifact
  triển khai. Các tài liệu/audit M8 cũ cũng được phục hồi trong namespace research.
- Không ép hai schema/migration thành một. Không đổi threshold hoặc công thức
  M3 để khớp M1–M5/fusion DEMO của V3. Không tự coi model V3 DEMO là model mới
  đã train hoặc kết quả nghiên cứu.

## Một hệ thống chạy chung

```text
Web :8501 → menu Phân tích / Lịch sử / Nghiên cứu / Platform V3
                  |
Gateway :8000 ----+---- /research/* → M3 API → PostgreSQL history cũ
                  +---- /*          → V3 API → SQL Server riêng
                                                + Jev AI tùy chọn
```

Compose tích hợp: `docker compose -f compose.yaml up -d --build --wait`.
Compose V3-only ban đầu vẫn ở `docker-compose.yml`; frontend riêng dùng
`frontend/platform.py`. Portal dùng `frontend/app.py` và research UI đã được
thêm mục Platform V3. UI hiển thị ranh giới kết quả DEMO và nghiên cứu.

Để tránh xung đột ABI, M3 dùng image `project-research:integrated` với NumPy
1.26; V3 dùng `project-platform:integrated` với NumPy 2. Portal dùng thư viện
M3 và HTTP gọi cả hai backend; không import model V3 vào process M3.
Namespace research giữ nguyên bytes trong Git để không phá các hash provenance
cũ; riêng shell scripts chuẩn hóa LF. Raw-PE parser V3 được bổ sung dependency
LIEF 0.16.6 nhưng gate raw-PE/scientific của V3 không bị mở tự động.

PostgreSQL vẫn dùng volume `project_primary_history`; SQL Server tích hợp dùng
volume mới `project_platform_mssql`. Không áp migration SQL Server lên history
PostgreSQL hoặc ngược lại. Hai database có lịch sử riêng, không tự gán nhãn hoặc
chuyển đổi evidence cũ.

## Phạm vi vận hành

- API V3: `http://127.0.0.1:8000/docs`.
- API M3: `http://127.0.0.1:8000/research/docs`.
- Health nghiên cứu: `/research/ready`; readiness V3: `/ready`.
- Gateway/dashboard chỉ publish localhost; database và backend nội bộ không
  publish cổng host trong compose tích hợp.
- V3 giữ auth/IDOR/audit guards sẵn có. M3 vẫn là research demo với nhãn/hash
  kiểm chứng, chưa được mô tả thành hệ multiuser có RBAC production.
- Jev AI mặc định tắt. Bật cần LM Studio và cấu hình/model đúng; không tuyên bố
  hoạt động chỉ vì mã nguồn đã được gộp. Jev AI không thay đổi quyết định M3.
- Cache wheel Linux/Python 3.11 là tùy chọn tại `infrastructure/wheels/`, được
  tải từ PyPI và kiểm SHA256; binary không commit. Không có cache thì Dockerfile
  tải dependencies như bình thường. Không nâng phiên bản thư viện của M3.

## Dữ liệu và kiểm chứng

Backup DB trước chuyển Compose nằm tại `backups/git_integration_20261122/`.
Baseline: 179 kết quả PostgreSQL, digest `497a842f5f2fe0e95956ded3c19e7697`.
Các cache dữ liệu train/final lớn vẫn ở `data/` và `outputs/` tại root; không
copy corpus vào image, không tự rerun training. `research/outputs/` chứa bundle
và subset bằng chứng triển khai đã bàn giao trước đó.

Sau khi phục hồi fixture lành, 39 regression tests M3 passed. Hai test mới về
portal/namespace/auth forwarding passed. Báo cáo chi tiết runtime/build và
acceptance nằm trong `outputs/` (local evidence, không commit).

Kết quả kiểm chứng tích hợp:

- V3: 859 tests passed, 44 skipped có lý do (model/dataset gốc, native DB trong
  job offline, LM Studio). Không coi các phần skip là đã kiểm chứng.
- Schema/lifecycle V3: 16/16 tests passed trên SQL Server thật trong database
  riêng `xsentinel_integration_verify`.
- M3: 39/39 regression tests; portal: 2/2 tests chuyển workspace/API.
- Gateway thật: 10 job M3 có prefix `integration-` qua `/research`, kiểm đủ
  save/read/retry/conflict và PDF. Một job V3 `DEMO_ONLY` đã lưu SQL Server,
  đọc history/evidence và từ chối vector sai dimension.
- 179 kết quả PostgreSQL trước gộp giữ nguyên count/digest; 10 job kiểm thử mới
  không bị gộp nhầm vào so sánh. Checksum toàn bộ release M3 không đổi.
- Hai migration runner chạy thành công riêng biệt, hai backend và dashboard
  đã healthy. Jev AI vẫn disabled theo cấu hình, chưa chạy model LM Studio.

Các lỗi portability/verification được sửa trong quá trình ghép: test hardcode
đường dẫn máy Kali; thiếu dependency LIEF; test SQL Server chạy nhầm SQLite;
test fixture ghi vào source tree; scanner đi vào cây đã exclude và nhầm biến
Compose thuần `${VAR}` là mật khẩu. Plaintext/default credentials vẫn bị scan.

ZIP nộp thầy tạo trước lượt gộp là snapshot M3 riêng, không chứa phần tích hợp
V3 mới này. Không ghi đè ZIP đã kiểm chứng hoặc tự push GitHub.

Kiểm tra trực tiếp trên trình duyệt: Platform V3 hiển thị `Backend connected`,
cảnh báo DEMO và vùng nhập token trong phần `Kết nối và xác thực V3`; chuyển về
`Phân tích` mở lại màn hình M3. Ảnh bằng chứng local:
`outputs/INTEGRATED_PORTAL.png`. Hai image đều qua `pip check`; test auth frontend
sau lần chỉnh giao diện cuối cùng cũng passed.

Máy mới cần build image research trước portal (portal kế thừa image research):

```sh
docker compose -f compose.yaml build backend
docker compose -f compose.yaml build platform-migrate dashboard
docker compose -f compose.yaml up -d
```

Các model/bundle bị Git ignore vẫn phải được cung cấp từ snapshot nghiên cứu;
clone source đơn thuần chưa đủ chạy inference M3. Không copy mật khẩu hoặc DB
dump vào Git. Bản tích hợp được chốt trên `main` cục bộ; chưa push lên GitHub.
