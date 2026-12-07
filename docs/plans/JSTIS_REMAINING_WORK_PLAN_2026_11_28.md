# Kế hoạch xử lý phần còn lại để bạn xem xét

Ngày cập nhật: 28/11/2026. **Bản đề xuất cho lượt tiếp theo; lượt này chỉ lập kế hoạch.** Job attack matrix đã được duyệt từ trước tiếp tục chạy. Không mở Confirmation/Final, sửa implementation khoa học hay khởi chạy thí nghiệm mới trong lượt lập kế hoạch này.

Tài liệu này cụ thể hóa phần còn lại của `JSTIS_INDEPENDENT_COMPLETION_PLAN_2026_11_26.md`, giữ ngân sách và phạm vi đã chốt. Không thay protocol của batch đang chạy, không dùng kết quả pilot làm kết quả formal và không biến bàn giao ZIP cho Phúc thành bằng chứng M8 đã hoàn tất.

## 1. Checkpoint thực tế

Đối chiếu lúc 18:12 ngày28/11/2026 (UTC+7):

- Historical audit đã PASS:4.737 assertions,1.399 hash comparisons,216 frozen-primary files được bảo vệ.
- Metadata roles mới và Reference/Calibration của cả hai datasets đã có. Arrays V3 tái materialize khớp hash cả6files của lần preflight.
- Pilot đã khóa:12logical evaluations,7unique poisoned fits; formal registry/source snapshot đã tạo.
- Formal matrix đang ở EMBER2018/seed17;0/10cells đã có seal tại checkpoint. Trạng thái này không phải ETA hoặc khẳng định0cell ở thời điểm người đọc mở tài liệu sau này.
- Đối chiếu mọi source trong `FORMAL_REGISTRY.json.code`: chưa có byte nào thay đổi. Confirmation và Final mới chưa materialize.
-22tests của oracle/gates/filter helpers/trigger audit đã đạt. Helper lọc chưa phải pipeline sanitization end-to-end.
- Gói Phúc v2 đã tạo, thử15lượt gọi lệnh từ ZIP giải nén. Đây là gói intake VM/corpus/oracle và work order; chưa nhận evidence malware mới.
- Chưa có kết quả Final của study mới, paper cuối sau study mới, hoặc reproduction package cuối.

`MATRIX_STATUS.json` cùng logs/cell receipts là nguồn xem tiến độ; `STUDY_STATUS.json` cũ là saved observation, cần cập nhật trong lượt triển khai sau. Khi báo tình trạng phải đọc checkpoint mới, không dùng số liệu trong kế hoạch như trạng thái sống.

## 2. Thứ tự thực hiện và điều kiện nghiệm thu

| Ưu tiên | Việc làm | Đầu ra bắt buộc | Điều kiện qua cổng |
|---|---|---|---|
| P0 | Hoàn thành attack matrix đang chạy |10cell seals,30arm outcomes,trajectories,model/trigger hashes,global attack seal |480logical evaluations,≤460unique poisoned fits; đủ selected/no-valid statuses; hạ tầng lỗi phải resume đúng identity |
| P1 | Hoàn thiện runner lọc và evaluator/auditor ở các file mới |Protocol riêng,tests,cache keys,resource profiles,registry endpoints/configs |Không sửa source đã khóa của attacks; tests kiểm sai dữ liệu/mask/hash phải fail; không đọc held-outs để chỉnh phương pháp |
| P2 | Kiểm Confirmation sau global attack seal |Classifier/utility screens và cờ từng endpoint |Giữ Search-selected winner kể cả Confirmation fail; không chọn winner khác bằng Confirmation |
| P3 | Tạo masks và huấn luyện lại6sanitizer configs |Removal IDs/masks,embedding recipes/hashes,models,statuses,global filter seal |Đủ mọi planned endpoint/config hoặc N/A có lý do; masks/models được khóa trước mọi Final access |
| P4 | Đánh giá Final theo hợp đồng đã khóa |Per-sample scores/predictions,metrics,count/n,CP95,paired contrasts,5-seed summaries |Đúng mẫu số/threshold/model-specific calibration; đủ negative outcomes và FPR exceedances |
| P5 | Audit độc lập và canonical export |Audit report,CSV/JSON chung,tables/figures,evidence index |Tái tính từ saved scores khớp; evidence cũ không đổi; không có mismatch chưa giải thích |
| P6 | Đồng bộ paper và17mục phản hồi |Word,LaTeX,PDF,supplement,response matrix,bản tóm tắt cho thầy |Cùng số/cùng claim; từng trang được render và kiểm; trạng thái từng góp ý trung thực |
| P7 | Đóng gói tái lập và review cuối |Source/config/dependencies/locks/manifests,README,gói reproduction |Chạy được từ bản giải nén; phần dữ liệu/model lớn có manifest và hướng dẫn; nhóm/thầy quyết định bản nộp |

Trong khi attack job chạy, sau khi bạn xem xét kế hoạch, có thể phát triển các file mới cho P1, rà bibliography và dựng khung bảng/paper. Mọi training/embedding nặng chạy tuần tự; không mở worker huấn luyện thứ hai. Nội dung kết quả chỉ điền sau audit.

## 3. Các việc kỹ thuật còn thiếu cần xử lý thật

### 3.1 Giữ batch đang chạy có thể tái lập

- Giữ2datasets,5seeds17/29/43/59/71,3objectives và16candidates/arm như registry. Không giảm samples/rounds/seeds để rút thời gian.
- Đóng băng toàn bộ đường dẫn trong registry, kể cả `study_contract.py`, shared training/scoring/schema functions và hai attack runners. Viết downstream validator ở module mới; không vá helper đang được batch khóa.
- Phân biệt logical evaluations, candidate fits, cached/shared models và process launches. Static initializer có thể trùng winner; không tính thành hai model độc lập.
- Kiểm các cell receipts, source/pool/model hashes và completeness trước chấp nhận global attack seal. `NO_VALID_ATTACK` là kết quả khoa học; crash/RAM gate là incomplete infrastructure.
- Cập nhật trạng thái có timestamp và resume instructions, giữ logs lỗi; không ghi xong toàn bộ khi mới đủ code hoặc pilot.

### 3.2 Hoàn thiện sanitization orchestration

Hiện đã có các helper spectral/AC. Random/IF32 mới có recipe và logic tham chiếu, còn thiếu wiring, reconstruction, masks, data buffers, retraining/cache và receipts của study mới.

- Sửa trường hợp lấy mẫu silhouette có thể thành5.001 dù recipe ghi tối đa5.000. Khóa sampler và tests cho cluster cực nhỏ, singleton, cluster bằng nhau và rank0 trước formal filtering.
- Bộ tái dựng dùng trigger/poison IDs/seed/labels đã khóa để tạo đúng poisoned Fit và đối chiếu hashes với attack artifact. Thuật toán chọn mask không nhận poison truth hoặc dùng recovery để chọn/tune representation. Evaluator chỉ tính poison recovery sau khi mask đã seal. Đây là phân quyền theo pipeline/API, không nhận đã có cách ly mật mã.
- Ràng buộc cache bằng actual Fit/poison/mask/data identity, learner/schema/code/seed. `train()` hiện kiểm params/seed/rows/model hash nhưng riêng nó chưa chứng minh training bytes giống nhau.
- Tạo embeddings bằng batch/memmap; leaf là sparse tree-specific one-hot, không dùng khoảng cách trên numeric leaf IDs và không tạo dense one-hot toàn corpus.
- Đo RAM/disk của embeddings và retained-data buffer trước khi retrain. Lần formal retrain đầu, sau khi protocol đã khóa, là checkpoint đo actual worker peak/time; không tự thêm engineering fits ngoài ngân sách đã duyệt.
- Chỉ dọn scratch thuộc run mới sau checkpoint thành công; giữ models, masks, scores, configs và logs.

Endpoint registry: tối đa20endpoints = static initialization và Search-selected Reduced-oracle winner của mỗi dataset/seed. Initializer vẫn ghi validity flags; không gọi một static control chưa đạt screen là một attack đã confirmed. Không có selected Reduced winner thì các configs tương ứng ghi N/A với lý do, không thay bằng best-infeasible. Confirmation fail không phải lý do chọn lại hoặc bỏ endpoint đã chọn trên Search.

| Config | Budget và cách báo |
|---|---|
| Random |Đúng5.000/100.000 benign-labelled Fit rows; RNG độc lập với poison selector |
| IF32 |Cùng5.000rows; Top32 từ suspicious-model SHAP trên500trusted Reference; khai báo quyền access |
| Spectral-style SHAP |Cùng5.000rows; class-conditioned centered signed-SHAP representation |
| Spectral-style leaf |Cùng5.000rows; centered sparse leaf-category representation |
| AC-style SHAP |Variable removal theo rule đã khóa; không gọi cùng budget5% |
| AC-style leaf |Variable removal theo rule đã khóa; không gọi cùng budget5% |

Tối đa120formal filter/retrain configurations; số unique fits có thể ít hơn do exact reuse/no-removal. Giữ một outcome cho mọi planned config. Zero-removal có thể reuse unfiltered model khi full identity khớp, với status riêng và provenance. Không ép phương pháp phải thắng.

### 3.3 Khóa evaluator và auditor mới trước Final

- Chốt phương pháp/đối chứng, comparisons, masks, prediction threshold, score dtype/batching, strict `score > tau`, zero-mass policy và schema mapping trước mở Final.
- Fixed denominator là clean-original eligible malware theo dataset/seed; báo successful-eligible, paired-new và common-success masks rõ ràng. Giữ counterfactual clean model trên triggered input.
- Nếu đo detector sau retrain, dựng lại reference ranks và calibration cho chính model mới trên các pools đã khóa; không lấy threshold của model trước lọc dùng lại.
- Ref/Cal được oracle tái sử dụng thích nghi trong search. Chỉ báo empirical Final FPR và uncertainty theo scope; không nhận calibration độc lập hay bảo đảm FPR quần thể≤1%.
- Full/Shadow giữ đúng bảng quyền dữ liệu và coupling. Các baseline đã xác minh được tái dùng đúng protocol; không chọn baseline/hyperparameter bằng Final.
- Kiểm đầy đủ endpoint/config coverage ở downstream validator trước phát `ALL_FILTERS_LOCKED`. Helper barrier hiện có mới kiểm kind/cells/hashes, chưa tự chứng minh120filter outcomes đầy đủ.
- Auditor mới nhận registry/manifests và tái tính từ saved arrays. Không dùng audit hardcoded48attempts của study cũ làm PASS cho study mới.
- Báo per-model count/n và pointwise CP95; macro mean/sample SD theo5seeds. Source IDs lặp giữa seeds không trở thành files độc lập hoặc5datasets độc lập.

Trình tự dữ liệu bắt buộc:

`all attacks locked → Confirmation screen không reselection → all masks/models + evaluation contract locked → Final → audit → paper`.

## 4. Việc VM của Phúc và cách tích hợp

Bạn gửi gói `PHUC_M8_VM_HANDOFF_2026_11_28_v2.zip`; Phúc trả `PHUC_GUI_LAI_01.zip`. Mình tiếp tục nhánh cục bộ trong lúc chờ.

1. Kiểm manifest/version/hashes/IDs, giữ cả failed/incomplete rows và source/disarmed declarations.
2. Review oracle/source, raw logs, runtime và original-function evidence theo mẫu/family. `INPUTS_READY_FOR_REVIEW` chỉ là đủ cấu trúc để review; hash đúng không chứng minh log hoặc nhãn đúng.
3. Chốt cohort/roles, inputs, oracle, controls, trigger và extractor/model protocol trước lượt đo mới. Với cohort/oracle cụ thể mới xây harness/lệnh thực thi phù hợp; không dùng generic process-alive để nhận PASS.
4. Nếu đủ điều kiện, lập đợt original–edited trên VM của Phúc, giữ failures và kiểm đầy đủ target. Phần này phụ thuộc đầu vào trả về, chưa nằm trong480attack/120filter configs đang chạy.
5. Chỉ thêm kết quả ASR/recall binary khi có functioning-original eligibility, paired functionality và extractor/model compatibility phù hợp. Nếu chưa đạt thì paper giữ claim feature-space và ghi M8 còn mở.

Cục bộ có thể thử legacy/modern extractor parity tĩnh trên cùng bytes của hai benign fixtures, dùng môi trường dependencies riêng. Báo per-coordinate/group differences và phạm vi runtime thực tế; không gọi thiếu dependency là parity PASS. Không chạy lại40ca C2 đã nghiệm thu nếu file/runtime/oracle không đổi. Bằng chứng benign không chứng minh malware functionality.

## 5. Đối chiếu đủ17góp ý

Tên mục là tóm tắt nội bộ từ ma trận đã lưu, không phải trích nguyên văn lời thầy.

| Mục | Phần còn lại trong đợt này | Điều kiện đóng đúng phạm vi |
|---|---|---|
| Major3.1 Đóng góp |P5–P6; nhóm/thầy review framing |Title/Abstract/Conclusion cùng phạm vi evaluation/negative results trong LightGBM; đóng góp có artifact và giới hạn |
| Major3.2 Attacker bias/adaptive |P0–P5 |Đủ30arm outcomes/trajectories; quyền Reduced oracle/adaptive Ref-Cal reuse ghi rõ; không trộn pilot vào formal |
| Major3.3 Cohort/seeds |P0/P4/P5 |Đủ5seeds và các trạng thái; count/n,mean/SD đúng đơn vị; công khai data reuse |
| Major3.4 Headline thresholds |P4–P6 |Calibration-fixed làm kết quả chính; retrospective FPR-cap chỉ phân tích phụ; tái kiểm mọi headline |
| Major3.5 Problem-space |Parity cục bộ và nhánh Phúc ở mục4 |Giữ audit/benign evidence đúng scope; functioning-malware proof chỉ đóng khi có đủ evidence riêng |
| Major3.6 Clean budgets/Shadow |P4–P6, reuse evidence cũ đã kiểm |Bảng access/cost và Shadow coupling chính xác; không bắt chạy lại old budget experiments chỉ vì đổi layout |
| Major3.7 Direct evasion |P5–P6, giữ diagnostic đã có |Provenance,Development subset,clean-trigger/paired-new và giới hạn suy luận rõ; không đổi thành binary proof |
| Major3.8 VMCnorm/MAX |P6 |Giữ Future Work; không nhận improvement chưa validation hoặc mở rộng thí nghiệm ngoài plan |
| Minor4.1 Ranks/ties/fusion |P1/P4/P5/P6 |Tái kiểm strict ties,zero mass,rank resolution và batching; phân biệt Reference500 với Calibration2000 |
| Minor4.2 FPR tails |P4–P6 |Báo Final FPR/counts/intervals/exceedances thật; không tune bằng Final và không gán nguyên nhân thiếu chứng cứ |
| Minor4.3 Split/time |P0/P5/P6 |IDs/exposure kiểm được; Fit/Selection/Search reuse và roles mới rõ; không nhận temporal/family independence chưa đo |
| Minor4.4 Model scope |P6 |LightGBM nhất quán toàn bài; chưa mở MLP/MalConv |
| Minor4.5 Spectral/Activation |P1–P5 |Đủ6configs với masks/models/statuses; budget5%-benign tách AC variable; gọi đúng tên adaptation |
| Minor4.6 Văn phong/Threats |P6 |Biên tập sau kết quả, bỏ lặp và claim vượt dữ liệu; giữ giới hạn/failures |
| Minor4.7 Bảng/ref/layout |P5–P7 |Canonical export dùng chung; citations/captions/crossrefs đúng; mọi trang Word/PDF/supplement được kiểm |
| Minor4.8 Authors/anonymity |P6–P7 và nhóm xác nhận |Anonymous package/metadata được audit; hồ sơ tác giả/thông tin khai báo do tác giả thật xác nhận |
| Minor4.9 Latency provenance |P6, giữ phương án bỏ số thiếu provenance |Không mượn timing cấu hình khác; chỉ thêm benchmark mới nếu có quyết định và protocol/resource budget riêng |

## 6. Những quyết định cần nhóm/thầy

- Chấp thuận framing LightGBM/feature-space/evaluation và mức đóng góp; thầy đánh giá có đủ cơ sở đi tiếp JSTIS hay yêu cầu mở rộng problem-space/model family.
- Hiểu và thống nhất threat model score-oracle mạnh hơn, phạm vi6sanitizer adaptations và cách khai báo reuse; không viết như hidden-reference attack hoặc chính xác nguyên bản phương pháp neural.
- Nếu muốn dùng thêm số từ ZIP BODMAS của nhóm: cung cấp scripts/models/IDs/logs/scores, audit riêng rồi mới tích hợp; không để chúng thay đổi selection của batch đang chạy.
- Tác giả xác nhận order/corresponding author/affiliations/email/ORCID/contributions/funding/conflicts/AI disclosure và nội dung bản nộp. Không tự ký thay hoặc tự tạo plagiarism report.
- AI disclosure phải phản ánh đúng việc đã hỗ trợ code, phân tích và biên tập khi thực tế có sử dụng; không tự mô tả là chỉ formatting/plotting. Bibliography phải được đối chiếu nguồn gốc và câu trích dẫn, gồm datasets, LightGBM/TreeSHAP, attack và các sanitizer adaptations; rà cả yêu cầu nguồn của góp ý cũ, không thêm tài liệu chỉ để đủ số.

Các xác nhận này không cản hoàn tất anonymous scientific-review package cục bộ. Phát hành GitHub, email và submission không thực hiện trong lượt lập kế hoạch này. Đề xuất khi code từng phần đã ổn định thì commit theo nhóm thay đổi, kèm status; artifacts lớn dùng manifests/ZIP phiên bản riêng, giữ một nguồn manuscript chính.

## 7. Tài nguyên và định nghĩa hoàn tất

- Một training worker, learner4threads; đo actual peak cho filtering/evaluation thay vì lấy clean-fit peak làm chứng nhận đủ RAM.
- Giữ tối thiểu10GiB disk trống và forecast reserve trước đợt mới. Không xóa evidence cũ hay kill ứng dụng của bạn để lấy tài nguyên.
- Pilot EMBER2018 ghi mean poison-training116,30giây/fit; nhân460≈14,86giờ chỉ riêng training trong giả định chi phí pilot. Đây không phải giờ hẹn xong: V3,SHAP/oracle,embeddings,retraining,I/O,audit/paper còn thêm chi phí.
- Khi lỗi hạ tầng, giữ checkpoint và resume đúng identity; không giảm khoa học hoặc đổi nhãn thành negative result để báo xong.

Điểm bàn giao cuối: kết quả/status đầy đủ; protocol/code/locks/model-score manifests; auditor và canonical export; Word/LaTeX/PDF/supplement; response matrix17mục; một trang tóm tắt cho thầy; reproduction package đã kiểm từ bản giải nén; danh sách chính xác phần chưa chứng minh.

Chỉ gọi **hoàn tất phần nghiên cứu cục bộ đã cam kết** khi mọi run bắt buộc đã xong, các N/A khoa học đúng protocol có lý do, audit khớp và tài liệu đồng bộ. Matrix vẫn phải đủ10cells/480logical evaluations; lỗi hạ tầng hoặc run bắt buộc chưa chạy xong vẫn là chưa hoàn tất. Bằng chứng chức năng malware, đồng thuận tác giả và quyết định khoa học của thầy được ghi trạng thái riêng; không tự đổi tất cả thành “đã xử lý”.
