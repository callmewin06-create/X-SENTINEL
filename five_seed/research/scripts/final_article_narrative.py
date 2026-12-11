"""Editorial interpretation of the audited five-seed study; no scientific fitting."""
import csv,re,statistics
from pathlib import Path

EN='''We evaluate attribution-based backdoor triage in LightGBM portable executable classifiers using historical benchmarks and a registered five-seed study on EMBER2018 and EMBER2024. Three poisoning objectives share a declared search budget; six training-data sanitization adaptations are assessed on static and Reduced-oracle endpoints. At fixed Calibration thresholds, mean Reduced recall changes from 50.48 and 34.99 percent for ASR-only search to 0.01 and zero percent for direct Reduced-oracle search, while classifier attack success remains 99.46 and 98.11 percent. IF32 lowers these attack-success rates to 90.09 and 87.31 percent at a fixed removal budget. AC-style removal sometimes suppresses attacks but incurs large benign-data removal and utility loss. Counts, uncertainty and common-success comparisons delimit these observations. The results support a construction-dependent failure of the evaluated triage rule, not universal evasion or preservation of malicious executable functionality.'''
VI='''Nghiên cứu đánh giá sàng lọc backdoor dựa trên đóng góp đặc trưng trong bộ phân loại PE LightGBM qua benchmark lịch sử và thí nghiệm năm seed trên EMBER2018, EMBER2024. Ba mục tiêu đầu độc có cùng ngân sách tìm kiếm; sáu cách lọc dữ liệu được đánh giá sau huấn luyện lại. Tại ngưỡng Calibration cố định, recall Reduced trung bình giảm từ 50,48 và 34,99 phần trăm với ASR-only xuống 0,01 và không phần trăm với Reduced-oracle, trong khi ASR vẫn đạt 99,46 và 98,11 phần trăm. IF32 giảm ASR còn 90,09 và 87,31 phần trăm. AC có thể chặn tấn công nhưng loại nhiều dữ liệu lành tính và giảm độ chính xác. Kết quả cho thấy giới hạn của cơ chế sàng lọc đã xét, chưa chứng minh né tránh phổ quát hoặc bảo toàn chức năng malware.'''


def common_success(base,table):
    with (base/'audit_final_v1/common_success.csv').open(encoding='utf8',newline='') as f:source=list(csv.DictReader(f))
    data=[]
    for ds in ('EMBER2018','EMBER2024'):
        for left,right in [('asr_only','vmc_aware'),('asr_only','reduced_oracle'),('vmc_aware','reduced_oracle')]:
            rows=[r for r in source if r['cell'].startswith(ds+'/') and r['left']==left and r['right']==right and r['method']=='X_primary_reduced']
            if len(rows)!=5:raise ValueError('Common-success seed coverage')
            valid=[r for r in rows if int(r['n'])>0]
            def mean(side):return f'{100*statistics.mean(int(r[side+"_tp"])/int(r["n"]) for r in valid):.2f}' if valid else '--'
            names={'asr_only':'ASR-only','vmc_aware':'VMC-aware','reduced_oracle':'Reduced-oracle'}
            data.append([ds[-4:],names[left]+' / '+names[right],str(min(int(r['n']) for r in rows))+'--'+str(max(int(r['n']) for r in rows)),mean('left'),mean('right')])
    return (r'\subsection{Comparisons on Common Successful Inputs}'+'\n'
       'Table~\\ref{tab:common_five} evaluates each pair on the same source-aligned successful-input intersection within each seed. '
       'The differences therefore persist after aligning the success denominator. The direct Reduced-oracle objective is not uniformly better than the VMC-aware objective: VMC-aware already produces zero observed Reduced recall in both datasets, while direct optimization produces five detected inputs in one EMBER2018 seed. '
       'The ASR-only mean also masks large seed variation, including one seed with zero Reduced recall on each dataset. These are bounded-search outcomes under the stated oracle, not a ranking of optimal attacker strategies.\n'+
       table('Reduced recall on common-success intersections. The two recall columns use identical inputs within a pair/seed and are macro means in percent. N is the range of per-seed intersection sizes; reused source records are not independent new files.',
       'tab:common_five',['Data','Left / right objective','N range','Left recall','Right recall'],data))


def findings(base):
    with (base/'audit_final_v1/per_seed.csv').open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
    reduced=[r for r in rows if r['detector']=='X_primary_reduced'];unfiltered=[r for r in reduced if r['filter']=='unfiltered']
    n=sum(float(r['fpr'])>.01 for r in unfiltered);alln=sum(float(r['fpr'])>.01 for r in reduced)
    worst=max(int(r['fp']) for r in reduced)
    return r'''\subsection{Removal Budgets Utility and False Positives}
IF32 has the lowest mean remaining classifier ASR among the four matched-budget filters for each reported dataset--endpoint combination. However, on Reduced-oracle attacks its remaining ASR is still 90.09 percent on EMBER2018 and 87.31 percent on EMBER2024. Neither this result nor low detector recall establishes a generally effective defense.

AC-SHAP removes all 4,000 poisons from each static initializer and produces zero classifier ASR, but its mean removal counts are 47,117 and 35,039.6 benign-labelled records. Clean accuracy falls from 96.14 to 83.15 percent on EMBER2018 and from 97.27 to 87.04 percent on EMBER2024. Classifier false-positive rates rise to 31.08 and 25.02 percent; these differ from detector-alert FPR. Successful-input recall is undefined in all five static AC-SHAP seeds because no classifier-successful inputs remain, not zero. For Reduced-oracle with AC-SHAP, recall is defined in only two of five EMBER2018 seeds and four of five EMBER2024 seeds; the mean across defined outcomes must not be interpreted as a five-seed detection rate. Large removal budgets, seed variation and utility losses prevent a matched-budget superiority claim.

''' + f'Reduced exceeds 1 percent empirical Final benign FPR in {n}/40 unfiltered endpoints and {alln}/160 endpoints including filters; the largest count is {worst}/10,000. These are point estimates on shared benign source records, not independent trials or simultaneous certificates. All fixed Calibration thresholds and exceedances remain reported.\n'


def finalize(tex,base):
    tex=re.sub(r'(\\textit\{Abstract\}---).*?(\}\s*\\medskip)',lambda m:m[1]+EN+m[2],tex,count=1,flags=re.S)
    tex=re.sub(r'(\\textit\{Tóm tắt\}---).*?(\}\s*\\medskip)',lambda m:m[1]+VI+m[2],tex,count=1,flags=re.S)
    # Move bulky historical displays to a separate, retained historical source.
    for label in ('tab:static','tab:retrospective','fig:budget'):
        pattern=r'\\begin\{(table\*?|figure\*?)\}.*?\\end\{\1\}'
        tex=re.sub(pattern,lambda m:'' if '\\label{'+label+'}' in m[0] else m[0],tex,flags=re.S)
    tex=tex.replace('Table~\\ref{tab:static}','The historical supplement').replace('Table~\\ref{tab:retrospective}','The historical supplement')
    start=tex.index('\\section{Discussion and Threats to Validity}')
    end=tex.index('\\section{Conclusion}',start)
    discussion=r'''\section{Discussion and Threats to Validity}
RQ1 concerns construction dependence. Frozen restricted attacks sometimes yield nontrivial concentration recall, while quota-free adaptive objectives produce failures. The new ASR-only means are 50.48 and 34.99 percent Reduced recall, with substantial seed variation. These results do not establish that all attribution methods or all tree-model backdoor detectors fail.

RQ2 concerns transfer and direct feedback. All 40 unfiltered endpoints pass the declared Confirmation screen. Both VMC-aware and direct Reduced-oracle search produce high classifier ASR and near-zero observed Reduced recall; common-success comparisons show that changing success denominators alone does not explain the contrast with ASR-only search. Direct feedback does not uniformly improve evasion over VMC-aware search. The oracle owns Ref/Cal and recomputes model-specific policy scores; this stronger access assumption and its scoring cost must be retained when interpreting feasibility.

RQ3 concerns sanitization. Matched-budget methods leave substantial attack success, while AC-style variable removal can trade attack suppression for large benign-record removal and accuracy loss. Poison recovery alone does not determine utility or remaining ASR. Undefined recall after attack suppression is a different outcome from a detector missing all successful attacks.

The historical studies use three model/search seeds; the new study uses five on shared source pools. Exact-ID exclusions do not eliminate near duplicates, related families or external exposure. The new study reuses historical Fit/Selection/Search data and allocates new trusted and held-out roles. This is not a temporal or family-independent evaluation, and results from different protocols must not be pooled as independent replications.

Primary thresholds are fixed on Calibration. Ref/Cal are adaptively reused by the oracle, so neither the nominal 1-percent target nor pointwise intervals certify future population FPR. Seed means and intervals describe the recorded model/input outcomes; they are not simultaneous guarantees over an attacker population. Retrospective Final-FPR caps remain historical secondary diagnostics and never replace the primary thresholds.

Feature-space feasibility remains separate from executable functionality. Necessary-rule trigger audits and two benign fixtures do not certify realizability or malicious-function preservation. The returned disarmed-corpus intake supplies no functioning-original baseline. Legacy extractor parity remains unestablished. Binary-backdoor ASR and recall therefore remain unavailable, rather than being assigned zero.

We omit operational latency and throughput claims because the retained microbenchmark lacks sufficient execution provenance. Training-only timers and software smoke tests establish neither end-to-end deployment performance nor scientific detection effectiveness. Other model families, different search budgets and alternative fusion rules require their own evaluations.

'''
    tex=tex[:start]+discussion+tex[end:]
    start=tex.index('\\section{Conclusion}');end=tex.index('\\section*{AI Assistance Disclosure}',start)
    conclusion=r'''\section{Conclusion}
Attribution-concentration triage in the evaluated LightGBM PE classifiers is sensitive to attack construction. Across five seeds per dataset, direct Reduced-oracle attacks retain mean classifier ASR of 99.46 and 98.11 percent while Reduced recall is 0.01 and zero percent. VMC-aware search already produces zero observed Reduced recall, so direct feedback does not establish uniform superiority. The matched-budget sanitizer comparisons retain substantial residual attack success; variable-budget AC removal can suppress attacks at a large utility cost. The contribution is an evidence-bounded evaluation of these failure modes and tradeoffs. It does not certify universal evasion, reliable deployment FPR or functioning-malware backdoors.

'''
    return tex[:start]+conclusion+tex[end:]
