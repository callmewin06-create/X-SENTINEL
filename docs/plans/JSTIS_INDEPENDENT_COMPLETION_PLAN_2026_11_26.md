# Kế hoạch hoàn thiện JSTIS bằng nguồn lực của hai bên

Ngày lập 26 tháng 11 năm 2026. **Đã được người dùng duyệt triển khai toàn bộ. Đang thực hiện; chưa hoàn tất nghiên cứu hoặc paper.** Trạng thái thực tế và checkpoint nằm ở `outputs/jstis_self_service_2026_11_26/independent_completion/STUDY_STATUS.json`; phần mô tả khảo sát dưới đây là thông tin tại lúc lập kế hoạch.

## Quyết định và điểm kết thúc

Tự hoàn thành nghiên cứu mới và bản paper để thầy đánh giá, không chờ thành viên khác cung cấp code/model/log cho Exp 1–3 trong ZIP. Không sử dụng những số liệu chưa kiểm chứng đó như mục tiêu phải tái tạo. Khi có artifacts của người khác sau này, kiểm riêng; không để chúng chặn pipeline này.

Sau khi duyệt toàn kế hoạch, triển khai liên tục đến bộ bàn giao cuối qua các cổng kỹ thuật bên dưới. Không dừng ở audit, pilot hoặc một milestone để hỏi lại có làm tiếp không. Nếu gặp lỗi kỹ thuật, sửa/resume đúng protocol; nếu thiếu tài nguyên, báo đúng thiếu gì. Thay đổi ngoài phạm vi, ngân sách hoặc threat model cần được nêu rõ, không tự giảm yêu cầu để báo hoàn tất.

Điểm kết thúc là: kết quả mới có provenance và audit; paper Word/LaTeX/PDF/supplement đồng bộ; response matrix từng góp ý; gói tái lập cục bộ có source/config/locks/IDs/model-score manifests và hướng dẫn. Đây là hoàn thiện trong phạm vi nghiên cứu đã khai báo, không phải bảo đảm thầy/tạp chí chấp nhận hoặc chứng minh malware ngoài thực tế còn chức năng.

Kế hoạch này là nguồn hiện hành cho phần công việc còn lại, thay thế phần B–E chưa triển khai của `JSTIS_SELF_SERVICE_IMPLEMENTATION_PLAN_2026_11_26.md`. Đợt 1 đã hoàn tất được giữ nguyên; không làm lại chỉ vì đổi kế hoạch.

## Phần đã có và không cần chờ ai

- Audit đợt 1: 102 logical endpoints, 57 unique trigger specifications; 6 specifications có hard contradictions theo assumptions, 36 unresolved, 15 chưa thấy contradiction. Không chứng nhận binary feasibility từ nhóm cuối.
- CLI audit source/artifact roots, 13 tests và portability check đã chạy; saved-evidence kiểm 4.737 assertions và 1.399 hash comparisons, gồm 216 frozen-primary files.
- Có source LightGBM/TreeSHAP, dữ liệu EMBER2018/2024 và sáu archive V3 cục bộ, models/scores/locks của nghiên cứu cũ. BODMAS cũng có nhưng không cần thêm dataset này vào nhánh chính chỉ để khớp ZIP.
- Bản review và supplementary hiện có là baseline. Audit đợt 1 chưa được ghép vào paper; các thí nghiệm mới dưới đây chưa chạy.

## Dữ liệu đã kiểm được ở mức metadata

Đã truy vấn read-only các SQLite nguồn và ledger, chưa mở vectors của các mẫu mới. Sau khi loại 622.688 IDs trong ledger lịch sử cùng toàn bộ roles của study tháng 11 đã hoàn tất, số ứng viên có nhãn còn lại là:

| Dataset | Train benign | Train malware | Official test benign | Official test malware |
| --- | ---: | ---: | ---: | ---: |
| EMBER2018 | 23.380 | 39.033 | 71.976 | 72.024 |
| EMBER2024 | 934.951 | 939.945 | 247.940 | 248.000 |

Nguồn kiểm: `data/ember2018_full/audit.sqlite`, `data/ember2024_primary_source_v2/audit.sqlite`, `outputs/jstis_revision_2026_11_09/fresh_metadata_v2/steward.sqlite` và `AUDIT.json` tương ứng. Những số này chỉ nói về exposure được kiểm kê cục bộ, không chứng minh không có unknown external exposure, near duplicates hoặc family/time overlap. Phải cập nhật và hash inventory khi triển khai.

Phương án mặc định tái sử dụng Fit/Selection/Search lịch sử, công khai reuse. Không cố cấp một Fit 200K hoàn toàn mới cho EMBER2018 vì số ứng viên hiện tại không đáp ứng. Cấp mới mỗi dataset:

- Confirmation: 10.000, cân bằng hai lớp.
- Defender Reference: 500 benign; Calibration: 2.000 benign.
- Final: 20.000, gồm 10.000 mỗi lớp, từ official test.
- Dự trữ 2.500 benign nếu sau này cần nhánh surrogate tùy chọn; nhánh oracle chính không cần chúng.

Nhánh chính cần thêm 7.500 benign và 5.000 malware từ train, cùng 10.000 mỗi lớp từ test: metadata hiện có đủ. V2 dùng arrays/memmap có sẵn; V3 chọn bằng metadata rồi vectorize có giới hạn từ archive đã có, không giải nén toàn bộ. Khoảng 0,60 GiB là dung lượng float32 của các arrays mới cho cả hai datasets, chưa gồm IDs, scratch, models và embeddings.

## Cấu hình mặc định và ngân sách

### Direct Reduced-aware thay cho kết thúc bằng surrogate

Nhánh chính là **simulated defender-score-oracle Reduced-aware**. Oracle tính đúng Reduced với ranks/threshold của từng candidate model trên defender Reference/Calibration đã khóa. Optimizer chỉ nhận Search scores/flags và feedback đã quy định, không nhận raw trusted vectors hoặc Confirmation/Final.

Đây là threat model mạnh hơn study cũ: cho phép feedback từ defender policy. Không gọi nó là hidden-reference attacker, hoặc nói calibration còn độc lập với quá trình thích nghi. Kết quả về Final FPR là quan sát thực nghiệm, không phải chứng nhận FPR quần thể. Protocol separation không phải bằng chứng cách ly mật mã.

Cả ba arms có cùng quyền truy cập cho phép, learner, nguồn dữ liệu, poison IDs, K10/A10, initialization và budget. Objective khác nhau:

- ASR-only: tối đa classifier ASR, theo feasibility/tie rules đã khóa.
- VMC-aware: tối thiểu mean VMC trên fixed objective pool, giữ các ràng buộc classifier/utility.
- Reduced-oracle-aware: tối đa tỷ lệ né đồng thời classifier và actual Reduced trên fixed clean-original eligible Search denominator.

Khóa cách xử lý ties, zero mass, exact repeated triggers, score dtype/batching và strict `score > tau` trước chạy. Không dùng Conditional recall đơn lẻ để chọn winner khi các arms có ASR khác nhau. Không đổi winner bằng Confirmation/Final. Không có candidate hợp lệ thì giữ `NO_VALID_ATTACK`, không chọn best-infeasible để lấp bảng.

Surrogate-transfer là ablation tùy chọn, không phải điều kiện bắt đầu hoặc kết thúc nhánh chính; không được dùng kết quả surrogate để gạch mục direct actual-policy là đã hoàn tất.

### Năm seeds được đăng ký trước

Để chủ động bổ sung variability, dùng 17, 29, 43, 59, 71 cho study mới. Chạy ba seeds đầu rồi hai replications nhưng khóa kế hoạch cả năm trước khi xem bất kỳ Final result nào. Không chọn giữ seeds theo kết quả. Năm seeds vẫn dùng chung source pools: không phải năm tập dữ liệu độc lập và không tự tạo population-level power.

| Công việc | Budget mặc định tối đa |
| --- | ---: |
| Adaptive endpoints | 2 datasets × 5 seeds × 3 arms = 30 |
| Candidate evaluations | 30 × 16 = 480 logical evaluations |
| Poisoned model fits | Tối đa 460 unique fits với shared initialization; exact reuse có thể giảm |
| Clean main / Behavioral | Tối đa 10 / 10; Full secondary, chỉ reuse khi identity khớp |
| Static controls | 10 A10 CountAbs initializations, không chạy lại toàn bộ 36 selector attempts |
| Sanitization attack endpoints | Tối đa 20: static initialization và selected Reduced-oracle winner mỗi cell |
| Filter/retraining configurations | Tối đa 120: 20 endpoints × 6 configs |

Logical evaluations, process launches và unique fits là các số khác nhau. Endpoint không có selected valid attack có trạng thái/N/A; không ép đủ 20 successful attacks. Không train lại cùng model/mask nếu full cache key và provenance cho phép reuse chính xác.

Ngân sách này lớn hơn plan ba seeds trước đó: 480 thay 288 logical evaluations, 120 thay 72 filter configurations. Đây là thay đổi được trình bày để duyệt trước triển khai, không tự mở rộng sau khi nhìn kết quả.

## Các đợt triển khai đến sản phẩm cuối

| Đợt | Tôi tự thực hiện | Sản phẩm và cổng nghiệm thu |
| --- | --- | --- |
| 1 | Cập nhật baseline/exposure inventory, role steward và resource preflight | `BASELINE_LOCK`, `DATA_AVAILABILITY`, role IDs, hashes; overlap bằng 0 theo protocol |
| 2 | Code oracle, optimizer, evaluator và data-access guards mới | Tests về actual-policy scores, budget, forbidden roles, cache identity và resume; không sửa code đã khóa cũ |
| 3 | Engineering pilot và resource profile | Một cell, 4 candidates/arm, đo actual worker RAM/time/disk; không claim effectiveness từ pilot |
| 4 | Chạy 30 adaptive endpoints và khóa kết quả lựa chọn | 480 logical evaluations tối đa, full trajectories, models, statuses và `ALL_ATTACKS_LOCKED` |
| 5 | Tạo removal masks, chạy 6 sanitizer configs trên endpoints đã chốt | Removed IDs, embedding/model hashes, all statuses, `ALL_FILTERS_LOCKED`; Final vẫn niêm phong |
| 6 | Mở Final và đánh giá một lần theo protocol | Per-cell scores, count/n, FPR, utility, paired contrasts; summary và audit độc lập |
| 7 | Thử parity tĩnh trên benign fixtures đang có | Per-coordinate diff nếu dựng được hai extractor; nếu thiếu điều kiện thì báo đúng giới hạn và hướng xử lý |
| 8 | Đồng bộ paper, response matrix và gói tái lập | Word, PDF, LaTeX, supplement, evidence index, reproduction package và report phần còn mở |

### Đợt 1 Khóa dữ liệu và bảo vệ lịch sử

Giữ riêng code/protocol/output namespace mới, dự kiến `outputs/jstis_self_service_2026_11_26/independent_completion/`, arrays ở một run-specific data directory. Hash trước/sau cho evidence cũ. Cập nhật ledger bằng toàn bộ sources đã sử dụng đến thời điểm triển khai, không chỉ dùng lại danh sách 09/11. Chốt seed phân chia, official partitions, parse-flag policy, class counts và near-duplicate limits trước khi materialize.

IDs/labels được steward dùng để stratify; optimizer không được đọc Final/Confirmation X/y. Không gọi một thư mục mới là một hold-out mới nếu nó chứa records đã quan sát. Nếu kiểm toàn vẹn nguồn thất bại, sửa nguồn/materialization hoặc lấy đúng bản công khai có provenance; không quay về Final cũ rồi báo fresh replication.

### Đợt 2 Oracle và code mới

Tái sử dụng các hàm train, component scores, rank/threshold, canonical trigger và proposal mechanics hiện có; viết versioned runner/ranking/cache adapter mới. Không sửa bytes `sequential.py`, runner/evaluator và source đã thuộc old locks để ép study mới vào lịch sử cũ.

Oracle sở hữu defender Reference/Calibration. Khóa IDs, score definition và oracle code trước candidate đầu tiên. Với mỗi candidate, oracle tạo ranks/calibration đúng model và trả feedback trên fixed Search objective IDs. Ghi query count, score rows, nội bộ Reference/Calibration scoring cost và số candidate; cùng fit budget không có nghĩa cùng walltime/query cost.

Tests có ý nghĩa: oracle khớp scorer canonical trên toy/numerical cases; strict ties, zero mass và threshold; từng objective chọn đúng winner; không truy cập forbidden roles; output collision/path escape; model cache khác score cache; infrastructure failure không thành scientific negative result; resume không vượt budget. Test pass không thay kết quả hiệu quả thực nghiệm.

Mở rộng audit mới bằng study config/manifest riêng thay vì dùng hardcoded 48 attempts của audit cũ để báo PASS cho study mới. Old-study audit vẫn giữ scope cũ và dùng kiểm bảo vệ baseline.

### Đợt 3 Pilot chỉ dùng development

Pilot một dataset/seed, ba arms, bốn logical candidates mỗi arm: tối đa 12 evaluations và 10 unique poisoned fits với initialization chung. Giữ learner/Fit đại diện nếu dùng để đo chi phí. Tiny smoke riêng chỉ kiểm plumbing.

Sau pilot sửa lỗi kỹ thuật, khóa formal code/config mới. Pilot metrics không trộn vào formal means, không mở Final và không dùng chúng để chọn một threat model thuận lợi hơn. Chốt ETA từ fit, TreeSHAP, oracle và embedding profiles thực tế; không hứa deadline chỉ dựa trên số model.

### Đợt 4 và 5 Khóa attacks rồi khóa filters trước Final

Trình tự bắt buộc:

1. Khóa data roles và oracle Ref/Cal/code trước search. Oracle được phép dùng Ref/Cal trong search theo threat model mới; không áp barrier hidden-reference cũ một cách mâu thuẫn.
2. Chạy đủ các planned arm outcomes và khóa toàn bộ trajectories/winners/model hashes trước mở Confirmation. Infrastructure failures được resume theo identity cũ, không sinh thêm candidates ngoài budget.
3. Confirmation chỉ screen classifier/utility. Giữ selected Search-valid endpoints kể cả Confirmation fail với cờ rõ; không chọn lại winner bằng held-out detector outcomes.
4. Khóa filter protocol trước formal filter run; tạo masks và retrained models, giữ tất cả trạng thái. Không đọc Final để chọn representation, clusters, budget hoặc seeds.
5. Khóa tất cả removal masks/models và planned evaluation endpoints rồi mới mở Final chung cho adaptive và sanitization studies.

Nếu đã xem Final rồi đổi scientific design, study mới phải có protocol/version và evaluation scope khác; không âm thầm sửa rồi công bố như cùng lần đánh giá niêm phong.

## Sanitization được tự triển khai thế nào

Sáu configurations và unfiltered baseline:

| Nhóm | Methods | Mẫu số budget |
| --- | --- | --- |
| So sánh fixed-budget | Random removal, IF32, Spectral-style SHAP, Spectral-style leaf | 5% benign-labelled Fit: 5.000/100.000, bằng 2,5% toàn Fit |
| Diagnostic riêng | AC-style SHAP, AC-style leaf | Theo cluster rule đã khóa; báo removal count thực tế, không gộp vào claim tất cả cùng 5% |
| Baseline | Unfiltered poisoned model | Reuse model attack gốc nếu identity đúng |

Đối chiếu paper/source phương pháp gốc trước khi chốt adaptation: centering/class conditioning, suspicious model tạo embedding, scaling/SVD, clustering, seeds, cluster-selection rule, degeneracy và quyền dữ liệu. Leaf ID dạng số không được mặc định là khoảng cách Euclidean; dùng representation có căn cứ, sparse khi cần. Nếu thêm capped-AC thì là adaptation mới có tên riêng và ngân sách khác, chưa nằm trong mức 120 configurations.

Poison ground-truth IDs chỉ cho evaluator tính poison recovery sau khi mask đã khóa, không được dùng chọn representation/cluster/removal rule. IF32 cũ chọn feature bằng SHAP trên 500 trusted benign Reference records: nếu giữ cách đó, khai báo và cấp cùng quyền truy cập cho các comparator; không tự gọi baseline là no-trusted-data.

SHAP/embeddings tính theo batch/memmap; không dense one-hot toàn bộ leaf space. Chỉ giữ một working embedding/scratch buffer khi xử lý tuần tự. Lưu source/model/config/embedding hashes, removed IDs và recipe để tái tạo, không nhân bản toàn Fit cho mọi candidate.

Đánh giá cả poison TP/n, unpoisoned records removed/n, pre/post classifier ASR, paired evasion và clean accuracy/TPR/FPR. Nếu báo detector sau retraining thì phải dựng reference/calibration riêng model mới. Không lẫn classifier false positives với detector FPR, hoặc xếp training sanitizers như equal-access per-input detectors.

## Đánh giá và audit kết quả

- Cố định clean-original eligible denominator theo dataset/seed. Báo ASR, post-defense ASR trên denominator chung, recall trên successful-eligible và paired-new masks, common-success intersections, clean-trigger ASR và utility.
- Báo per-seed count/n, mean/sample SD giữa năm seeds và pointwise CP95 đúng scope. Không gộp source IDs lặp thành independent files; không gọi five seeds là five independent data replications.
- Giữ Final FPR thực tế và exceedances. Không tune thresholds bằng Final để đạt bảng đẹp. Ref/Cal dùng thích nghi qua oracle làm mất cơ sở nhận independent calibration certification; nói rõ giới hạn.
- Kiểm model/trigger/score/code hashes, locks, source IDs, strict threshold và regenerated summaries bằng auditor riêng với runner. Các trường hợp zero/N/A/failure có lý do, không bị drop.
- Không yêu cầu attack thành công hoặc sanitizer thắng để nghiệm thu. Kết quả âm đúng protocol vẫn được đưa vào báo cáo.

## Parity tĩnh trên dữ liệu lành tính

Tự kiểm cùng bytes của hai benign fixtures và dựng legacy/modern extractor trong môi trường tách biệt, có source/version pin. Nếu chạy được, xuất differences theo coordinate/group, parse flags, targets và tolerances đã khóa. Không thực thi malware hoặc tự suy raw V3 extraction từ JSON converter.

Nếu legacy runtime không dựng được hoặc thiếu binary gốc, báo chính xác dependency/input còn thiếu và thử giải quyết từ nguồn công khai/cục bộ hợp lệ. Không coi một file báo thiếu là parity PASS. Từ hai fixtures không suy parity toàn corpus; static parity không chứng minh malware functionality.

## Tài nguyên và khối lượng thực tế

Lần kiểm trong lượt lập kế hoạch: RAM tổng 15,31 GiB, đang trống khoảng 7,54 GiB; ổ D khoảng 44,13 GiB; 16 logical CPUs. Mặc định một training worker, learner 4 threads; không cần GPU cho phạm vi này.

Đo actual worker working set/commit, dự báo disk và giữ headroom trước mỗi đợt. Sau checkpoint thành công có thể tái sử dụng/xóa scratch do run mới sở hữu, nhưng giữ models, scores, logs, locked manifests và dữ liệu gốc. Không tự kill ứng dụng của người dùng hoặc xóa evidence cũ để lấy RAM/disk. Nếu cần bạn để máy chạy hoặc giải phóng tài nguyên, báo yêu cầu cụ thể; đây là hỗ trợ từ bạn, không phải phụ thuộc thành viên nhóm.

Study cũ có 207 unique poisoned fits với tổng training timers khoảng 10,87 giờ. Nếu chỉ nhân tỷ lệ để hình dung tải, 460 fits tương đương khoảng 24,2 giờ **training-only** ở chi phí trung bình cũ; 120 filter retrains có thể khác vì data/representation khác. Đây không phải ETA end-to-end, không gồm SHAP/oracle/embeddings/I/O/clean fits và chưa trừ cache reuse. ETA khả dụng chỉ chốt sau pilot.

Không giảm từ năm xuống ba seeds hoặc giảm rounds/samples vì thiếu tài nguyên mà không trình bày thay đổi scope trước Final. Nếu resource gate cho thấy kế hoạch không chạy được trên máy hiện tại, báo nút thắt và phương án cụ thể, không báo nghiên cứu hoàn tất.

## Bàn giao cuối và việc cần từ bạn

Tôi tự hoàn thành code, chọn/kiểm dữ liệu theo protocol, thực nghiệm, audit, bảng/hình, paper, response matrix và gói tái lập. Không cần thành viên nhóm gửi thêm artifacts để làm những việc đó.

Bạn chỉ cần hỗ trợ khi thực sự có việc không thể suy từ source: duy trì máy/tài nguyên chạy; quyết định thay đổi phạm vi ngoài kế hoạch; cung cấp/xác nhận thông tin cá nhân/tác giả nếu muốn tạo bản có tên. Khi chưa có metadata tác giả, vẫn hoàn tất bản anonymous review, không chờ để dừng nghiên cứu.

Sản phẩm dự kiến:

1. `STUDY_STATUS.json`, protocol/configs, exposure/role manifests, trajectories, selected models, filter masks, per-cell scores và audit reports.
2. Một canonical CSV/JSON export làm nguồn chung cho toàn bộ tables/figures; source regenerate và evidence index.
3. Paper Word, PDF template JSTIS, LaTeX source và supplementary phiên bản mới ở `output/jstis_independent_completion_2026_11_26/`.
4. Response matrix đối chiếu 17 mục góp ý đã lưu: mục nào có thực nghiệm mới, mục nào sửa diễn giải/phạm vi, mục nào thực sự còn ngoài scope. Không đổi nhãn tất cả thành đã giải quyết.
5. Gói source/config/dependencies/smoke tests cùng phần model-score evidence được phép cung cấp, hoặc manifest và data-access instructions rõ cho phần lớn. Kiểm từ bản copy/extracted package, không chỉ chạy trong working tree.
6. Bản tóm tắt cho thầy: câu hỏi nghiên cứu, kết quả, giới hạn và những quyết định khoa học còn cần thầy đánh giá.

Active-malware functionality không phải claim của nhánh chính khi chưa có corpus/VM/functionality oracle. Đồng thuận tác giả, plagiarism report từ công cụ thực tế, tài khoản upload và quyết định nhận bài không thể tự tạo bằng code; chúng không cản hoàn tất bộ review khoa học cục bộ. Không tự gửi email, push, upload anonymous repo hoặc submit trong kế hoạch local này.

## Điều kiện đánh dấu hoàn tất

Chỉ đánh dấu phần hoàn thiện độc lập xong khi các planned runs có đủ kết quả hoặc trạng thái thiếu có căn cứ; audit không còn mismatch chưa giải thích; paper và supplement khớp evidence; bảng phản hồi đúng trạng thái; toàn bộ trang được render/kiểm; package được chạy thử. Không dừng ở câu “đã viết code” hoặc “tests passed”.

Nếu một hạng mục bắt buộc chưa thực hiện được, báo phần chưa hoàn tất và nguyên nhân cụ thể. Không dùng limitation paragraph thay cho một thí nghiệm đã cam kết trong kế hoạch này.
