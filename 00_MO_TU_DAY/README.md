# Bản gửi giảng viên review

Bản paper cập nhật ngày 03/12/2026, được đưa lên GitHub ngày 07/12/2026:

- [Paper Word](01_Paper_JSTIS.docx)
- [Paper PDF](02_Paper_JSTIS.pdf)
- [Đối chiếu 17 góp ý](03_Doi_chieu_17_gop_y.docx)
- [Gói review: paper, source LaTeX, phụ lục và tóm tắt evidence](04_Goi_gui_thay.zip)

Nghiên cứu mới đã hoàn tất 120 bộ lọc và 160 Final variants; 960 dòng metric đã qua kiểm toán nhất quán saved evidence. Bộ test phần nghiên cứu mới: 32 passed. Đây không phải tái chạy độc lập toàn bộ training/prediction hoặc xác nhận đủ điều kiện nộp JSTIS.

Còn mở: kiểm chứng chức năng malware M8, legacy extractor parity và xác nhận hồ sơ/đóng góp tác giả. Không dùng kết quả feature-space để tuyên bố bảo toàn chức năng malware.

Source và tests nghiên cứu mới nằm trong `research/`. Raw corpora, feature arrays, model weights, `.env` và gói saved evidence lớn không nằm trong commit này; cần cấp riêng đúng identity để tái chạy. Các script dựng Word/PDF hiện giữ đường dẫn runtime và baseline của máy nghiên cứu; gói review đã kèm bản xuất và LaTeX để đọc/sửa bài.

Đây là bản xuất để review. Khi sửa bài, cập nhật từ nguồn chính và xuất lại, tránh sửa song song nhiều bản.
