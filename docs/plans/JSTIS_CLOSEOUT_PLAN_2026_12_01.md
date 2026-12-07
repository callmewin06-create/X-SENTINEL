# Kế hoạch hoàn thiện nghiên cứu và paper gửi thầy

Ngày lập: 01/12/2026, UTC+7. **Lượt này chỉ kiểm tra và lập kế hoạch; chưa sửa implementation hoặc khởi chạy thí nghiệm.**

Mục tiêu là hoàn tất phần nghiên cứu cục bộ trên feature vectors và bàn giao paper dạng bài báo IEEE hai cột để nhóm/thầy đánh giá. Không coi bản nháp đẹp hoặc test phần mềm PASS là đủ điều kiện nộp JSTIS. M8 trên malware thực vẫn là góp ý chưa giải quyết vì người dùng xác nhận không có nguồn bản gốc chưa vô hiệu hóa.

Kế hoạch này cập nhật phần còn lại của các kế hoạch 26–28/11. Protocol khoa học, tập dữ liệu, seeds, budgets và kết quả đã khóa được giữ nguyên.

## 1. Điểm xuất phát đã kiểm

| Hạng mục | Tình trạng khi lập kế hoạch |
|---|---|
| Attack matrix mới | Đủ10cells,480logical evaluations,389candidate-model fits; đã có global attack seal |
| Confirmation | Đã có40logical screens; không chọn lại winner bằng Confirmation |
| Sanitizers | Đủ42/120 outcomes, đều RETRAINED, tương ứng7endpoints ×6methods; còn78outcomes |
| Kiểm42outcomes | Hash trong receipts khớp; masks đúng200K hàng, chỉ loại benign; IDs và poison recovery khớp; bốn phương pháp fixed-budget loại đúng5.000 |
| Source đã khóa |15hashes FORMAL_REGISTRY và5hashes FILTER_PROTOCOL khớp, chưa thấy source drift |
| Endpoint đang dở | EMBER2018/seed59/Reduced-oracle; scratch có poisoned/shap arrays dở. Resume sẽ dựng lại phần dở, tái dùng42outcomes hoàn tất sau kiểm hash |
| Process hiện tại | Chưa xác nhận. FILTER_STATUS/log cuối cập nhật30/11 00:35; chữ RUNNING trong file không chứng minh worker còn sống |
| Final mới | Chưa có ALL_FILTERS_LOCKED, EVALUATION_PROTOCOL hoặc Final materialization receipts; chưa có Final audit |
| Word hiện tại | Bản nháp15trang đã QA bố cục; chưa có Final mới. Phần intake Phúc đã vào nguồn bản thảo kế tiếp, chưa dựng lại Word/PDF |
| Bibliography |34mục có kiểm tra nguồn chính ở một số trường; full_bibliography_verified vẫn false |
| Phúc |11return hashes và16mapping records khớp;16mẫu DISARMED/BLOCKED_INPUT,0baseline chức năng đủ điều kiện; không có binary ASR/recall |
| Extractor parity | Đã có modern vectors của8variants/2benign fixtures; chưa có phép so với extractor legacy thật |

Không có căn cứ hiện tại để bỏ42kết quả lọc hoặc chạy lại attack matrix. Đây là checkpoint lưu trên đĩa, không phải cam kết job đang hoạt động. Dung lượng trống đọc được khoảng37,11GiB; phải kiểm lại khi triển khai.

## 2. Thứ tự thực hiện và điều kiện nghiệm thu

| Bước | Công việc | Đầu ra và điều kiện qua cổng |
|---|---|---|
| P0 | Kiểm và phục hồi checkpoint | Xác định process/OS lock thật, đối chiếu source/environment/data identities, lập receipt resume. Không có worker trùng;42outcomes cũ vẫn hợp lệ |
| P1 | Gia cố các cổng trước Final và bộ xuất tài liệu | Chỉ một evaluator; source/snapshot rõ; bộ xuất xử lý undefined metrics, kiểm đúng nguồn đã ghép và xác định chính xác dữ liệu nào chứa CP95 |
| P2 | Hoàn tất78sanitizer outcomes còn lại | Đủ120outcomes theo registry, masks/models/hashes hợp lệ, lập và kiểm ALL_FILTERS_LOCKED trước Final |
| P3 | Đánh giá Final và audit | Khóa evaluation contract trước mở Final; đủ variants/detectors, count/n, thresholds, paired comparisons và utility; auditor PASS có kiểm coverage và source |
| P4 | Chốt diễn giải và paper | Một nguồn số liệu đã audit; abstract Anh–Việt, RQ1–RQ3, Results, Discussion và Conclusion nhất quán; giữ negative outcomes |
| P5 | Rà references và bounded parity | Hoàn tất các trường reference kiểm được. Thử parity tĩnh trên benign khi có đúng runtime; nếu chưa làm được, ghi rõ giới hạn, không trì hoãn vô hạn paper review |
| P6 | Dựng và QA tài liệu cuối | Word/journal PDF/LaTeX/supplement đồng bộ; kiểm công thức, citations, bảng/hình, metadata và từng trang mới |
| P7 | Đóng gói và bàn giao | Hai gói publication/evidence riêng; kiểm từ ZIP giải nén; đối chiếu17góp ý; bản Anonymous và danh sách phần chưa chứng minh rõ ràng |

P0 làm trước. P1 và các việc không phụ thuộc số liệu có thể làm khi P2 chạy, nhưng **không cho evaluator tự mở Final trước khi cổng P1 hoàn tất**. P3 chỉ bắt đầu sau global filter seal và pre-Final receipt. P4/P6 phụ thuộc audit P3.

## 3. P0 và P2 Khôi phục rồi hoàn tất bộ lọc

- Kiểm process và OS lock, không khởi chạy theo session ID hoặc STATUS cũ. Xác định có evaluator cũ đang chờ hay không trước khi lập lịch lại.
- Dùng đúng root `.venv` khoa học, Windows, learner4threads, một worker tính toán nặng. Giữ nguyên2datasets,5seeds,6filters và budgets đã khóa.
- Đối chiếu receipts, models, masks, source pools và source snapshots. Lưu checkpoint trước resume. Không sửa source đã khóa trong FORMAL_REGISTRY/FILTER_PROTOCOL để làm việc tiếp dễ hơn.
- Resume từ EMBER2018/seed59/Reduced-oracle. Phần embedding/training chưa hoàn tất có thể phải làm lại;42RESULT hợp lệ không cần huấn luyện lại.
- Giữ các outcomes failed/degenerate/no-removal/N/A đúng protocol. Lỗi RAM, mất điện hoặc crash là chưa hoàn tất hạ tầng, không đổi thành kết quả âm khoa học.
- Kiểm RAM và forecast disk theo phase. Profile trước đây đạt peak working set xấp xỉ7,8GB; số này là quan sát của worker, không phải mức RAM tối thiểu bảo đảm cho mọi pha. Giữ resource gates và10GiB disk reserve; không chạy container parity hoặc worker nặng thứ hai cùng lúc.
- Chỉ dọn scratch đúng namespace mới sau khi kiểm receipt; không xóa evidence cũ. Không giảm số mẫu, rounds, seeds hoặc ngân sách để báo xong sớm.

Nghiệm thu P2: đủ120logical configurations đúng registry. Số model fits độc lập có thể nhỏ hơn do exact reuse/no-removal. Không đồng nhất configuration count với số model độc lập.

## 4. P1 Các chỗ phải gia cố trước khi chốt số liệu

### 4.1 Vận hành evaluator và độ đầy đủ của audit

Evaluator hiện chưa có OS lock độc quyền; `score.lock.json` chỉ bảo vệ identity. Khi triển khai cần một entrypoint/wrapper bảo đảm duy nhất một evaluator, xác minh waiter cũ đã dừng nếu cần thay lịch chạy. Ưu tiên làm lớp kiểm/khóa ở file mới, giữ nguyên thuật toán và source filters/attacks.

Khóa snapshot/hash của toàn bộ scientific dependencies được dùng, đối chiếu cả FORMAL/FILTER registries với evaluation contract. Nếu thật sự phải sửa evaluator/auditor, chỉ sửa trước lần mở Final đầu tiên: dừng waiter nếu còn, giữ bản cũ và receipt thay đổi, kiểm lại rồi khóa version mới. Không sửa ngầm khi evaluation đang chạy.

Chạy auditor bằng Python bình thường, không `-O`/`PYTHONOPTIMIZE`, vì nhiều phép kiểm dùng assert. Cổng bổ sung phải xác nhận coverage đúng registry và đủ detector keys; không chỉ chấp nhận một chữ PASS.

### 4.2 Bộ sinh paper và supplementary export

Các lỗi sau nằm ở lớp authoring/export; không có bằng chứng chúng làm sai42filter outcomes đã lưu:

1. `assemble_independent_article.py` ép `float(recall_mean)` ở đoạn mô tả. Phải xử lý recall không xác định khi successful denominator bằng0; báo undefined và defined-seed counts, không đổi thành0.
2. `build_ieee_word.py` hiện có thể gắn cờ final chỉ vì audit tồn tại và không dùng format-test. Phải ràng buộc chính `--latex-dir` với ASSEMBLY/canonical audit hash và trạng thái đã ghép đủ số liệu; source cũ không được qua cổng final.
3. Caption nói per-seed export có CP95 nhưng CSV hiện chưa chứa interval. Làm exporter hậu-audit ở file mới từ RESULTS.json đã xác minh, hoặc sửa lời dẫn cho đúng vị trí; không hot-patch frozen auditor chỉ để thêm cột.
4. Export cuối cần thể hiện threshold, paired-new recall/count/CP95 và alert rate trên malware chưa sửa, vốn đã có trong RESULTS.json. Dẫn đúng nguồn và mẫu số của từng số liệu.
5. Assembler mới chỉ copy common_success.csv. Sau audit phải dùng các so sánh cùng tập successful inputs để trả lời RQ2, không giải thích chênh lệch recall chỉ bằng hai success denominators khác nhau.
6. Phụ lục PDF hiện chủ yếu trình bày Reduced; cần đủ FPR/denominators của các detectors được so sánh hoặc dẫn trực tiếp bảng canonical đi kèm. Không trình bày recall như so sánh cùng Final FPR khi không phải vậy.

Kiểm các thay đổi bằng synthetic exports, gồm zero denominator, missing seed, duplicate row, wrong audit hash và source cũ. Không dùng Final để phát triển hoặc chọn cách xử lý dữ liệu.

## 5. P3 Final và cách chấp nhận kết quả

Trước Final phải có đủ Confirmation screens không reselection,120filter outcomes hợp lệ, global seal đã kiểm và evaluation contract khóa rõ access, masks, thresholds, detectors, seed aggregation và source hashes.

Với registry hiện tại có40endpoints:40unfiltered +120filtered =160logical score variants,6detectors =960metric rows. Nếu có N/A hợp lệ phải đối chiếu theo registry, không ép đủ số bằng chạy thay thế. Exact score reuse phải có provenance riêng, không gọi160variants là160model độc lập.

Audit phải kiểm count/n, pointwise CP95, strict alert `score > tau`, clean-original eligibility, successful/paired-new masks, utility, poison recovery, benign removal và common-success contrasts. Giữ Confirmation failures và empirical Final FPR exceedances. Ref/Cal được oracle tái sử dụng thích nghi nên không tuyên bố calibration độc lập hoặc bảo đảm FPR quần thể.

Mọi lựa chọn model/mask/hyperparameter phải có trước Final. Nếu audit phát hiện lỗi implementation sau khi đã xem Final, giữ cả kết quả lỗi và provenance; xác định ảnh hưởng trước khi cho phép đánh giá lại. Không dùng lần rerun để chọn phương pháp có số đẹp hơn.

## 6. P4 đến P6 Hoàn thiện bài báo

Trong lúc chờ số liệu, có thể hoàn tất source bibliography, sửa authoring guards và thống nhất danh sách câu hỏi/kết quả cần trình bày. Sau audit mới viết các nhận định định lượng mới.

- Giữ tách biệt frozen benchmark, follow-up3seeds và study5seeds. Công khai Fit/Selection/Search reuse; không cộng số source IDs lặp thành file độc lập.
- Viết lại cả hai abstracts và conclusion từ canonical export; trả lời RQ1–RQ3 trực tiếp, kể cả khi detector hoặc sanitizer không hiệu quả. Đặt đóng góp đúng ở đánh giá và giới hạn có bằng chứng.
- Đồng bộ intake Phúc vào Word/PDF mới:16bản ghi disarmed/blocked là giới hạn về corpus, không phải16mẫu kiểm chứng malware. Giữ40/40ca của2benign fixtures trong đúng phạm vi riêng.
- Giữ VMCnorm/MAX ở Future Work, scope LightGBM và việc bỏ latency thiếu provenance. Không mở thêm model family hoặc thí nghiệm chỉ để paper trông lớn hơn.
- Dùng một nguồn manuscript và một export đã audit để sinh Word/LaTeX/PDF/supplement. Bản chính là bài báo nghiên cứu IEEE hai cột theo template JSTIS đã giữ; response/report tiến độ là tài liệu riêng.
- Chỉ giữ các bảng/hình giúp trả lời RQ trong main paper; chuyển chi tiết dài sang supplement khi cần, không ép một giới hạn số trang chưa xác minh.
- References: ưu tiên các trường KDD của EMBER2024, SentiNet, Backdoor Survey, LOF và pagination conflict của Pierazzi. Kiểm citation có thực sự hỗ trợ câu văn, không chỉ tên/DOI tồn tại; không thêm nguồn để đủ số.
- Word đang nhập OMML theo số thứ tự canonical. Khi đổi/thêm công thức phải kiểm đúng biểu thức, dấu, chỉ số và tham chiếu; đếm đủ equations chưa chứng minh nội dung đúng.
- Resolve runtime/render theo skill documents hiện hành và dependency loader. Không dùng hardcode renderer cũ cho lần bàn giao cuối. Render và xem từng trang mới; QA15trang cũ chỉ áp đúng hash bản cũ.

Legacy parity là nhánh tĩnh riêng: cùng8variants có SHA đã khóa, extractor legacy thật với source/version phù hợp và môi trường dependencies riêng, rồi so tọa độ/groups. Chỉ chạy trên benign fixtures, không chạy PE và không làm giả parity bằng cách sửa modern adapter cho giống. Kiểm khả năng runtime một đợt có giới hạn; nếu chưa có thì lưu blocker và giữ limitation, không biến thành M8 PASS hoặc chặn vô hạn việc đưa paper cho thầy.

## 7. P7 Hai gói bàn giao và17góp ý

1. **Publication package:** Word, journal PDF, LaTeX source/class/bst/bib/figures, supplement và bảng phản hồi. Tên/version chỉ rõ review; không để PDF build cũ lẫn với source mới.
2. **Scientific evidence package:** source/config/dependencies, protocols/seals/manifests, triggers, masks/removal receipts, audited exports và saved scores cần kiểm. Arrays/models lớn nếu không kèm phải có manifest và hướng dẫn lấy đúng identities. Ghi rõ giới hạn tái lập.

Kiểm CRC/hash và chạy từ ZIP giải nén: software tests thích hợp, saved-score arithmetic, canonical export và nguồn bảng/hình. Không gọi31smoke tests hoặc hash consistency là tái lập training độc lập. Bản Anonymous phải được kiểm cả metadata, tên file, log/path có thể lộ tác giả; hồ sơ Phúc đầy đủ giữ riêng, không tự đưa dữ liệu nhận dạng vào gói review ẩn danh.

| Góp ý | Cổng cần qua để chốt |
|---|---|
| Major3.1 Contribution | P3/P4, kết luận và đóng góp bám kết quả đã audit |
| Major3.2 Adaptive attacker | P2/P3/P4, giữ ba objectives/quyền oracle và negative outcomes |
| Major3.3 Cohort/seeds | P3/P4,5seeds/counts/SD/defined denominators, không pool source reuse |
| Major3.4 Headline threshold | P3/P4, Calibration-fixed là chính; retrospective chỉ phụ |
| Major3.5 Problem-space | Giữ PARTIAL/BLOCKED; có thể bổ sung benign parity nhưng chưa có malware-function proof |
| Major3.6 Access/budgets | P3/P4, trusted-data access, oracle cost và Shadow coupling rõ |
| Major3.7 Direct evasion | P4/P6, giữ diagnostic lịch sử đúng Development/cohort/scope |
| Major3.8 VMCnorm/MAX | P4/P6, Future Work, không claim improvement |
| Minor4.1 Ranks/ties | P1/P3/P4, strict ties/zero mass/rank resolution và model-specific thresholds |
| Minor4.2 FPR tails | P3/P4, count/n/intervals/exceedances và giới hạn calibration |
| Minor4.3 Split/time | P3/P4, roles và reuse rõ; không nhận temporal/family independence |
| Minor4.4 Model scope | P4/P6, LightGBM nhất quán |
| Minor4.5 Sanitizers | P2/P3/P4, đủ6configs; fixed5%-benign tách AC variable |
| Minor4.6 Writing/threats | P4/P6, biên tập sau audit, không che failure/limitations |
| Minor4.7 Tables/refs/layout | P1/P5/P6/P7, nguồn số chung, refs và mọi trang mới được kiểm |
| Minor4.8 Authors/anonymity | P6/P7 và nhóm xác nhận hồ sơ tác giả thật |
| Minor4.9 Latency | P4/P6, giữ việc bỏ số thiếu provenance |

Bảng phản hồi cuối cần vị trí section/page thật sau layout mới, kèm trạng thái: đã sửa nội dung, đã có bằng chứng, sửa một phần, hoặc thiếu đầu vào. Không gom cả17mục thành đã hoàn thành.

## 8. Việc cần người dùng hoặc nhóm cung cấp

Phần scientific review ẩn danh có thể hoàn tất mà không chờ nguồn malware mới. Hồ sơ nộp có tên cần nhóm xác nhận author order/corresponding author, affiliations, đóng góp, bio và các khai báo đúng thực tế; không tự điền thay.

Không lập thêm đợt M8 với bộ disarmed hiện tại. Nếu sau này có nguồn mẫu gốc hoặc artifacts khác, audit và lập cohort/oracle/protocol phiên bản riêng trước khi tích hợp; không sửa ngược selection của study đã khóa. Thầy/nhóm vẫn phải quyết định liệu đóng góp feature-space/evaluation với limitation hiện tại đủ để đi tiếp JSTIS hay bắt buộc mở rộng.

## 9. Cách báo tiến độ và định nghĩa hoàn tất

- Theo dõi bằng checkpoint có timestamp, số outcomes có receipts hợp lệ và process/lock thật. Không dùng file RUNNING cũ làm tình trạng sống.
- Sau một endpoint resume hoàn tất, đo throughput gồm embedding, retraining và I/O; bổ sung quan sát V3 trước khi đưa ETA tổng. Không hẹn giờ xong bằng training-only timers.
- Chỉ gọi **hoàn tất phần nghiên cứu cục bộ và bản review** khi các cổng nghiên cứu, authoring, references và đóng gói P0–P7 đạt phạm vi đã chốt: mọi run bắt buộc đủ hoặc N/A đúng protocol, audit khớp và tài liệu đồng bộ. Với references, trường chưa xác minh được phải được xử lý bằng thông tin nguồn đáng tin hoặc bỏ trường chưa chắc, không gắn cờ full verified khi còn lỗi. Nhánh parity có thể kết thúc bằng blocker được ghi rõ; M8 thiếu mẫu, hồ sơ tác giả và quyết định của thầy có trạng thái riêng.
- Không gọi bản review là bản sẵn sàng nộp báo chỉ vì có Word/PDF/ZIP. Lượt lập kế hoạch này không commit/push/upload/submit hoặc khởi chạy job.

## Nguồn đối chiếu trong workspace

- `outputs/jstis_self_service_2026_11_26/independent_completion/FORMAL_REGISTRY.json`, `FILTER_PROTOCOL.json`, phase statuses,42filter receipts/masks và resource profiles.
- `research/scripts/run_independent_filters.py`, `evaluate_independent_study.py`, `audit_independent_results.py`, `assemble_independent_article.py`, `build_ieee_word.py`, `build_independent_reproduction.py`.
- `output/jstis_independent_completion_2026_11_29/article_work_v8_phuc_2026_12_01/ASSEMBLY.json` và `BIBLIOGRAPHY_CHECKS.json`.
- `outputs/jstis_self_service_2026_11_26/independent_completion/phuc_return_2026_12_01/AUDIT_RECHECK.json` và `RESPONSE_MATRIX_WORKING.csv`.
- Các kiểm tra độc lập trong lượt lập kế hoạch chỉ đọc source/checkpoints/masks; không mở Final feature arrays hoặc thực thi PE.
