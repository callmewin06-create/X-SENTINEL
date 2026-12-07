# Kế hoạch tự hoàn thiện nghiên cứu và gói tái lập JSTIS

Ngày lập 26 tháng 11 năm 2026. **Cập nhật sau khi duyệt: đã triển khai đợt 1 A0/A1/A2 cho audit cục bộ.** Chi tiết tại `docs/reviews/JSTIS_SELF_SERVICE_STAGE1_2026_11_26.md`. Các mô tả bên dưới là thiết kế toàn kế hoạch; B/C/D/E chưa được coi hoàn tất. Chưa cấp dữ liệu mới hay chạy training.

**Kế hoạch hiện hành cho phần còn lại:** `docs/plans/JSTIS_INDEPENDENT_COMPLETION_PLAN_2026_11_26.md`, lập theo yêu cầu hoàn thiện độc lập, không chờ thành viên nhóm. Kế hoạch mới chốt direct simulated Reduced score-oracle và năm seeds; các phần surrogate-only/ba seeds dưới đây được giữ làm lịch sử, không tự dùng thay ngân sách/phạm vi mới. Kế hoạch mới đang chờ duyệt; lượt cập nhật này chưa triển khai thí nghiệm mới.

## Mục tiêu và phạm vi

Ưu tiên những khoảng trống nhóm có thể tự giải quyết từ code, dữ liệu và artifacts cục bộ: audit trigger PE/COFF, gói tái lập chạy được sau merge, một nghiên cứu Reduced-aware có protocol rõ, các adaptation sanitization và tùy chọn thêm seeds hoặc extractor parity tĩnh.

Kết quả mong muốn là bằng chứng có thể kiểm tra và kết luận đúng phạm vi. Không đặt điều kiện nghiệm thu rằng attack phải thắng, defense phải cải thiện hoặc số phải khớp ZIP bạn cùng nhóm. Thí nghiệm tự chạy là nghiên cứu mới của nhóm, không phải xác nhận hồi tố những thí nghiệm mà ZIP chưa bàn giao artifacts.

Giữ hướng evaluation và negative results trong LightGBM PE feature space. Không mở rộng UI/Jev AI, thay detector để cứu headline hoặc chạy malware trên host. Hồ sơ tác giả, quyết định khoa học của thầy và submission là công việc riêng.

Kế hoạch này bổ sung phần chủ động tự làm vào `JSTIS_SYNC_COMPLETION_PLAN_2026_11_26.md`. Không còn lấy việc chờ bạn cùng nhóm gửi đủ artifacts làm điều kiện cho mọi công việc; nếu artifacts đến sau, kiểm riêng, không trộn vào run mới.

## Căn cứ hiện có

- Source nghiên cứu ở `research/src`, `research/scripts`, `research/configs`; full evidence ở root `outputs`, dữ liệu ở root `data`. `research/outputs` chỉ là subset triển khai.
- Bản review đã bàn giao ở `output/jstis_audit_2026_11_26/`; frozen và fresh evidence cũ đã qua kiểm mới 4.737 assertions và 1.393 lượt hash. Đây là kiểm saved evidence, không phải retraining.
- Có ma trận EMBER2018/2024 cho attacker và evaluator cũ, full EMBER2018 arrays, metadata/archive V3 và BODMAS cục bộ. Không cần mặc định tải lại corpus. Chưa khẳng định còn đủ mẫu chưa được dùng cho một nghiên cứu mới.
- Một số audit/runner cũ suy root theo vị trí script, dẫn tới nhìn nhầm `research/outputs`. Các script/code đã nằm trong lock phải giữ nguyên bytes; thêm wrapper hoặc phiên bản mới thay vì sửa ngầm source đã khóa.
- Bảng main và paired-new-evasion supplementary dùng positive masks khác nhau. Chênh lệch 37,69/37,80 và các giá trị tương ứng không phải bằng chứng sai số; mọi exporter mới phải xuất rõ mask.

## Tài nguyên sau khi giải phóng RAM

| Tài nguyên | Đo tại thời điểm lập kế hoạch | Cách sử dụng dự kiến |
| --- | --- | --- |
| RAM vật lý | 15,31 GiB | Đọc theo batch/memmap, không nạp tất cả Fit hoặc SHAP vào RAM |
| RAM đang trống | 7,56 GiB, tăng từ khoảng 2,66 GiB | Đủ cho audit nhẹ; đo lại trước profile/training và theo dõi worker thực |
| CPU | 16 logical processors | Learner giữ 4 threads; mặc định chỉ một worker training |
| Ổ D trống | 44,14 GiB | Tái sử dụng arrays, một poison scratch buffer; không nhân bản corpus hoặc giải nén toàn V3 |
| GPU | Không phải điều kiện của kế hoạch này | LightGBM và các adaptation được thiết kế cho CPU |

RAM khả dụng là trạng thái tức thời, không phải cam kết tài nguyên cho toàn batch. Kiểm actual worker peak working set/commit, không dùng bộ nhớ của launcher làm đại diện. Sau profile, chỉ chạy job tiếp theo khi RAM khả dụng đủ peak đã đo cộng phần dự phòng cho hệ điều hành. Nếu chưa đủ, dừng ở trạng thái thiếu tài nguyên; không tự giảm số mẫu, boosting rounds hay candidate budget.

Disk gate: dự toán input mới, scratch, models, embeddings và logs trước mỗi đợt; giữ tối thiểu 10 GiB trống và cộng dự phòng 25% vào dự toán của đợt. Đây là chính sách vận hành dự kiến, không phải số liệu nhu cầu đã benchmark. Không tự xóa evidence, DB volumes hoặc dữ liệu gốc để lấy chỗ. Chưa cần mua phần cứng; chốt dự toán giờ chạy sau pilot đo thật.

## Thứ tự triển khai và phụ thuộc

| Đợt | Việc làm | Phụ thuộc | Đầu ra để nghiệm thu |
| --- | --- | --- | --- |
| A0 | Preflight, inventory và bảo vệ baseline | Duyệt kế hoạch | Resource/dependency report, input manifest, size forecast |
| A1 | Audit PE/COFF của trigger | A0 | Per-endpoint/per-unique CSV, rule evidence, category overlap |
| A2 | Portable saved-evidence audit và gói tái lập | A0; tích hợp A1 sau khi có | CLI mới, bảng tái tạo, package manifest, README và smoke/full modes |
| B0 | Protocol Reduced-aware và kiểm dữ liệu chưa dùng | A0/A2 | Threat model, metadata ledger, roles, budget và evaluation gate |
| B1 | Pilot phát triển và đo chi phí | B0; đủ tài nguyên | Guard tests, clean/poison worker profile, trajectory pilot |
| B2 | Ma trận Reduced-aware chính thức | B1 đạt nghiệm thu; đủ held-out | 18 logical arm outcomes tối đa, locked evaluation, count/n/FPR |
| C | Spectral/Activation và controls | Attack endpoints B2 đã khóa; Final còn niêm phong | Fixed-budget comparison và AC diagnostic riêng |
| D | Thêm seeds và parity tĩnh nếu cần | Có câu hỏi cụ thể và input phù hợp | Báo cáo bổ sung có phạm vi, không tự mở rộng mọi nhánh |
| E | Audit độc lập kết quả mới và cập nhật paper | Chỉ nhận kết quả qua cổng tương ứng | Paper/supplement/bảng phản hồi và package version mới |

Sau khi kế hoạch được duyệt, cổng kỹ thuật quyết định tiếp tục hay ghi trạng thái còn thiếu; không mặc định mỗi bước đều cần xin duyệt lại. Thay đổi phạm vi nghiên cứu, ngân sách hoặc threat model ngoài kế hoạch phải được trình bày rõ trước khi chạy.

## A0 Preflight và bảo vệ evidence

1. Tách hai root thành tham số rõ: `source-root` sở hữu source/configs, `artifact-root` sở hữu data/outputs. Ghi Python/package versions, NumPy/LightGBM, CPU threads và paths đã resolve.
2. Dùng môi trường nghiên cứu theo `research/pyproject.toml` và `research/requirements-lock.txt`, NumPy 1.26.4; không chạy nhầm root V3 NumPy 2. Chỉ kiểm dependencies cần cho từng mode, không kéo model AI hay GPU stack không liên quan.
3. Khóa baseline manifest cho frozen-primary và locks/results/models/scores của fresh study cũ. Kiểm trước/sau mỗi đợt; mismatch phải dừng và điều tra.
4. Kiểm input tồn tại, hashes/schema/shape từ metadata, quyền đọc/ghi và dự toán disk. Không mở feature vectors của held-out mới cho mục đích debug.
5. Các outputs mới dùng namespace riêng, dự kiến `outputs/jstis_self_service_2026_11_26/`. Tên mới không biến input đã quan sát thành held-out mới. Output tồn tại phải resume đúng lock hoặc từ chối; không ghi đè.

**Nghiệm thu:** thiếu file/dependency được báo rõ, không thành PASS; không model fitting, DB/API mutation hoặc thay evidence trong preflight.

## A1 Audit tĩnh trigger PE/COFF

### Nguồn và mẫu số

Inventory từ:

- `outputs/primary/{dataset}/protocol_v2/seed_*/*/rate_*/attack.json`.
- `outputs/jstis_revision_2026_11_09/attacks_v2/{dataset}/seed_*/static_attempts.json`.
- Các adaptive winner trong `{asr_only,vmc_aware}.json` của cùng cell.
- Mapping/version/types từ `research/src/xsentinel/schema.py`.

Kiểm kê đọc metadata sơ bộ cho 102 logical endpoints, gồm 54 frozen, 36 static và 12 adaptive winners; canonical hóa sơ bộ cho 57 unique specifications. **Phải tính lại và xuất manifest khi triển khai**, không coi 102 là 102 trigger độc lập hoặc coi số sơ bộ này là kết quả khoa học đã nghiệm thu. Không cộng toàn bộ 207 candidate fits vào cùng mẫu số 102.

Khóa identity theo schema fingerprint và các cặp index/value float32 được sắp xếp; xử lý signed zero, duplicate coordinates, nonfinite và schema mismatch. Báo endpoint-weighted và unique-spec counts riêng.

### Rules và cách diễn giải

Code mới dự kiến: `research/src/xsentinel/revision/trigger_invariants.py`, entrypoint `research/scripts/audit_trigger_invariants.py`, tests trong `research/tests/`.

Các rule đầu tiên chỉ dùng necessary constraints có căn cứ extractor/PE semantics: section subset không vượt total khi cả hai bị buộc bởi target; section headers phải vừa trong file size khi các target thực sự xác định các đại lượng đó; giới hạn Windows image sections với assumptions về image/parse rõ ràng. Không áp integer/uint32 constraints trực tiếp lên mọi scalar đã được float32 hóa, hashed hoặc normalized.

Mỗi rule xuất feature names/indices/values, điều kiện áp dụng và lý do. Phân loại riêng:

- `HARD_CONTRADICTION`: mâu thuẫn có chứng minh dưới preconditions đã nêu.
- `UNRESOLVED_REALIZATION`: inverse construction hoặc collateral/coupled edits chưa được chứng minh.
- `NO_CONTRADICTION_FOUND`: chưa thấy mâu thuẫn theo bộ rule này, không phải chứng nhận binary khả thi.
- `NOT_APPLICABLE` và `ERROR`: thiếu field/assumption hoặc lỗi input; không đổi thành pass/fail khoa học.

Hash/histogram targets không tự thành impossible. Khi trigger không đặt một coordinate cần cho rule, không tự điền bằng một binary giả định. Nếu làm audit trên trigger–source pairs thì thêm một phân tích có mẫu số riêng.

**Nghiệm thu:** tests bao phủ V2/V3, reordered targets, duplicates/schema sai, known size/section contradiction, benign fixture nhất quán, thiếu field và hash-only edits. Category union/overlap không đếm lặp specification. Mọi số summary tái tạo từ per-row CSV/JSON. Không thực thi PE và không báo malicious functionality.

## A2 Gói tái lập chạy được sau relocation

Entry point mới dự kiến:

```text
python research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/<new_run>/audit --mode preflight
python research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/<new_run>/saved_audit --mode saved-evidence
python research/scripts/audit_research_release.py --source-root research --artifact-root . --output outputs/<new_run>/trigger_audit --mode trigger-invariants
```

Đây là giao diện dự kiến, chưa có implementation trong lượt lập kế hoạch. Wrapper/versioned adapter dùng source/config/artifacts paths rõ ràng, không import trực tiếp script có top-level side effects và không sửa bytes code đã có recorded hashes. Không fallback sang deployment subset rồi báo full-evidence PASS.

Saved-evidence mode kiểm locks, code/model/score hashes, source IDs, eligibility/success/paired masks, strict `score > tau`, FP/TP/n, ASR/post-ASR/FPR, macro means/SD và positive-mask labels. Tiếp nhận logic của `output/jstis_audit_2026_11_26/evidence_audit/verify_local_provenance.py` vào adapter có tests, không coi vị trí file hiện tại là giao diện portable.

Package gồm source, pinned requirements, protocol/configs, manifest, table/figure exporters, README và dữ liệu smoke hợp lệ để chia sẻ. Full evidence lớn hoặc hạn chế phân phối có hướng dẫn cung cấp riêng. Không kèm `.venv`, credentials, DB dumps hoặc chép nguyên repository hiện tại làm anonymous release.

**Nghiệm thu:** chạy từ working directory khác, paths có Unicode/spaces vẫn ra cùng scientific summary. Tests trên fixture/copy phải bắt file thiếu, sửa một byte, schema mismatch, path escape và output collision. Tiny smoke PASS và full-evidence PASS là hai trạng thái khác nhau. Không cần database/UI để tái tạo bảng khoa học; chưa upload remote.

## B0 Protocol cho Reduced-aware

### Câu hỏi và threat model

Đánh giá liệu tối ưu toàn bộ công thức Reduced trên một surrogate mà attacker tự xây có chuyển thành né được defender trên dữ liệu đánh giá mới hay không. **Tên đúng là surrogate Reduced-aware transfer**, chưa phải tối ưu exact deployed policy nếu attacker không biết reference ranks/thresholds thật.

Ba arms chính: ASR-only, VMC-aware, surrogate Reduced-aware. Cùng learner, poisoning rate, poison source IDs, K10/A10 domain, initialization, proposal mechanics và candidate budget. Cả ba arms đều được cấp cùng quyền truy cập surrogate benign pools, dù objective ASR/VMC không bắt buộc dùng chúng. Đây là quyền truy cập được khai báo cho study mới; không gọi đây là cùng access budget tuyệt đối với study cũ.

Attacker có riêng 500 benign surrogate Reference và 2.000 benign surrogate Calibration. Khóa IDs và giữ disjoint với defender held-out; tái tính ranks/threshold cho từng poisoned candidate. Không mở defender Reference/Calibration/Confirmation/Final để chọn winner. Objective Reduced-aware tối đa joint classifier-and-surrogate-detector evasion trên fixed clean-original eligible Search IDs; áp cùng classifier/utility feasibility screen. Tie rules, pool size, alert operator và cache keys phải được chốt trước run.

Nếu yêu cầu của thầy là feedback trực tiếp từ endpoint defender thật, cần arm oracle-access riêng với query budget rõ. Không âm thầm cấp dữ liệu evaluator cho optimizer rồi gọi là threat model cũ. Arm oracle này là mở rộng tùy chọn, không nằm trong budget ba arms dưới đây và không được coi đã hoàn tất chỉ nhờ surrogate result.

### Dữ liệu

Ưu tiên EMBER2018/2024 đang có để mở rộng trực tiếp nghiên cứu chính; không thêm BODMAS chỉ để khớp số trong ZIP chưa xác minh.

Có thể tái sử dụng Fit/Selection/Search cũ làm **historical attacker development pools**, công khai reuse và ràng buộc này. Không hứa có thêm một Fit 200K hoàn toàn mới cho mỗi dataset: các số nguồn còn lại ở kế hoạch 09/11 là trước batch đã hoàn tất.

Steward chỉ dùng metadata để kiểm ledger lịch sử mới nhất, gồm cả study 09/11, public Shadow, pilot, latency và các thí nghiệm đã quan sát. Cấp riêng các defender roles mới: Confirmation 10.000 balanced, Reference 500 benign, Calibration 2.000 benign và Final 20.000 balanced; thêm surrogate pools 2.500 benign. Quy tắc source partition, dedup, parse flags, sample sizes và seed phải khóa trước materialization. V3 đọc có giới hạn từ archive có sẵn, không giải nén toàn bộ.

Nếu cấp được như trên, riêng arrays float32 cho 35.000 records mới mỗi dataset cần khoảng 0,65 GiB tổng V2+V3, chưa tính IDs, metadata, scratch/models/embeddings. Đây là phép tính dung lượng arrays, không phải tổng chi phí run.

**Cổng quyết định:** phải kiểm đủ fresh IDs thực tế và toàn bộ overlap. Nếu không đủ, không gọi Final cũ là mới. Chọn một phương án khoa học rõ: lấy thêm nguồn hợp lệ; hoặc chỉ làm retrospective stress diagnostic và giữ claim hẹp. Không phát headline unbiased replication từ dữ liệu đã dùng để phát triển protocol.

## B1 Pilot và kiểm kỹ thuật

1. Kiểm RAM/disk/dependencies rồi chạy clean-profile tuần tự trên cấu hình learner dự kiến. Đo actual worker peak RAM, commit, CPU và wall time.
2. Pilot development-only trên một dataset và một seed, ba arms, bốn logical candidates mỗi arm, shared initialization. Tối đa 12 logical evaluations và 10 unique poisoned fits do warm start chung; reuse chính xác có thể giảm số fit thật.
3. Giữ 500 rounds/Fit size nếu dùng pilot để dự toán full fit. Nếu thêm tiny smoke thì phải ghi rõ nó chỉ kiểm plumbing, không đại diện chi phí hoặc effectiveness.
4. Test optimizer không đọc forbidden roots; objective/ranking chọn đúng trên synthetic arrays; ranks/ties/zero-attribution/strict thresholds; deterministic resume; cache key đúng data/model/proxy/config/code hashes; lỗi hạ tầng không biến thành `NO_VALID_ATTACK`.

Pilot chỉ dùng development để sửa kỹ thuật, không mở held-out mới. Khóa formal code/config sau pilot; pilot outcomes không trộn vào bảng formal. Chỉ dự báo thời gian toàn batch khi có thời gian fit và scoring thật. Reduced-aware cần scoring surrogate Reference/Calibration cộng objective pool, nên cùng 16 fit candidates không đồng nghĩa cùng chi phí CPU với VMC-aware.

## B2 Ma trận Reduced-aware chính thức

| Thành phần | Quy mô dự kiến |
| --- | --- |
| Datasets | EMBER2018, EMBER2024 |
| Seeds | 17, 29, 43 |
| Arms | ASR-only, VMC-aware, surrogate Reduced-aware |
| Budget | 16 logical candidates mỗi arm, gồm initialization |
| Arm endpoints | 18 |
| Logical evaluations | 288 |
| Unique poisoned fits | Tối đa 276 khi shared initialization được cache đúng; có thể ít hơn do exact reuse |
| Clean main / Behavioral auxiliaries | Tối đa 6 / 6; chỉ reuse nếu toàn bộ inputs/config/code identity khớp; Full là secondary |

Không lặp lại toàn bộ 36 fresh static attempts. Sáu A10 CountAbsSHAP initializations cũng là static controls khi phù hợp full cache identity. Model-fit cache và objective-score cache phải tách; thêm proxy ranks đòi hỏi score cache đúng version/pool mới.

Giữ learner, rate 2% all-fit, K10, constraints và no-quota như protocol mới đã chốt. Không tăng budget đến khi Reduced-aware thắng. Mọi cell dừng/không có attack hợp lệ đều có status, không bỏ để làm đẹp summary.

Global lock tất cả planned arms/cells trước khi evaluator mở bất kỳ dữ liệu defender mới nào. Confirmation chỉ screen classifier success/utility, không chọn lại winner theo detector recall. Sau lock, evaluator dựng ranks/calibration riêng mỗi poisoned model; không tune bằng Final.

Nếu thực hiện cả C trên cùng Final, dùng hai barrier: khóa attacks trước khi mở Confirmation/Reference/Calibration; sau đó khóa toàn bộ filter configs, removal masks và retrained model hashes của C **trước khi mở Final cho cả B2 và C**. Có thể hoàn thành training B2 và C nối tiếp mà chưa xem Final. Nếu quyết định mở Final B2 trước rồi mới thiết kế C, C phải có Final mới riêng hoặc được gắn nhãn post-hoc/retrospective. Không dùng kết quả B2 Final để chọn phương pháp C rồi báo cả hai là một đánh giá độc lập.

**Báo cáo bắt buộc:** per-seed count/n, ASR, clean-trigger ASR, paired-new/lost gain, clean accuracy/TPR/FPR, detector recall trên successful-eligible và paired-new masks, post-defense ASR trên fixed eligible, benign FPR/exceedances và CP95 pointwise. So sánh cặp arms trên cùng source IDs và common-success intersection; macro mean/sample SD không phải independent-file sample size. Báo logical evaluations, process attempts, unique fits, runtime/memory/cost riêng.

**Nghiệm thu không phụ thuộc chiều kết quả:** hash/protocol/access checks đạt; đủ planned statuses; không leakage hoặc unexplained mismatch; negative outcomes và FPR vượt mục tiêu đều được giữ. Nếu không đủ fresh evaluation, kết quả chỉ mang nhãn retrospective diagnostic theo quyết định ở B0.

## C Sanitization với Spectral và Activation Clustering

Đầu vào ưu tiên cùng study EMBER: hai attack types là A10 CountAbs static control và selected Reduced-aware model, hai datasets, ba seeds. Tối đa 12 attack endpoints. Không cố tái tạo headline BODMAS 0,51% hoặc 54 fits từ ZIP bằng cách đổi thiết kế cho khớp.

### Ma trận tối thiểu dự kiến

| Nhóm | Configs | Budget và diễn giải | Số retraining configurations tối đa |
| --- | --- | --- | --- |
| Matched-budget | Random removal, IF top32, Spectral trên SHAP, Spectral trên leaf representation | Loại 5% benign-labelled candidate pool, tức 5.000/100.000 = 2,5% toàn Fit 200K | 4 × 12 = 48 |
| Diagnostic riêng | AC-style trên SHAP và leaf representation | Theo quy tắc cluster đã khóa; budget thực đo có thể thay đổi, không gộp vào bảng 5% | 2 × 12 = 24 |
| Unfiltered | Model attack gốc | Reuse endpoint trước lọc, không tự train lại chỉ để đủ bảng | Không thêm fit nếu identity khớp |

Tổng trên là tối đa **72 planned filter–endpoint retraining configurations**, không phải cam kết 72 unique model fits. Endpoint không có valid Reduced-aware attack thì N/A có lý do; exact reuse hoặc không loại record có thể giảm số fits thật. Nếu sau này cần AC capped 5%, thêm adaptations có tên rõ, tối đa 24 configurations nữa; không gọi bản capped là nguyên bản AC. Phần mở rộng này chưa nằm trong mức tối thiểu.

Khóa source-method fidelity trước formal run: model tạo embedding, class conditioning, centering/scaling, dimension reduction, SVD/KMeans seeds/hyperparameters, cluster-selection rule, handling degeneracy, known/unknown poison fraction và quyền dữ liệu. Các adaptation phải được gọi đúng tên, không kết luận mọi implementation Spectral/AC thất bại. Đối chiếu bản gốc [Spectral Signatures](https://proceedings.neurips.cc/paper/2018/file/280cf18baf4311c92aa5a042336587d3-Paper.pdf) và [Activation Clustering](https://arxiv.org/pdf/1811.03728) trước khi chốt adaptation; không suy method correctness từ tên thuật toán.

Tái sử dụng phần tái dựng poison/removal/retraining của `research/scripts/run_training_defense_2026_10_27.py` qua adapter mới, không mang theo cách reuse historical Final vào study mới. IF32 cũ chọn coordinates bằng SHAP trên 500 trusted benign Reference records; nếu giữ implementation này thì khai báo nguồn truy cập đó và cấp cùng quyền cho các comparator. Không gọi nhánh đó là hoàn toàn training-only/no trusted data. Nếu chọn selector training-only thì dùng tên/version baseline khác và kiểm riêng.

Không dùng poison IDs hoặc Final scores để chọn embedding, K, cluster hoặc ranking. Poison IDs chỉ dùng đánh giá sau khi khóa removed IDs. Các representation lấy từ suspicious model/pool theo protocol, không mượn clean labelled oracle không khai báo.

### Tài nguyên và kiểm chứng

SHAP tính theo batch/memmap; top32 IF giữ mapping/version rõ. Leaf codes xử lý sparse, reduction chỉ fit trên training candidate pool nếu phương pháp đã khóa yêu cầu; không dựng dense one-hot trên toàn bộ leaves. Mọi preprocessing làm thay đổi phương pháp phải ghi rõ và có kiểm fidelity. Không lưu một bản dense SHAP đầy đủ cho mọi endpoint cùng lúc.

Pilot một endpoint/representation để đo RAM/disk và kiểm cluster behavior trước full matrix. Test meaningful gồm planted-outlier/synthetic mixture, determinism, removed IDs thuộc đúng class/candidate pool, budget rounding/ties, không lọc bằng poison-label oracle và no-change case. Tests chỉ xác minh implementation, không chứng minh hiệu quả trên malware.

Mỗi kết quả giữ candidate/removed IDs, poison/clean removal counts, embedding/config/model hashes, pre/post classifier ASR, clean utility và chi phí. Nếu đo detector sau retraining, dựng reference/calibration riêng cho model mới theo protocol đã chốt; không reuse threshold model cũ và không coi classifier false positives là detector FPR.

**Nghiệm thu:** matched-budget và variable-budget AC tách rõ; đủ statuses/counts và unfiltered/random controls; summary sinh từ per-cell records, không từ ảnh hoặc bảng gõ tay.

## D Các nhánh tùy chọn có cổng

### Thêm seeds

Chỉ thêm khi trả lời câu hỏi cụ thể về variability, không để tăng vẻ lớn của bảng. Đăng ký trước seeds và toàn bộ arms cần so sánh, giữ cùng eval protocol; nếu đã dùng Final để chọn mở rộng thì phải nói đây là follow-up sau quan sát, không pooled pre-registered replication. Seeds thêm không biến source IDs lặp thành dữ liệu độc lập. Chưa chạy MalConv/model family mới trong kế hoạch tối thiểu này.

### Extractor parity tĩnh trên benign fixtures

Kiểm legacy extractor dựng được không và có cùng bytes PE gốc không. Chạy modern adapter và legacy trong môi trường riêng, khóa versions/hashes, so per-coordinate values/parse flags theo schema và chốt tolerances trước khi nhìn diff. Tận dụng `research/src/xsentinel/data/pe.py` và fixture artifacts; không bật raw V3 binary extraction chỉ vì có `data/v3_raw.py`.

Nếu không dựng được legacy runtime hoặc thiếu cùng binary gốc, đầu ra là báo cáo thiếu điều kiện, không phải parity PASS. Hai fixtures chỉ cho bounded comparison, không chứng minh cả corpus hoặc malicious functionality. Không sửa/execute malware trong nhánh này.

## E Đưa kết quả vào paper

Chỉ nhận bảng/figure có source artifacts và audit đạt. Sinh chung CSV/JSON canonical cho Word/LaTeX/supplement, giữ positive masks, calibration-fixed/retrospective labels, actual FPR, all-attempt statuses và scientific scope đồng nhất. Source paper hiện tại vẫn là baseline review; tạo version mới, không ghi đè ZIP nhận được hoặc review đã bàn giao.

Vẽ lại hình từ số đã kiểm; render và xem toàn bộ trang sau thay đổi. Cập nhật response matrix theo từng góp ý: đã thực nghiệm, đã giới hạn claim hoặc còn mở. Nếu surrogate-only thì không gạch yêu cầu exact-policy oracle là hoàn tất. Nếu binary chỉ audit tĩnh thì không gạch malware-function preservation.

## Những phần nằm ngoài khả năng tự chốt trong kế hoạch này

- Functionality của active malware: cần corpus hợp lệ, oracle cho từng hành vi và VM lab phù hợp; không có trong phạm vi training/vector/static audit.
- Authorship/order/affiliation/funding/conflicts và phê duyệt AI disclosure: nhóm xác nhận thông tin thật.
- Tính mới đã đủ cho JSTIS: thầy đánh giá nội dung, không suy ra từ số lượng tests/fits hoặc giao diện.
- Xác nhận Exp 1–3 của bạn cùng nhóm: vẫn cần artifacts của chính họ nếu muốn xác nhận đúng các số đã báo; nghiên cứu mới không thay thế provenance lịch sử.
- Upload anonymous repo, push hoặc submission: không thực hiện trong các đợt local nêu trên nếu chưa có chỉ dẫn tương ứng.

## Gói triển khai đề nghị duyệt trước

**A0 → A1/A2** là ưu tiên ngay sau duyệt: độc lập với training mới và đủ nhẹ với máy hiện tại. Sau đó **B0/B1**, chốt tài nguyên và tính hợp lệ của held-out rồi mới **B2**. **C** dùng attack outputs đã khóa của B2, tuân thủ barrier chung trước Final nếu dùng cùng tập đánh giá. **D** chỉ mở khi có câu hỏi và input rõ. **E** nhận kết quả từng đợt đã audit, không phải chờ mọi tùy chọn hoàn tất mới có bản review tiếp theo.

Chưa có bước triển khai nào trong file này được đánh dấu hoàn tất chỉ vì đã có kế hoạch.
