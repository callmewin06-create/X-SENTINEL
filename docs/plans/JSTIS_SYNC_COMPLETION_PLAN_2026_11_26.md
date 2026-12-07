# Kế hoạch đồng bộ và hoàn thiện JSTIS

## Mục tiêu và nguyên tắc

Đưa cho thầy một bản paper nhất quán với bằng chứng đang có, kèm danh sách thiếu rõ ràng để quyết định có tiến tới JSTIS hay phải bổ sung nghiên cứu. Không lấy số trong manuscript làm bằng chứng cho chính số đó. Không thay ngưỡng sau Final để cải thiện headline.

Đây là kế hoạch đồng bộ paper và nghiên cứu. ZIP không có thay đổi hệ thống nên không có bước chép đè backend/frontend, thay model production hoặc gộp database. M3 vẫn giữ namespace, dependencies và PostgreSQL riêng; V3 SQL Server và kết quả DEMO không được đưa vào scientific results.

## Quyết định tiếp nhận bản sửa

| Nội dung bạn cùng nhóm sửa | Hướng xử lý | Điều kiện hoàn tất |
| --- | --- | --- |
| Định vị evaluation và negative results | Tiếp nhận, thu hẹp vào LightGBM, view partition và bounded feature-space attacker | Title, Abstract, Results, Discussion, Conclusion cùng phạm vi |
| Fresh static/adaptive EMBER | Tiếp nhận sau đối chiếu số và hash hiện có | Bảng sinh từ canonical artifacts, giữ unconfirmed attempts và count/n |
| Trình bày Internal Shadow là construction upper bound | Tiếp nhận | Bảng quyền truy cập và figure không gộp với deployable Reduced |
| Rút gọn bố cục và tách supplementary | Tiếp nhận về cấu trúc, tái tạo số từ nguồn đã kiểm | Word/LaTeX/PDF/supplement cùng cohort, threshold rule và phạm vi |
| Audit 102 triggers, Exp 2 và Exp 3 BODMAS | Cách ly chờ evidence | Đạt các cổng tiếp nhận bên dưới hoặc loại khỏi kết quả chính |
| VMCnorm/MAX và đề xuất OR/likelihood fusion | Giữ như câu hỏi tương lai | Không claim hiệu quả hoặc remedy chưa validation |
| Lời cam đoan AI/authorship, trạng thái submitted và anonymous URL | Không tiếp nhận tự động | Nhóm xác nhận đúng quy trình; remote package được audit thực tế |

## Thứ tự công việc

### Giai đoạn 1 Đóng băng nguồn và sửa phần có thể sửa ngay

Chủ trì đề xuất: người tổng hợp paper. Đầu vào là ZIP nguyên trạng và bản canonical ngày 10 tháng 11. Việc này đã thực hiện trong lượt kiểm tra ngày 26 tháng 11: giữ bản nhận và hash, lập ma trận lỗi, đối chiếu những bảng EMBER và chỉnh một bản paper cho thầy review dựa trên tập claim được xác minh.

Cổng nghiệm thu: original ZIP không đổi; mọi số headline có đường dẫn về artifact; Abstract không chứa Exp 1–3 chưa kiểm chứng; có threat model, denominator và FPR; không có trạng thái submitted hoặc lời cam đoan thay tác giả.

### Giai đoạn 2 Tiếp nhận hồ sơ thí nghiệm mới

Chủ trì đề xuất: người thực hiện Exp 1–3. Yêu cầu một gói evidence có manifest, không chỉ bản Word khác hoặc ảnh terminal.

| Nhánh | Hồ sơ tối thiểu cần nhận | Kiểm tra chấp nhận |
| --- | --- | --- |
| Chung | Source commit/diff; scripts; configs; dependency versions; hardware/runtime; file manifest SHA256 | Script gọi được đúng entrypoint; không chứa bí mật hoặc dữ liệu bị cấm chia sẻ |
| BODMAS splits | Dataset source/hash, preprocessing/schema mapping, 7 role IDs, class counts, dedup rules, seed, lịch lock | Roles không overlap trong phạm vi kiểm; các vai trò và sample counts khớp paper; xác định liệu có tái sử dụng lịch sử |
| Exp 3 adaptive | Cả bốn arms × ba seeds, objectives/ties/budget; trajectories; trigger/model fingerprints; attack locks; per-sample calibration/final scores và eligibility masks | Tái tính ASR/recall/post-ASR/FPR/count/n; giải thích arms trùng seeds 17/29; không nhận endpoint trùng là independent fit |
| Exp 2 sanitization | Đủ 9 configs × 2 attacks × 3 seeds; representations/scaling/SVD/clustering; candidate IDs; removed IDs; oracle access; pre/post models và scores | Tái tính poison recovery, clean removal, utility và ASR; budget 1.250/25.000 được định nghĩa; SmallClust tách khỏi matched-budget comparison |
| Exp 1 PE audit | Đủ 102 trigger specs, feature-index mapping, rule code, per-trigger flags và tests | Tái tính category/union; phân biệt hard contradictions và unresolved inverse/layout flags; không suy ra unflagged = feasible |

Không cần chạy toàn bộ training để kiểm số nếu score/model/lock artifacts đã đủ. Nếu thiếu artifacts quyết định, yêu cầu đúng phần thiếu. Nếu gói chỉ có số tổng hợp, giữ trạng thái chưa xác minh.

### Giai đoạn 3 Kiểm độc lập và chốt tập claim

Chủ trì đề xuất: một thành viên khác người tạo kết quả. Audit trên bản copy, không ghi đè evidence gốc. Chạy lại phép tính từ raw scores/IDs và kiểm model/trigger hashes, threshold operator, thứ tự lock và số unique fits.

Cổng nghiệm thu: không có mismatch chưa giải thích; báo cả attempt thất bại và FPR vượt mục tiêu; sample SD/CP95 được đặt đúng đơn vị phân tích; số trong main/supplement thống nhất. Trường hợp chỉ chứng minh số học mà chưa chứng minh execution/provenance phải nói rõ mức kiểm tra đó.

Quyết định sau cổng: bổ sung Exp 1–3 nếu đạt; nếu chưa đạt thì giữ paper EMBER với giới hạn hiện có. Không tự chạy một chương trình nghiên cứu mới để thay thế bằng chứng bạn cùng nhóm chưa bàn giao trước khi thầy chốt tính cần thiết.

### Giai đoạn 4 Đồng bộ source và artifact

Chủ trì đề xuất: người tổng hợp và người phụ trách source. Dùng một bảng dữ liệu canonical hoặc export JSON/CSV làm nguồn cho mọi bảng/figure. Main LaTeX là nguồn bản journal; bản Word và PDF phải cùng tập claim và số, không sửa số bằng tay riêng từng file. Bản chi tiết canonical có thể giữ làm supplementary nhưng phải ghi rõ phiên bản.

Đường dẫn sau merge cần xử lý có chủ đích: source/scripts ở `research/`, full historical caches ở root `outputs/`, còn `research/outputs/` chỉ là subset triển khai. Một số script audit cũ suy ROOT theo vị trí file nên chưa mặc nhiên chạy lại được sau relocation. Tạo entrypoint audit có tham số `--source-root` và `--artifact-root`, kiểm path/hash trước khi chạy. Đây là việc cần làm nếu phát hành reproduction package, chưa phải lý do thay detector.

Cổng nghiệm thu: chạy reproduction commands trong bản copy/clean environment; không sửa model, threshold hoặc file evidence đã lock; khai báo dependencies research NumPy 1.26 riêng khỏi V3 NumPy 2; kiểm dữ liệu/model Git-ignored đã được cung cấp hoặc có hướng dẫn truy xuất hợp lệ. Không cần đụng database để tái tạo bảng khoa học.

### Giai đoạn 5 Xin thầy quyết định về đóng góp

Chủ trì: nhóm và thầy. Gửi bản paper đã chỉnh cùng báo cáo ngắn và ba câu hỏi cụ thể:

1. Đóng góp đánh giá failure modes của attribution concentration, fusion và adaptive poisoning trong learner đã chọn có đủ mới cho JSTIS so với prior work không?
2. Nhánh direct Reduced-aware và các adaptation Spectral/Activation có bắt buộc trước khi gửi không, hay phạm vi EMBER đã xác nhận là đủ nếu kết luận được giới hạn?
3. Feature-space study với benign-fixture checks và công khai chưa chứng minh malware functionality có phạm vi chấp nhận được không?

Cổng nghiệm thu: có quyết định rõ về câu hỏi nghiên cứu và các thí nghiệm bắt buộc. Nếu thầy yêu cầu malware functionality hoặc model family khác, đó là nghiên cứu bổ sung thực sự; không thể giải quyết bằng sửa câu chữ.

### Giai đoạn 6 Hoàn thiện hồ sơ JSTIS

Sau khi chốt khoa học, đối chiếu [hướng dẫn](https://isj.vn/index.php/journal_STIS/about/submissions) và [template chính thức](https://isj.vn/index.php/journal_STIS/information/authors). Dùng `isj.cls/isj.bst` cho LaTeX, abstract Anh/Việt khoảng 120–150 từ, keywords song ngữ, references đủ DOI/URL khi có và theo lần trích dẫn. Không tự đặt giới hạn 7 trang khi chưa có quy định áp dụng.

Nhóm phải xác nhận author order/corresponding author/affiliations, bio/ảnh, contribution, funding/conflicts, AI disclosure, độc quyền submission và quyền dữ liệu. Chuẩn bị bản review ẩn danh riêng với hồ sơ tác giả. Kiểm plagiarism bằng công cụ thực tế của trường/nhóm, không coi việc viết lại bằng AI là kết quả kiểm plagiarism.

Cổng nghiệm thu: render và xem từng trang; không hình mờ/bảng tràn; equations/citations/crossrefs đúng; anonymous repo tồn tại, đủ artifacts và được kiểm từ trạng thái thật; ZIP LaTeX có source/PDF/assets/README và manifest, không có credentials hoặc lịch sử định danh. Thầy/nhóm chốt trước khi thực hiện submission.

## Phần không nên ưu tiên lúc này

Không dành thời gian làm UI mới, thêm chatbot, mở Jev AI hoặc sửa detector để cứu headline. Những việc đó không giải quyết lỗi provenance, consistency, novelty và validity. Ưu tiên hiện tại là evidence intake, thống nhất claim và nhận quyết định khoa học của thầy.

## Trạng thái bàn giao

Cập nhật sau khi người dùng duyệt triển khai: đã tạo bản paper review thống nhất nội dung Word/LaTeX, supplementary 11 bảng, hai figures tái tạo từ evidence và gói bàn giao cho thầy tại `output/jstis_audit_2026_11_26/deliverables/`. LaTeX dùng template JSTIS, đã compile và kiểm từng trang. Đã sửa nhận xét ban đầu về chênh lệch recall: hai bảng dùng successful-eligible và paired-new-evasion, không phải số liệu sai đã chứng minh. Các giai đoạn nhận evidence Exp 1–3, thầy quyết định đóng góp và hoàn tất hồ sơ tác giả/remote reproduction còn mở; không ghi chúng là hoàn tất.

Báo cáo này là kế hoạch có cổng nghiệm thu, không phải xác nhận các giai đoạn 2–6 đã hoàn tất. Bản paper chỉnh trong `output/jstis_audit_2026_11_26/` là tài liệu để thầy review, không phải quyết định đủ điều kiện xuất bản. Không tự push, upload anonymous repo, email hoặc nộp JSTIS trong công việc này.
