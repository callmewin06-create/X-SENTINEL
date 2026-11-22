# Mục lục tài liệu X-SENTINEL

Báo cáo, tiến độ, kế hoạch và tài liệu nghiên cứu tập trung trong `docs/`. README ở gốc Project và trong gói baseline giữ nguyên vị trí. Đường dẫn trong mục lục này tính từ chính thư mục `docs/`; các đường dẫn code/dataset trong tài liệu thường tính từ gốc Project.

## Bản hiện hành ngày 28/10/2026

- [Đồng bộ web demo, kiểm tra và đính chính mô tả schema](WEB_DEMO_SYNC_2026_10_28.md)
- [Trạng thái hiện tại, kết quả và giới hạn bằng chứng](STATUS_2026_10_28.md)
- [README chạy hệ thống và phân biệt workflow primary/archived](../README.md)
- [Bàn giao nghiên cứu ngày 27/10 — snapshot trước khi ghép Word/binary](REVIEW_REPAIR_2026_10_27.md)

Bản Word một file mới nhất nằm cục bộ tại `output/ieee_merged_2026_10_28/X_SENTINEL_Merged_ReferenceStyle_Fixed.docx` tính từ gốc Project. File này bị Git bỏ qua; cần gửi riêng khi nộp. Các tài liệu theo ngày bên dưới là mốc lịch sử, không mặc định phản ánh trạng thái runtime hiện tại.

## Tiến độ và kế hoạch

- [Bàn giao sửa 10 mục giao diện ngày 16/10](UI_REVISION_2026_10_16.md)
- [Ghép database/API và sử dụng lịch sử phân tích](database/INTEGRATION_2026_10_07.md)
- [Dashboard và Docker đã kiểm chứng, cách mở/tắt](DASHBOARD_DOCKER_CHECK_2026_10_07.md)
- [Hướng dẫn chạy primary và mốc tiến độ ngày 07/10](PRIMARY_RUN_GUIDE_2026_10_07.md)
- [Triển khai hiện tại và các quyết định đã duyệt](PRIMARY_IMPLEMENTATION_2026_10_06.md)
- [Bàn giao ngày 06/10](X_SENTINEL_HANDOFF_2026_10_06.md)
- [Kế hoạch hai dataset](plans/DUAL_DATASET_PLAN_2026_10_05.md)
- [Trạng thái triển khai cũ — mốc pilot](IMPLEMENTATION_STATUS.md)
- [Bàn giao kế hoạch ngày 04/10 — tài liệu lịch sử](X_SENTINEL_PLAN_HANDOFF.md)
- [Báo cáo kế hoạch IAM — Word](<báo cáo kế hoạch IAM.docx>)

## Báo cáo và đặc tả

- [Đọc và đối chiếu kết quả primary hai dataset](results/PRIMARY_RESULTS_REVIEW_2026_10_07.md)
- [Báo cáo baseline đã nhận](BASELINE_REPORT.md)
- [Đặc tả baseline đã nhận](Ban_Dac_Ta_Baseline_TADR_STRIP_X_SENTINEL.md)
- [Phương pháp hệ thống](METHOD_SPEC.md)
- [Hướng dẫn thao tác](HUONG_DAN_TUNG_BUOC.md)
- [Upload model lên Drive và chạy demo trên máy bạn trong nhóm](HUONG_DAN_CHIA_SE_DRIVE.md)
- [Audit attack](ATTACK_AUDIT.md)
- [Kết quả development trước đây](results/ATTACK_DEVELOPMENT_SUMMARY.md)
- [Review gói baseline](reviews/HANDOVER_REVIEW_2026_10_06.md)

## Tài liệu nguồn

- [Hướng dẫn nghiên cứu của thầy — PDF](<Hướng dẫn hướng đi - X-SENTINEL Cross-View Backdoor Detection (Nhóm 4, IA2007).pdf>)
- [Ghi chú đọc bài báo](01_paper_reading_notes.md)
- [Threat model](02_threat_model.md)
- [Đặc tả detector baseline](05_baseline_detectors_specification.md)

Ngày 06/10 đã chuyển sáu tài liệu từ gốc Project vào `docs/`, giữ nguyên nội dung và kiểm tra SHA256. Bản kê đường dẫn cũ/mới và checksum nằm trong [biên bản di chuyển](RELOCATION_2026_10_06.json). Tên hoặc đường dẫn cũ trong các snapshot và audit lịch sử vẫn giữ nguyên để bảo toàn bằng chứng. Gói `X_SENTINEL_Baseline_Handover_Package/` giữ nguyên cấu trúc gồm tài liệu, code, data và model.
