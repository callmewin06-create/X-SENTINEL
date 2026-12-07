# Kiểm tra bản sửa JSTIS ngày 26 tháng 11 năm 2026

## Kết luận để ra quyết định

Bản `22_11_2026_jstis_revision.zip` chưa đủ cơ sở để coi là bản sẵn sàng gửi JSTIS. Có thể gửi thầy một bản đã chỉnh theo bằng chứng hiện có để thầy đánh giá hướng nghiên cứu và yêu cầu bổ sung. Không được đồng nhất việc có Word, PDF và Overleaf với việc các kết quả mới đã được kiểm chứng.

Vấn đề lớn nhất là provenance của thí nghiệm, sau đó mới đến diễn giải và định dạng. Recall thấp không tự làm một bài nghiên cứu vô giá trị: một nghiên cứu đánh giá kết quả âm có thể có đóng góp. Tuy nhiên, đóng góp phải nằm ở câu hỏi và phép kiểm có thể tái lập, thay vì chỉ cho thấy detector của nhóm bị đánh bại.

Phạm vi kiểm tra gồm ZIP nhận được, bản nội dung ngày 10 tháng 11, source nghiên cứu sau merge M3/V3, kết quả cục bộ và hướng dẫn chính thức JSTIS. Không chạy lại training, thay công thức/ngưỡng, chỉnh database hoặc gửi bài ra ngoài.

## ZIP thực sự chứa gì

- Một bản DOCX và một PDF 7 trang.
- Một ZIP Overleaf gồm `main.tex`, `references.bib` và ba hình ở hai định dạng PNG/PDF.
- Một Markdown supplementary gồm bảng kết quả.
- Không có bản vá backend/frontend, script thí nghiệm mới, model, split manifest hoặc raw score/log cho Exp 1–3.

Vì vậy đây là bản sửa manuscript, không phải một phiên bản hệ thống cần chép đè vào repository. Source M3/V3 và hai lịch sử database không có lý do để thay đổi từ ZIP này.

Bản nhận nguyên trạng và SHA256 được giữ tại `output/jstis_audit_2026_11_26/received/`, `received_overleaf/`, `received_manifest.json`. Báo cáo chi tiết từ các lượt kiểm độc lập nằm tại `evidence_audit/`, `package_audit/` và `reviewer_audit/` trong cùng thư mục.

## Những phần đã đối chiếu được

| Hạng mục | Kết quả kiểm tra | Quyết định |
| --- | --- | --- |
| 36 fresh static attempts trên EMBER | Cả 12 hàng tổng hợp khớp số học từ kết quả cục bộ về ASR, Reduced, kNN và số confirmed | Giữ; ghi rõ 28/36 confirmed và không bỏ các attempt chưa confirmed |
| 12 adaptive arms trên EMBER | Bốn hàng dataset × objective khớp count/n và kết quả cục bộ; cả 12 qua confirmation | Giữ, với ngân sách và quyền truy cập cụ thể |
| Sáu VMC-aware endpoints | Reduced/VMC có TP bằng 0 trên successful final inputs; ASR macro 98,42% và 95,60% | Giữ như kết quả quan sát của bounded feature-space evaluation |
| Frozen benchmark | Reduced recall chính tại calibration thresholds là 35,75% / 48,33%; FPR 0,52% / 0,78% | Giữ làm kết quả chính; không thay bằng final-FPR-cap |
| LaTeX tĩnh | 33 citation keys tương ứng 33 bib entries, không label hoặc hình bị thiếu theo kiểm tra cấu trúc | Có thể tận dụng cấu trúc; không suy ra compile/layout đã đạt |
| Hình Word và ZIP | Ba ảnh PNG có hash khớp ảnh nhúng Word | Chứng minh cùng asset, không chứng minh số trên ảnh đúng |
| Ẩn danh cục bộ | Metadata Word/PDF là Anonymous; không thấy comments hoặc tracked edits trong DOCX | Giữ; remote repo vẫn chưa xác minh được |

Các tỷ lệ trên là macro theo cấu hình/seed và còn phụ thuộc mẫu nguồn tái sử dụng. Không gộp chúng thành số lượng thí nghiệm độc lập bằng số file.

Lượt kiểm độc lập mới đã chạy thành công: 4.737 assertions và 1.393 lượt đối chiếu hash trên 1.300 files, gồm 48 attempt records × 5 methods, 927 locked artifacts, 216 frozen-primary files và 42 source arrays. Tái tính được threshold, eligibility/success/paired masks, FP/TP/n và các tỷ lệ từ saved scores; hai tập fresh seven-role IDs pairwise disjoint. Kết quả và script ở `evidence_audit/FRESH_PROVENANCE_VERIFICATION.json` và `verify_local_provenance.py`. Đây là xác minh saved evidence, không phải chạy lại training/inference; thứ tự lock nhất quán nội bộ không phải chứng thực thời gian độc lập.

## Các lỗi và khoảng trống cần xử lý

### P0 Kết quả mới chưa có hồ sơ kiểm chứng

Bản nhận thêm audit 102 trigger PE/COFF, 54 mô hình sanitization BODMAS và 12 nhánh adaptive BODMAS. Các bảng BODMAS tự khớp số học ở mức số đã làm tròn, nhưng không có bằng chứng đủ để xác nhận dữ liệu, quá trình chọn model, thứ tự mở held-out hoặc thực thi đúng phương pháp.

Không kết luận người làm đã bịa số. Kết luận đúng là người nhận chưa có bằng chứng để xác minh. Bản chỉnh gửi thầy giữ các kết quả này ngoài tập kết quả được trình bày là đã xác nhận. Nếu nhận đủ artifacts, có thể đánh giá lại và bổ sung.

### P1 Nhãn mẫu số và diễn giải thống kê chưa đầy đủ

| Metric hồi cứu | Main paper | Supplement nhận được |
| --- | --- | --- |
| Reduced EMBER2018 restricted recall | 37,69% | 37,80% |
| Reduced EMBER2024 restricted recall | 52,82% | 53,87% |
| Full EMBER2024 restricted recall | 60,13% | 61,19% |
| Full EMBER2024 Cross recall | 6,01% | 7,12% |

Đính chính sau đối chiếu Appendix B canonical: hai cột dùng hai positive masks khác nhau. Main dùng successful-eligible; các số 37,80%, 53,87%, 61,19%, 7,12% là paired-new-evasion, khớp bảng canonical tương ứng. Không coi khác biệt này là sai số hay mâu thuẫn thực nghiệm. Supplement nhận được thiếu caption/mẫu số để phân biệt; bản sửa giữ cả hai phân tích và ghi rõ positive mask, cohort, strict threshold và macro averaging.

Chọn ngưỡng theo Final benign scores để đạt FPR không quá 1% là so sánh hồi cứu, không phải ngưỡng triển khai đã khóa từ Calibration. pAUC và recall tại một operating point là hai đại lượng khác nhau. Phải ghi caveat ngay caption và đoạn kết quả.

Claim `0/378` FPR exceedances trong bản nhận cũng không khớp bản canonical: bảy method × 54 cells có 79/378 ở original calibration, 13/378 ở pointwise tolerance và 3/378 ở family adjustment. Zero observed exceedances cho pointwise policy chỉ áp vào 108 endpoints Reduced/Full trong phân tích đó; không tự đổi thành chứng nhận FPR tương lai.

### P1 Chi tiết có thể làm thay đổi kết luận bị rút mất

- Threat model thiếu 16 logical candidates mỗi adaptive arm, objective, optimizer access và global lock trước khi mở held-out.
- Thiếu định nghĩa eligibility, success denominator, paired gain, post-defense ASR và strict alert operator.
- VMCnorm/MAX bị đưa lại cạnh phương pháp đã đánh giá; Word còn nói có cải thiện nhẹ trong khi chưa có held-out validation đủ để báo hiệu quả.
- Thiếu FPR exceedances: fresh Reduced 2/48, Full 10/48; không được chỉ nêu calibration target 1%.
- Thiếu giới hạn near duplicates, family/time overlap và source IDs lặp giữa các seeds. Exact-ID disjointness không phải temporal independence.
- Direct Reduced-aware search chưa được chứng minh bởi bằng chứng EMBER đã có; kết quả đã xác nhận tối ưu VMC, rồi đánh giá Reduced/Full sau đó.

### P1 Các vấn đề riêng của Exp 1–3 nếu tiếp nhận lại

- Supplement BODMAS cho Reduced-aware FPR từng seed là 0,98%, 1,29%, 1,27%, macro 1,18%. Main table không báo cột này. Điều đó không làm mất kết quả recall, nhưng làm claim matched-FPR không có cơ sở.
- Toàn bộ bảy method rows của VMC-aware và Reduced-aware trùng nhau ở seeds 17 và 29. Có thể hai objective chọn cùng model; cần fingerprint/trajectory để biết, không suy diễn đó là hai kết quả độc lập.
- `1.250 / 25.000` là 5% candidate pool thuộc lớp benign, tương đương 2,5% Fit 50.000. SmallClust loại nhiều hơn không thuộc cùng budget.
- Non-invertible hash/histogram và coupled edits là khó khăn/chưa giải bài toán dựng binary; chúng không tự chứng minh không có binary hợp lệ. Phải tách hard contradictions khỏi unresolved realizability. Số 63/102 bị gắn cờ không được diễn giải như 63/102 attack đã chứng minh bất khả thi.

### P1 Trạng thái và lời cam đoan

`Submitted to JSTIS`, lời cảm ơn anonymous reviewers và khẳng định AI chỉ dùng cho plotting/formatting không được hồ sơ hiện tại chứng minh. Bản gửi thầy cần ghi review draft, bỏ lời cam đoan quy trình không có căn cứ, và để nhóm xác nhận disclosure đúng việc đã làm. Không tự xác nhận funding, conflict, author consent hoặc plagiarism report thay tác giả.

URL anonymous trong bản mới khác URL bản cũ. Công cụ truy cập không mở được URL mới; đây là trạng thái chưa xác minh, không phải bằng chứng trang trả 404. Metadata local sạch không chứng minh remote repository đã ẩn danh và đủ files.

## JSTIS và định dạng

Đã đọc trực tiếp các trang chính thức ngày 26 tháng 11 năm 2026:

- [Author guidelines](https://isj.vn/index.php/journal_STIS/about/submissions): abstract Anh và Việt khoảng 120–150 từ; keywords hai ngôn ngữ; references đánh số theo lần xuất hiện; thông tin tác giả và biography riêng cần hoàn tất.
- [Templates cho tác giả](https://isj.vn/index.php/journal_STIS/information/authors): có Word và LaTeX; bản LaTeX khi gửi cần gói source, PDF và files liên quan. Vì vậy không kết luận LaTeX bị cấm chỉ từ checklist Word/RTF ở trang submissions.
- [Scope](https://isj.vn/index.php/journal_STIS/MTPV): có malware analysis và machine learning in information security, dùng double-blind review.
- [Quy trình phản biện](https://isj.vn/index.php/journal_STIS/pp): có thẩm định nội dung, hình thức, authorship và plagiarism; phù hợp scope không đồng nghĩa đủ chất lượng được nhận.

Bản LaTeX nhận dùng `IEEEtran`, trong khi template chính thức lưu cục bộ dùng `isj.cls` và `isj.bst`. Word nhận có nhiều đoạn 8,5 pt và lề khoảng 15–16 mm; PDF 7 trang đạt được bằng cách nén chữ khá mạnh. Abstract Anh dài khoảng 300 từ, Việt dài hơn; cần rút theo hướng dẫn. Không tìm thấy căn cứ trên các trang đã đọc để khẳng định giới hạn bắt buộc 7 hoặc 8 trang.

Template có font và bố cục cụ thể khác checklist 12 pt chung trên trang submissions. Cần dùng template chính thức làm cơ sở bản journal và xác nhận yêu cầu nếu có mâu thuẫn; không tự tuyên bố đạt mọi yêu cầu hình thức.

## Đánh giá mức sẵn sàng

**Có thể nộp thầy bản đã giới hạn claim để xin quyết định khoa học. Chưa đủ cơ sở xác nhận sẵn sàng gửi JSTIS.**

Đề nghị thầy quyết định ba việc: đóng góp dạng evaluation/negative results hiện tại có đủ rõ so với Severi et al. và các nghiên cứu liên quan không; có bắt buộc thêm direct Reduced-aware/sanitization artifacts trước khi gửi không; phạm vi feature-space kèm hai benign fixtures có chấp nhận được khi không claim malware functionality không.

Không nên tiếp tục phát triển UI/Jev AI hoặc thêm module chỉ để làm paper trông lớn hơn. Chúng không giải quyết provenance, tính mới hoặc validity của kết quả. Kế hoạch tiếp theo nằm tại `docs/plans/JSTIS_SYNC_COMPLETION_PLAN_2026_11_26.md`.
