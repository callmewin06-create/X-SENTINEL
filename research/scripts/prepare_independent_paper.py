"""Prepare evidence-bound manuscript inputs; does not manufacture Final results."""
import argparse,csv,json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import read_json,write_json,sha256

METHODS=r'''
\subsection{Independent Five Seed Defender Oracle Study}
We distinguish the earlier frozen and three-seed studies from a new five-seed experiment. The latter reuses the historical balanced Fit pool of 200,000 records and the Selection and Search pools of 10,000 records each. Newly allocated roles contain 10,000 balanced Confirmation records, 500 benign Reference records, 2,000 benign Calibration records and 20,000 balanced Final records. Final IDs come from the official test partition. Allocation excludes locally inventoried historical IDs and the earlier study roles. Exact-ID disjointness does not establish family, temporal or near-duplicate independence, and records recur across seeds.

The experiment uses seeds 17, 29, 43, 59 and 71 on EMBER2018 and EMBER2024. A ten-coordinate CountAbsSHAP initialization has no view quota. Each candidate overwrites the selected coordinates of 4,000 existing benign-labelled Fit records, retaining all labels and the 200,000-row pool. The poison fraction is therefore 2 percent of the whole Fit pool, or 4 percent of its benign class. The learner uses the registered 500-round LightGBM configuration, 64 leaves, learning rate 0.05, feature and bagging fractions 0.9, and four learner threads. The clean Behavioral auxiliary uses the registered 150 rounds.

This experiment declares a stronger feedback model than the earlier hidden-reference study. An oracle owns the fixed Reference and Calibration pools and recomputes model-specific component ranks and the Reduced threshold for each candidate model. Its feedback is calculated on 1,000 fixed Search malware records eligible under the original clean classifier. The optimizer receives the declared aggregate Search feedback, not the raw trusted vectors or Confirmation/Final inputs. The Reference and Calibration pools are thus adaptively reused during search; their calibration is not independent of attack selection and supplies no population false-positive guarantee.

Each of three arms has a logical budget of 16 unique proposals within that arm. ASR-only maximizes classifier attack success. VMC-aware minimizes mean view-mass concentration subject to the declared classifier and utility requirements. Reduced-oracle maximizes joint classifier and Reduced evasion on the fixed Search objective denominator. Feasibility requires at least 1,000 eligible Search inputs, ASR at least 0.5, paired gain at least 0.2 and clean-accuracy loss strictly below 0.005. The full Search pool supplies these classifier screens. Deterministic tie rules, proposal mechanics, observed value catalogue and exact duplicate handling are registered before formal execution. Shared candidate fits are cached using the complete protocol and data identity.

All ten dataset--seed cells and their selected outcomes are locked globally before Confirmation. Confirmation supplies a classifier/utility screen without winner reselection: Search-selected endpoints remain visible if Confirmation fails. The registered matrix has 480 logical evaluations; the saved run contains 389 candidate-model fits, excluding clean and Behavioral auxiliaries. Repeated logical endpoints or source records are not counted as independent fits or files.

\subsection{Training Data Sanitization Adaptations}
We evaluate six adaptations on each static initializer and selected Reduced-oracle endpoint, for up to 20 logical attack endpoints and 120 filter configurations. The unfiltered candidate is the paired baseline. Random removal, IF32, Spectral-style SHAP and Spectral-style leaf each remove exactly 5,000 of the 100,000 benign-labelled Fit rows. This is 5 percent of the benign candidate pool and 2.5 percent of the whole Fit pool. Malware-labelled rows remain unchanged. Random removal uses a seed independent of the poison selector.

IF32 chooses 32 raw coordinates using mean absolute suspicious-model TreeSHAP on the 500 trusted benign Reference records, then fits Isolation Forest on the potentially poisoned benign-labelled Fit rows. It uses 200 estimators, max\_samples 256, and the registered seed; anomaly ties are broken by source ID. This trusted-data access is disclosed rather than treating the method as requiring no clean data.

Spectral-style methods use the leading singular direction of a mean-centered, benign-class-conditioned representation and rank records by squared projected magnitude. These are adaptations of Spectral Signatures~\cite{tran2018spectral}: native signed TreeSHAP or tree-specific sparse leaf one-hot vectors replace neural activations, and the removal budget is fixed by the comparison protocol. Numeric leaf IDs are categorical labels, not Euclidean coordinates.

AC-style diagnostics use the first ten nonzero centered principal components followed by two-means clustering. They remove the smaller cluster only under the registered silhouette rule, using at most 5,000 sampled silhouette rows. These are Activation Clustering-inspired adaptations~\cite{chen2018detecting}, with PCA rather than ICA and the declared smaller-cluster rule. Their removal counts are variable and are reported separately from the matched-budget methods. Degenerate representations and zero-removal outcomes are preserved with explicit statuses.

The reconstruction component uses the locked poison IDs to recreate the attack data. Selection functions do not receive poison truth; recovery is counted only after each removal mask is sealed. This is an audited pipeline/API separation, not cryptographic isolation. Embeddings, masks, retained-data hashes, learner identities and model hashes are recorded. Masks and retrained models are locked before any Final access. A retrained detector obtains its own Reference ranks and Calibration threshold on the fixed trusted pools, rather than inheriting the unfiltered model's threshold.

\subsection{Evaluation and Experimental Units}
The clean-original eligible malware denominator is fixed within each dataset--seed cell. We retain successful-eligible and paired-new masks, clean-model predictions on triggered inputs, and common-success intersections between attack arms. Detector alerts use the strict score greater than threshold convention; the empirical Calibration target is 1 percent. Primary results retain the fixed Calibration thresholds and observed Final exceedances. Retrospective Final-FPR caps remain explicitly secondary and are not fed back into attack or sanitizer selection.

We report per-model counts and denominators, pointwise Clopper--Pearson intervals, and macro means with sample standard deviations across five seeds. Repeated source IDs, shared initializers and identical selected models do not create independent data replications. Sanitization is assessed through poison recovery, clean-record removal, classifier utility and attack success before and after filtering, as well as model-specific detector outcomes. A static necessary-constraint audit distinguishes hard PE contradictions from unresolved physical realization; neither an unflagged vector nor two benign fixtures certifies functioning-malware backdoors.
'''

ITEMS=[
('Major3.1','Contribution framing','Revise the contribution and conclusion around the audited LightGBM evaluation, with bounded failure claims.','PENDING_FINAL_INTERPRETATION'),
('Major3.2','Adaptive attacker','The ten-cell attack matrix is locked; integrate all three objectives and equal declared oracle access after Final audit.','ATTACKS_LOCKED_FINAL_PENDING'),
('Major3.3','Cohort and seeds','Report all five seeds with counts, sample SD and source reuse; do not pool repeated IDs as independent files.','PENDING_FINAL_AUDIT'),
('Major3.4','Headline thresholds','Retain Calibration-fixed headline results; label retrospective Final-cap analyses as secondary.','BASELINE_FIXED_NEW_HEADLINES_PENDING'),
('Major3.5','Problem space','Add the current static trigger audit and bounded benign diagnostics; actual legacy parity and functioning-malware proof remain unestablished.','PARTIAL_BINARY_LIMITATION_RETAINED'),
('Major3.6','Defender access','Declare trusted-data budgets, oracle feedback costs and Internal Shadow coupling.','METHODS_PREPARED_FINAL_CONSISTENCY_PENDING'),
('Major3.7','Direct evasion','Preserve the verified fixed-Development counterfactual diagnostics with their original cohort and scope.','VERIFIED_HISTORICAL_EVIDENCE_TO_RETAIN'),
('Major3.8','VMCnorm and MAX','Retain both as Future Work without a new efficacy claim.','BASELINE_FIXED_RETAIN'),
('Minor4.1','Rank ties and fusion','Check strict alerts, rank grids, zero-mass rules and model-specific thresholds against saved arrays.','PENDING_NEW_SCORE_AUDIT'),
('Minor4.2','FPR tails','Keep Final false positives and exceedances; disclose adaptive Ref/Cal reuse and pointwise uncertainty scope.','PENDING_NEW_SCORE_AUDIT'),
('Minor4.3','Split and time','Distinguish reused Fit/Selection/Search from newly allocated roles and retain family/temporal limitations.','METHODS_PREPARED'),
('Minor4.4','Model scope','Keep the title and conclusions restricted to LightGBM; no untested neural-model claim.','BASELINE_FIXED_RETAIN'),
('Minor4.5','Sanitizer adaptations','Report all six SHAP/leaf/random/IF configurations; separate matched5%-benign budgets from variable AC removal.','FILTERS_RUNNING_FINAL_PENDING'),
('Minor4.6','Writing and threats','Copyedit after audited results while preserving negative outcomes and explicit limitations.','PENDING_FINAL_COPYEDIT'),
('Minor4.7','Figures references and layout','Use one export for all tables, audit citations and visually inspect all rendered Word/PDF/supplement pages.','PENDING_RENDER_AND_REFERENCE_QA'),
('Minor4.8','Authors and anonymity','Prepare an anonymous review copy; authors must confirm personal metadata, contributions and disclosure facts separately.','AUTHOR_CONFIRMATION_OUTSTANDING'),
('Minor4.9','Latency provenance','Continue omitting unsupported operational-latency numbers; training timers are not end-to-end latency.','BASELINE_FIXED_RETAIN')]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output).resolve()
    allowed=(ROOT/'output/jstis_independent_completion_2026_11_29').resolve()
    if not out.is_relative_to(allowed) or out.exists():raise ValueError('Fresh manuscript workspace required')
    out.mkdir(parents=True);baseline=ROOT/'output/jstis_audit_2026_11_26/revised_overleaf'
    shutil.copytree(baseline,out/'retained_latex')
    (out/'independent_methods.tex').write_text(METHODS,encoding='utf8')
    with (out/'RESPONSE_MATRIX_WORKING.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(('item','issue','planned_response','status'));w.writerows(ITEMS)
    tex=(baseline/'main.tex').read_text(encoding='utf8');bib=(baseline/'references.bib').read_text(encoding='utf8')
    keys=re.findall(r'@\w+\s*\{\s*([^,]+),',bib);cites=set(k.strip() for group in re.findall(r'\\cite\{([^}]+)\}',tex+METHODS) for k in group.split(','))
    labels=re.findall(r'\\label\{([^}]+)\}',tex);refs=set(re.findall(r'\\(?:eqref|ref)\{([^}]+)\}',tex))
    structure=dict(status='PASS' if cites<=set(keys) and len(keys)==len(set(keys)) and refs<=set(labels) else 'FAIL',
       bibliography_entries=len(keys),cited_keys=len(cites),missing_citations=sorted(cites-set(keys)),
       duplicate_keys=sorted(k for k in set(keys) if keys.count(k)>1),undefined_refs=sorted(refs-set(labels)),
       scope='Structure only; not full factual verification of every bibliographic record')
    write_json(out/'BIBLIOGRAPHY_STRUCTURE_AUDIT.json',structure)
    sources={
       'anderson2018ember':'https://arxiv.org/abs/1804.04637',
       'joyce2025ember2024':'https://arxiv.org/abs/2506.05074',
       'ke2017lightgbm':'https://papers.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html',
       'severi2021explanation':'https://www.usenix.org/conference/usenixsecurity21/presentation/severi'}
    write_json(out/'PRIMARY_REFERENCE_CHECKS.json',dict(accessed_date='2026-11-29',verified_title_authors_year_sources=sources,
       limitations='EMBER2024 KDD pages/DOI and other bibliography records still need full verification; original EMBER paper is2017dataset description, not evidence of2018split counts'))
    gates=dict(status='WORKING_INPUTS_NOT_FINAL_PAPER',required_audit='outputs/jstis_self_service_2026_11_26/independent_completion/audit_final_v1/AUDIT.json',
      final_release_requires=['All required runs or scientific N/A outcomes accounted for','Final audit PASS and source hashes verified','Numeric tables regenerated from canonical CSV',
        'Abstract/results/discussion/conclusion updated together','All Word/PDF/supplement pages rendered and visually inspected','Extracted reproduction package smoke checks'],
      manuscript_results_available=False,word_generated=False,pdf_generated=False,malware_functionality_proven=False,
      baseline_main_sha256=sha256(baseline/'main.tex'),methods_sha256=sha256(out/'independent_methods.tex'))
    write_json(out/'BUILD_GATES.json',gates)
    reference=ROOT/'output/jstis_audit_2026_11_26/deliverables/X_SENTINEL_JSTIS_Review_2026_11_26.docx'
    (out/'artifact.md').write_text('''# Manuscript execution contract

Purpose: anonymous scientific review paper for the teacher, with JSTIS LaTeX source and a readable Word copy.
Retain the November26paper, its historical scores and rendering evidence unchanged.
Use the official retained isj.cls/isj.bst for journal PDF layout. The principal Word and PDF outputs must follow a two-column IEEE-style research-article layout using the official JSTIS templates. The earlier single-column review layout is superseded by the user instruction of29November2026. Retain native equations from the canonical source rather than inventing formula images.
New methods are prepared, not new Final findings. All results must be generated from the audited canonical export; no manually entered placeholder results may be released.
Before delivery, regenerate all representations from the same content, render all pages, inspect images and verify the response matrix.
Personal author metadata and the real plagiarism report remain author-supplied. The anonymous local review package can be completed without them.
'''+f'\nRetained Word reference: {reference}\nSHA256: {sha256(reference)}\nRetained QA: output/jstis_audit_2026_11_26/FINAL_QA.json (14Word pages,12journal pages,9supplement pages).\n',encoding='utf8')
    print(json.dumps(dict(status='WORKING_INPUTS_PREPARED',response_items=len(ITEMS),bibliography_structure=structure)))


if __name__=='__main__':main()
