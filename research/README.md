# X-SENTINEL — Gói hệ thống để thầy đánh giá, 22/11/2026

Đây là snapshot hệ thống nghiên cứu đã kiểm chứng cục bộ: LightGBM/TreeSHAP,
Streamlit, FastAPI và PostgreSQL; hỗ trợ EMBER2018/V2 và EMBER2024/V3.
Gói lấy bản M3/UI hiện tại của nhóm, không phải bản V3 viết lại trên GitHub.
Không cần train lại để dùng demo hoặc phân tích vector/PE tĩnh.

## 1. Chạy nhanh

Cần Docker Desktop/Engine đang chạy, Docker Compose và Internet để build lần đầu.
Giải nén toàn bộ, mở terminal trong thư mục có compose.yaml.

Windows PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File .\BAT_DAU.ps1
```
Linux/Kali:
```bash
bash bat_dau.sh
```
Script tự tạo mật khẩu ngẫu nhiên trong .env trên máy chạy nếu chưa có; mật khẩu
của nhóm không nằm trong gói. Gói dùng project/image riêng và database mới,
không có sẵn lịch sử phân tích của nhóm. Cổng 8000/8501 cần chưa bị ứng dụng khác dùng.
Lần build đầu có thể mất nhiều phút; không cần cài Python trên host nếu dùng Docker.

Web: http://localhost:8501 — API docs: http://localhost:8000/docs

Chạy thủ công nếu không muốn dùng script: copy .env.example thành .env, thay
POSTGRES_PASSWORD bằng chuỗi hex riêng, rồi chạy:
```bash
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
docker compose -p xsentinel_teacher_20261122 ps -a
```
Dừng nhưng giữ lịch sử: `docker compose -p xsentinel_teacher_20261122 down`.
Không thêm `-v` nếu muốn giữ dữ liệu PostgreSQL.

## 2. Luồng để thầy xem và nhận xét

1. Phân tích → chọn dataset, đợt M3 fresh-data và Reduced/Full.
2. Chọn Dùng mẫu demo. Có reference lành, malware gốc, vector có trigger;
   FP/missed attack là ví dụ minh họa khi profile có trường hợp tương ứng.
   Demo chỉ là vector, không thực thi malware. Xem hai quyết định riêng:
   phân loại mã độc và cảnh báo nghi ngờ trigger.
3. Phân tích và lưu → đọc SHAP/ba view, xem ngưỡng cố định và xuất PDF.
4. Lịch sử → mở lại bản ghi vừa lưu; database mới ban đầu trống là bình thường.
5. Nghiên cứu → xem ASR, recall/FPR, variation giữa seed và count/n/CI từng profile.
6. Cài đặt → thử sáng/tối và phần Giới thiệu đã đồng bộ catalog API.

## 3. Nội dung gói

- src/, dashboard/, database/, scripts/, tests/, configs/: mã nguồn và cấu hình.
- outputs/primary/: 54 cấu hình primary cũ, 108 bundle Reduced/Full.
- outputs/releases/jstis-m3-v1/: 48 bundle mới, manifest/hash, model đã train,
  reference, raw-kNN state, demo và kết quả đã khóa.
- outputs/jstis_revision_2026_11_09/followup/: kết quả/cached scores thí nghiệm,
  số đếm/CI và tổng hợp; giữ cả cấu hình không đạt confirmation.
- outputs/backend_acceptance/: bằng chứng kiểm thử tại máy nhóm, không phải
  xác nhận đã chạy thành công trên máy thầy. Không chứa DB dump hoặc mật khẩu.
- docs/reviews/BACKEND_M3_IMPLEMENTATION_2026_11_22.md: thay đổi và mức kiểm chứng.
- PACKAGE_MANIFEST.json và KIEM_TRA_GOI.py: kiểm SHA256 từng file sau giải nén.
  Các tài liệu cũ trong docs/ và docs/history/ là ghi nhận theo ngày, không thay
  thế README này hoặc bản tổng kết M3 mới.

## 4. Phạm vi nghiên cứu và giới hạn cần đánh giá

M3 mới gồm 36 static + 12 adaptive, 40/48 đạt confirmation. Các trường hợp
VMC-aware vượt qua detector vẫn được giữ; gói không chứng minh phòng thủ phổ quát.
Behavioral là import/export tĩnh, không phải log hành vi chạy file.
Không có kiểm chứng malware sau gắn trigger vẫn giữ chức năng thực thi.
FPR tại calibration không bảo đảm FPR tương lai; không đổi ngưỡng theo final.
Macro theo seed/cell không được gộp thành các mẫu độc lập. M5 không thuộc bộ
năm phương pháp của release M3 mới. Giao diện là demo nghiên cứu, không phải
dịch vụ production có đăng nhập/phân quyền hoàn chỉnh.

Gói không chứa corpus PE gốc, toàn bộ mảng train/final, hoặc cả 207 candidate
fits. Vì vậy chạy lại training/export từ đầu cần dữ liệu riêng; chỉ chạy demo,
đọc cache, inference và kiểm parity pack thì không cần corpus. Không kèm Docker
image tar: máy nhận cần build/pull dependencies từ Internet.

## 5. Kiểm tra và kiểm thử tùy chọn

Python 3.11/3.12 có sẵn thì chạy `python KIEM_TRA_GOI.py` ngay sau giải nén,
trước khi tạo .env. SHA256 ZIP nằm trong file .zip.sha256 cạnh ZIP được bàn giao.

Kiểm parity trên image Linux sau khi hệ thống chạy:
```bash
docker compose -p xsentinel_teacher_20261122 cp outputs/backend_acceptance/platform_cases.npz backend:/tmp/platform_cases.npz
docker compose -p xsentinel_teacher_20261122 exec -T backend python scripts/verify_jstis_platform.py check --cases /tmp/platform_cases.npz --output /tmp/parity.json
```
Đây là mẫu coverage/boundary của cả 48 profile; không phải replay toàn bộ final.
Kết quả tại máy nhóm: 33.900 so sánh điểm batch + 1.920 kiểm tra vector đơn, cờ
strict-threshold khớp; 39 regression tests và 23 UI-related tests passed.
10 demo jobs từng được dùng kiểm API→DB→history/PDF tại máy nhóm, nhưng các job
đó không được chép vào database mới của gói nộp.
