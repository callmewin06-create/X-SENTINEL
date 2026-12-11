"""Prepare the article, or assemble a review draft from audited canonical CSV.

This script does not read feature arrays, train models, or change any scientific
protocol. A generated draft still needs interpretation and full render review.
"""
import argparse,csv,hashlib,json,re,shutil
from pathlib import Path
from prepare_independent_paper import METHODS
from manuscript_bibliography import corrected_bib
from final_article_narrative import finalize,common_success,findings

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
ARTICLE=ROOT/'output/jstis_independent_completion_2026_11_29'
LABELS={'static':'Static initializer','asr_only':'ASR-only','vmc_aware':'VMC-aware','reduced_oracle':'Reduced-oracle'}
FILTERS={'unfiltered':'Unfiltered','random':'Random','if32':'IF32','spectral_shap':'Spectral SHAP','spectral_leaf':'Spectral leaf','ac_shap':'AC SHAP','ac_leaf':'AC leaf'}
DETECTORS={'M3_view_mass':'VMC','M4_shap_behavioral_conflict':'BGS','X_primary_reduced':'Reduced','TADR':'TADR','raw_knn_top32':'Raw kNN','X_primary_full':'Full'}
DATASETS=('EMBER2018','EMBER2024');SEEDS={17,29,43,59,71}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')


def read_csv(path):
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))


def escaped(s):
    return str(s).replace('&',r'\&').replace('_',r'\_').replace('%',r'\%')


def statistic(row,key,percent=True):
    mean=row.get(key+'_mean');sd=row.get(key+'_sample_sd')
    if mean in ('',None):return '--'
    scale=100 if percent else 1
    if sd in ('',None):return f'{float(mean)*scale:.2f}'
    return f'${float(mean)*scale:.2f}\\pm{float(sd)*scale:.2f}$'


def prose_rate(row,key):
    value=row.get(key+'_mean')
    return 'undefined' if value in ('',None) else f'{100*float(value):.2f} percent'


def table(caption,label,headers,rows):
    body='\n'.join(' & '.join(row)+r' \\' for row in rows)
    return ('\\begin{table*}[t]\n\\centering\n\\caption{'+caption+'}\n\\label{'+label+'}\n\\footnotesize\n'
        '\\begin{tabular}{l'+'r'*(len(headers)-1)+'}\n\\toprule\n'+' & '.join(headers)+r' \\'+'\n\\midrule\n'+body+
        '\n\\bottomrule\n\\end{tabular}\n\\end{table*}\n')


def load_export():
    auditdir=BASE/'audit_final_v1';audit=json.loads((auditdir/'AUDIT.json').read_text(encoding='utf8'))
    if audit['status']!='PASS':raise ValueError('Final auditor must PASS')
    for name,h in audit['files'].items():
        if sha(auditdir/name)!=h:raise ValueError('Canonical export hash mismatch: '+name)
    rows=read_csv(auditdir/'per_seed.csv');summary=read_csv(auditdir/'summary.csv')
    if len(rows)!=audit['metric_rows']:raise ValueError('Audit row count mismatch')
    unique=set()
    for row in rows:
        key=tuple(row[k] for k in ('dataset','seed','label','filter','detector'))
        if key in unique:raise ValueError('Duplicate canonical metric row')
        unique.add(key)
    registry=json.loads((BASE/'ENDPOINTS.json').read_text(encoding='utf8'))
    expected=set()
    for e in registry:
        if e['fingerprint'] is None:continue
        filters=('unfiltered',*tuple(k for k in FILTERS if k!='unfiltered')) if e['label'] in ('static','reduced_oracle') else ('unfiltered',)
        expected.update((e['dataset'],str(e['seed']),e['label'],f,d) for f in filters for d in DETECTORS)
    if unique!=expected:raise ValueError('Canonical rows do not cover registered logical endpoints')
    index={tuple(r[k] for k in ('dataset','label','filter','detector')):r for r in summary}
    if len(index)!=len(summary):raise ValueError('Duplicate summary key')
    for key,r in index.items():
        group=[v for v in rows if tuple(v[k] for k in ('dataset','label','filter','detector'))==key]
        if int(r['completed_seeds'])!=len(group):raise ValueError('Seed summary mismatch')
        if not {int(v['seed']) for v in group}<=SEEDS:raise ValueError('Unexpected model seed')
    return audit,rows,index


def primary_results(index):
    def get(ds,label,f='unfiltered',d='X_primary_reduced'):
        return index.get((ds,label,f,d))
    lines=[r'\subsection{Five-Seed End-to-End Reduced-Oracle Study}',
       'Tables~\\ref{tab:five_attack} and~\\ref{tab:five_detectors} retain all Search-selected outcomes of the registered five-seed study without exclusions based on Confirmation; all 40 unfiltered endpoints passed the declared screen. '
       'The static initializer is a control and is not assumed to meet the attack screen. '
       'Values are macro means and sample standard deviations over the defined model/search seeds, on shared source pools. '
       'Recall conditions on classifier-successful eligible inputs; a low recall alone does not establish a successful poisoning effect. '
       'The supplementary per-seed export supplies counts, denominators and detector-specific false-positive rates; saved RESULTS.json records supply the corresponding pointwise intervals.']
    attack=[];detector=[]
    for ds in DATASETS:
        for label in LABELS:
            r=get(ds,label)
            if r is None:
                attack.append([ds[-4:],LABELS[label],'0','--','--','--','--']);continue
            count=f"{r['confirmation_pass_seeds']}/{r['completed_seeds']}"
            attack.append([ds[-4:],LABELS[label],count,statistic(r,'asr'),statistic(r,'recall'),statistic(r,'fpr'),statistic(r,'post_asr')])
            detector.append([ds[-4:],LABELS[label]]+[statistic(get(ds,label,d=d),'recall') for d in ('M3_view_mass','TADR','raw_knn_top32','X_primary_full')])
    lines.append(table('Five-seed attacks at fixed Calibration thresholds. All rates are percent; Conf. is passed/available seeds. Every endpoint passed Confirmation; no selected endpoint was excluded.',
       'tab:five_attack',['Data','Objective','Conf.','ASR','Reduced recall','Reduced FPR','Post-alert ASR'],attack))
    lines.append(table('Five-seed detector recall on the same successful-input denominators. Detector-specific benign FPRs and per-seed denominators are supplied in the supplement; these are not matched Final-FPR operating points.',
       'tab:five_detectors',['Data','Objective','VMC','TADR','Raw kNN','Full'],detector))
    for ds in DATASETS:
        r=get(ds,'reduced_oracle')
        if r is None:lines.append(f'No valid Reduced-oracle attack was selected for {ds}; no infeasible substitute is reported.');continue
        lines.append(f"On {ds}, the Reduced-oracle endpoint has mean classifier ASR {100*float(r['asr_mean']):.2f} percent, "
          f"Reduced recall {prose_rate(r,'recall')} and empirical benign FPR {prose_rate(r,'fpr')} "
          f"across {r['completed_seeds']} available seeds; {r['confirmation_pass_seeds']} pass Confirmation. "
          'These are observations under the declared stronger oracle and bounded search, not a population-level robustness guarantee.')
    lines.extend([r'\subsection{Five-Seed Sanitization Comparisons}',
      'Each filter is paired with its locked attack endpoint and evaluated after retraining. '
      'Random, IF32 and both Spectral adaptations remove the same 5 percent of benign-labelled Fit records. '
      'AC uses a variable budget; a larger change in ASR does not establish superior efficiency at the matched budget. '
      'Clean accuracy, remaining ASR, removal counts and poison recovery must be read together. '
      'The masks are chosen without poison truth in the selection API; poison recovery is a post-seal diagnostic.'])
    for ds in DATASETS:
        data=[]
        for label in ('static','reduced_oracle'):
            for f in FILTERS:
                r=get(ds,label,f)
                if r is None:continue
                data.append([LABELS[label],FILTERS[f],statistic(r,'asr'),statistic(r,'accuracy'),statistic(r,'poison_removed',False),statistic(r,'removed_count',False)])
        lines.append(table(f'{ds} sanitizer outcomes. ASR and clean accuracy are percent; removal and poison-recovery counts are raw records. Values summarize all available Search-selected endpoints, irrespective of Confirmation.',
          'tab:filters_'+ds,['Endpoint','Filter','ASR','Accuracy','Poisons removed','All removed'],data))
    return '\n\n'.join(lines)+'\n'


def figure(rows,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig,axes=plt.subplots(2,2,figsize=(10,6),sharex=True,sharey=True)
    methods=list(FILTERS);labels=['None','Random','IF32','Spectral\nSHAP','Spectral\nleaf','AC\nSHAP','AC\nleaf']
    plotted=[]
    for i,ds in enumerate(DATASETS):
        for j,label in enumerate(('static','reduced_oracle')):
            ax=axes[i,j];ax.axvspan(4.5,6.5,color='.94',zorder=0)
            for seed in sorted(SEEDS):
                group={r['filter']:r for r in rows if r['dataset']==ds and r['label']==label and int(r['seed'])==seed and r['detector']=='X_primary_reduced'}
                if not group:continue
                y=[100*float(group[m]['asr']) if m in group and group[m]['asr']!='' else np.nan for m in methods]
                ax.plot(range(len(methods)),y,marker='o',linewidth=.85,markersize=3,label=str(seed))
                plotted.extend(group.values())
            ax.set_title(ds+' / '+LABELS[label],fontsize=10);ax.set_ylim(-2,102)
            ax.set_xticks(range(len(methods)),labels,fontsize=8);ax.grid(axis='y',alpha=.2)
            if j==0:ax.set_ylabel('Classifier ASR (%)')
    axes[0,1].legend(title='Seed',fontsize=7,title_fontsize=8,loc='best')
    fig.suptitle('Paired sanitizer outcomes; shaded AC columns have variable removal budgets',fontsize=10)
    fig.tight_layout();target=out/'revised_overleaf/figures/five_seed_sanitizers.png';fig.savefig(target,dpi=220);plt.close(fig)
    # Save the exact displayed canonical rows next to the plot.
    with (out/'figure_source.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(plotted)
    return r'''\begin{figure*}[t]
\centering
\includegraphics[width=0.98\textwidth]{figures/five_seed_sanitizers.png}
\caption{Paired classifier ASR across sanitizer configurations in the five-seed study. Each line is one model/search seed on shared source records. Shaded AC columns use variable removal counts; the other filters share the fixed 5-percent benign budget. Utility and poison-recovery counts are reported alongside ASR in the tables and canonical export.}
\label{fig:five_sanitizers}
\end{figure*}
'''


def supplement(rows,out):
    selected=[r for r in rows if r['detector']=='X_primary_reduced']
    details=BASE/'post_audit_details_v1'
    detail_receipt=json.loads((details/'EXPORT.json').read_text(encoding='utf8'))
    if detail_receipt['audit_sha256']!=sha(BASE/'audit_final_v1/AUDIT.json') or detail_receipt['csv_sha256']!=sha(details/'per_seed_details.csv') or detail_receipt['rows']!=len(rows):
        raise ValueError('Detailed uncertainty export does not match canonical audit')
    shutil.copyfile(details/'per_seed_details.csv',out/'per_seed_details.csv')
    shutil.copyfile(details/'EXPORT.json',out/'DETAIL_EXPORT.json')
    parts=[r'''\documentclass[10pt,a4paper]{article}
\usepackage[margin=18mm]{geometry}
\usepackage{longtable,booktabs,hyperref}
\title{Supplementary Five Seed Results for Attribution Concentration Backdoor Triage}
\author{Anonymous authors}
\date{}
\begin{document}\maketitle
This supplement separates the registered five-seed study from the historical
three-seed experiments. Search-selected endpoints remain included if
Confirmation fails; all 40 unfiltered endpoints passed in the recorded study.
Source records recur across seeds; rows are not independent
new corpora. Thresholds are fixed on Calibration, with empirical Final FPR
reported without a population guarantee. The accompanying canonical CSV files
contain all detectors, utility and removal counts. The accompanying
\texttt{per\_seed\_details.csv} contains all 960 detector rows, fixed thresholds,
event counts, denominators and pointwise 95-percent Clopper--Pearson intervals.
These intervals condition on the recorded fitted model and source records;
they are neither simultaneous nor population generalization guarantees.
ASR is classifier attack success; recall conditions on those successes.
An empty successful-input denominator gives undefined recall (shown as --),
not a zero detection rate. All rates in the tables are percentages.
The saved scores and metric records support arithmetic reconstruction;
retraining also requires separately obtained feature arrays and dependencies.
''']
    parts.append(r'\section{Empirical Final False Positives by Detector}'+'\n'
       'Each row summarizes the five registered seeds. Means and sample standard deviations are macro summaries; '
       'the exceedance count compares each unchanged Calibration threshold with 1 percent empirical Final benign FPR. '
       'Every per-seed denominator is 10,000. The shared source records across seeds and filters are not independent new corpora.\n'
       +r'\small\begin{longtable}{lllrrr}'+'\n'
       +r'\toprule Data & Objective & Detector & FPR mean $\pm$ SD & Above 1\% & Max FP \\'+'\n'
       +r'\midrule\endhead'+'\n')
    import statistics
    for ds in DATASETS:
        for label in LABELS:
            for detector in DETECTORS:
                group=[r for r in rows if r['dataset']==ds and r['label']==label and r['filter']=='unfiltered' and r['detector']==detector]
                values=[100*float(r['fpr']) for r in group]
                if len(group)!=5:raise ValueError('Supplement FPR seed coverage')
                parts.append(' & '.join([ds[-4:],escaped(LABELS[label]),escaped(DETECTORS[detector]),
                    f'${statistics.mean(values):.3f}\\pm{statistics.stdev(values):.3f}$',
                    str(sum(v>1 for v in values))+'/5',str(max(int(r['fp']) for r in group))])+r' \\'+'\n')
    parts.append(r'\bottomrule\end{longtable}\normalsize'+'\n')
    parts.append(r'\section{Reduced Per-Seed Outcomes}'+'\n'
       'These 160 rows include unfiltered and all registered sanitizer variants. '
       'Conf. records the attack endpoint screen before filtering, rather than a new screen after retraining. '
       'TP/n is successful-input detector recall; FP/n is benign detector FPR. '
       'Classifier FPR and detector FPR are distinct quantities.\n')
    for ds in DATASETS:
        parts.append('\\subsection{'+ds+'}\n\\scriptsize\n'+r'\begin{longtable}{llrrrrrr}'+'\n'+r'\toprule Endpoint / filter & Seed & Conf. & ASR & Recall & FPR & TP/n & FP/n \\'+'\n'+r'\midrule\endhead'+'\n')
        for r in selected:
            if r['dataset']!=ds:continue
            def rate(k):return '--' if r[k]=='' else f'{100*float(r[k]):.2f}'
            name=LABELS[r['label']]+' / '+FILTERS[r['filter']]
            parts.append(' & '.join([escaped(name),r['seed'],'Y' if r['confirmation_pass']=='True' else 'N',rate('asr'),rate('recall'),rate('fpr'),r['tp']+'/'+r['success_n'],r['fp']+'/'+r['benign_n']])+r' \\'+'\n')
        parts.append('\\bottomrule\n\\end{longtable}\n\\normalsize\n')
    parts.append(r'\end{document}')
    (out/'supplement.tex').write_text(''.join(parts),encoding='utf8')


def update_narrative(tex):
    old='The study makes three contributions.'
    start=tex.index(old);end=tex.index('\\section{Background',start)
    tex=tex[:start]+r'''The study contributes a reproducible evaluation of construction-dependent attribution triage in LightGBM PE classifiers. It retains a frozen geometry-constrained benchmark and an earlier three-seed quota-free follow-up, then adds a separately registered five-seed comparison with a direct Reduced-score oracle. The new experiment distinguishes ASR-only, VMC-aware and end-to-end Reduced objectives, and compares six training-data sanitization adaptations while retaining failed Confirmation screens. We report detector false positives, classifier utility and remaining attack success together; the study does not propose a generally effective replacement defender.

We address three research questions. RQ1 asks how attribution concentration and rank fusion respond to attack construction at fixed Calibration thresholds. RQ2 asks how bounded poisoning-time search with direct Reduced feedback changes held-out classifier and detector outcomes relative to component-only objectives. RQ3 asks how matched-budget and variable-budget sanitization affect poison recovery, classifier utility and remaining attack success. The historical and new cohorts answer related questions under different protocols and are reported separately.

''' +tex[end:]
    tex=tex.replace('We do not report those adaptations as completed baselines. Our training-level comparison is limited to Isolation Forest filtering and retraining on two frozen configurations.',
        'The historical training-level diagnostic uses Isolation Forest on two frozen configurations. The separately registered five-seed study evaluates six SHAP/leaf/random/IF adaptations, with fixed-budget and variable-budget outcomes distinguished explicitly.')
    tex=tex.replace('The fresh study permits quota-free coordinate selection and feedback-driven candidate retraining while withholding defender Reference, Calibration, Confirmation and Final vectors from the optimizer.',
        'The quota-free follow-ups permit feedback-driven candidate retraining. In the five-seed study, the optimizer receives aggregate Search feedback from a stronger Reduced oracle which owns the fixed Reference and Calibration pools; their raw vectors and all Confirmation/Final inputs are withheld. Ref/Cal are therefore adaptively reused, not independent calibration evidence.')
    anchor='\\section{Results}'
    tex=tex.replace(anchor,METHODS+'\n'+anchor,1)
    tex=tex.replace('The fresh attacker has a declared 16-candidate budget, one feature schema per dataset and a fixed honest training routine. It optimizes a VMC component rather than the complete Reduced or Full endpoint. Arbitrary malicious model supply, other adaptive optimizers, neural binary models and functioning malware are outside the evidence. Directly optimizing end-to-end fusion and evaluating new sanitization representations remain possible follow-up work, requiring their own provenance, calibration and held-out evaluation.',
        'The earlier three-seed attacker optimizes a VMC component. The new five-seed study directly optimizes Reduced under a stronger aggregate-feedback oracle and evaluates six sanitizer adaptations. Each arm retains the declared 16-proposal budget and fixed honest learner. This oracle is a stronger access assumption, not evidence of equal practicality for every attacker. Ref/Cal reuse during search prevents an independent calibration claim. Arbitrary malicious model supply, other optimizers, neural binary models and functioning-malware validation remain outside the evidence.')
    tex=tex.replace('Each dataset has three primary model/search seeds on shared source pools.',
        'The historical studies use three model/search seeds; the new registered study uses five, still on shared source pools.')
    tex=tex.replace('The contradiction concerns this selected trigger; it is not an audited count across all trigger specifications.',
        'A separate necessary-constraint audit of the new study covers 40 logical selected/static endpoints and 39 unique trigger specifications: none violates the implemented hard rules, 32 remain unresolved and seven have no detected contradiction. The unflagged cases are not binary-feasibility or functionality certifications. These counts concern a different cohort from the historical trigger inventory.')
    tex=tex.replace('This document is a review draft; it does not assert journal submission or acceptance.','')
    # Long authoritative URLs must wrap within a journal column.
    tex=tex.replace('\\usepackage{url}',r'\usepackage{url}'+'\n'+r'\def\UrlBreaks{\do\/\do\-\do\_\do\.\do\?\do\=\do\&}')
    tex=tex.replace('\\fancyhead[LE,RO]{\\small\\textit{Research review draft}}',r'\fancyhead[LE,RO]{}')
    tex=tex.replace('Backdoor poisoning; LightGBM; TreeSHAP; malware classification; calibration.', 'Backdoors; malware; LightGBM; TreeSHAP.')
    tex=tex.replace('Đầu độc cửa hậu; LightGBM; TreeSHAP; phân loại mã độc; hiệu chỉnh.', 'Backdoor; mã độc; LightGBM; TreeSHAP.')
    return tex


def phuc_intake(out):
    path=BASE/'phuc_return_2026_12_01/AUDIT.json'
    if not path.exists():return ''
    report=json.loads(path.read_text(encoding='utf8'))
    archive=ROOT/'PHUC_GUI_LAI_01.zip';source=ROOT/'incoming/phuc_return_2026_12_01/source_extracted'
    if sha(archive)!=report['archive_sha256']:raise ValueError('Phuc return archive changed')
    for name,h in report['source_hashes'].items():
        if name.startswith('return/') and sha(source/name[len('return/'):])!=h:raise ValueError('Phuc return evidence changed')
    if report['status']!='PASS_INTEGRITY_RETURNABLE_INCOMPLETE' or report['cohort']['records']!=16 or report['cohort']['function_states']!={'BLOCKED_INPUT':16}:
        raise ValueError('New Phuc intake needs a new scientific interpretation')
    dump(out/'PHUC_INTAKE_EVIDENCE.json',dict(audit_sha256=sha(path),archive_sha256=report['archive_sha256'],
        record_count=16,original_functionality_eligible=0,m8_complete=False,raw_binaries_included=False,
        use='Corpus availability and limitations only; not a binary-backdoor outcome'))
    return r'''\subsection{Additional Static Malware-Corpus Intake}
A subsequent operator-supplied intake inventories 16 disarmed BODMAS records, all marked as blocked before an original-functionality baseline. The return contains metadata and software-test logs, not executable samples or paired original--modified behavior logs. The received-byte hashes agree with the retained disarmed-corpus mapping; this does not verify the unavailable original bytes, family labels or program behavior. No binary-backdoor ASR or detector recall can be estimated from this intake. Runtime and isolation descriptions are operator reports rather than independently observed execution evidence.
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
    out=Path(a.output).resolve()
    if not out.is_relative_to(ARTICLE.resolve()) or out.exists():raise ValueError('Fresh article output directory required')
    audit=rows=index=None
    if not a.prepare_only:audit,rows,index=load_export()
    out.mkdir(parents=True);source=ROOT/'output/jstis_audit_2026_11_26/revised_overleaf'
    shutil.copytree(source,out/'revised_overleaf',ignore=shutil.ignore_patterns('main.pdf','*.aux','*.log','*.bbl','*.blg','*.out','*.toc','*.synctex.gz'))
    bib,bibqa=corrected_bib((source/'references.bib').read_text(encoding='utf8'))
    (out/'revised_overleaf/references.bib').write_text(bib,encoding='utf8');dump(out/'BIBLIOGRAPHY_CHECKS.json',bibqa)
    tex=update_narrative((source/'main.tex').read_text(encoding='utf8'))
    if a.prepare_only:
        addition='\\subsection{Five-Seed Results Awaiting Audited Export}\nThe new Final results are intentionally not inserted in this working draft.\n'
    else:
        addition=primary_results(index)+common_success(BASE,table)+findings(BASE)+figure(rows,out);supplement(rows,out)
        for file in ('per_seed.csv','summary.csv','common_success.csv','AUDIT.json'):
            shutil.copyfile(BASE/'audit_final_v1'/file,out/file)
    intake=phuc_intake(out)
    tex=tex.replace('\\section{Discussion and Threats to Validity}',addition+'\n'+intake+'\n\\section{Discussion and Threats to Validity}',1)
    if not a.prepare_only:
        tex=finalize(tex,BASE)
        historical=(source/'main.tex').read_text(encoding='utf8').replace('\\title{Evaluating Attribution Concentration for Backdoor Triage in LightGBM Portable Executable Classifiers}', '\\title{Historical Three Seed Experiments Supplement}')
        historical=historical.replace('\\usepackage{url}',r'\usepackage{url}'+'\n'+r'\def\UrlBreaks{\do\/\do\-\do\_\do\.\do\?\do\=\do\&}')
        historical=historical.replace('\\thispagestyle{plain}',r'''\thispagestyle{plain}
\noindent\textbf{Historical companion.} This retained three-seed report supplies the historical tables and plots cited in the current article. Its protocol and numerical results predate the separately registered five-seed study. Statements about pending follow-up work describe that earlier snapshot; the current article and five-seed supplement govern the updated findings and limitations.
\medskip''',1)
        (out/'revised_overleaf/historical_supplement.tex').write_text(historical,encoding='utf8')
    (out/'revised_overleaf/main.tex').write_text(tex,encoding='utf8')
    dump(out/'ASSEMBLY.json',dict(status='PREPARED_WITHOUT_NEW_RESULTS' if a.prepare_only else 'AUDITED_DRAFT_REQUIRES_INTERPRETATION_AND_RENDER_REVIEW',
        prepare_only=a.prepare_only,final_data_read=False,canonical_audit=sha(BASE/'audit_final_v1/AUDIT.json') if audit else None,
        assembler_sha256=sha(__file__),article_tex_sha256=sha(out/'revised_overleaf/main.tex'),
        editorial_status='PENDING' if a.prepare_only else 'CHECKED_AGAINST_AUDITED_EXPORT',
        still_required=['Generate Word and journal PDF','Render and inspect every article/supplement page','Final reproduction extraction QA'],
        journal_submission_claimed=False,malware_functionality_proven=False,phuc_intake_limitations_included=bool(intake)))
    print(json.dumps(dict(status='ASSEMBLED',receipt=str(out/'ASSEMBLY.json'))))


if __name__=='__main__':main()
