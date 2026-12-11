# X-SENTINEL: research code and saved experimental evidence

This artifact accompanies the revised paper. It contains the existing scientific
source snapshots, original saved results and analysis tools. No experiment was
rerun for this publication update. Word/PDF manuscript builders, manuscript QA,
platform dashboards and deployment/database services are excluded.

## Paper-to-artifact map

| Paper component | Code / saved evidence |
| --- | --- |
| Table III; Figure 1; frozen 54 configurations | `historical/research/src/xsentinel/primary_workflow.py`; `historical/research/scripts/export_frozen_results.py`; `historical/outputs/primary/`; `historical/analysis/fixed_threshold_per_run.csv` |
| Historical fresh three-seed static/adaptive context | `historical/research/scripts/run_jstis_attacks.py`, `evaluate_jstis_followup.py`, `summarize_jstis_followup.py`; `historical/outputs/jstis_revision_2026_11_09/followup/` |
| Bounded post-training evasion | `historical/research/scripts/run_multiview_adaptive_2026_10_27.py`; `historical/outputs/teacher_revision_2026_10_27/adaptive_multiview/` |
| V-D benign fixture/runtime evidence | `historical/output/teacher_revision_2026_11_03/M8_C2_FIXTURE_PROBE/`: eight hash-locked benign variants, producer/runner source, Wine/Mono CSVs and raw logs |
| V-D physical-versus-vector attribution | `historical/research/scripts/analyze_benign_attribution.py` with preserved original source; `historical/outputs/jstis_revision_2026_11_09/c2_attribution/`: scores, arrays and model identities |
| V-D necessary trigger constraints | `five_seed/research/scripts/audit_independent_triggers.py`; `five_seed/outputs/jstis_self_service_2026_11_26/independent_completion/trigger_audit_v1/REPORT.json` |
| Tables IV-VIII; Figure 2; five-seed attack/sanitization study | `five_seed/research/scripts/` and `five_seed/research/src/xsentinel/`; original records under `five_seed/outputs/jstis_self_service_2026_11_26/independent_completion/` |

The five-seed study contains two datasets, seeds 17/29/43/59/71, 40 unfiltered
logical endpoints, 120 sanitizer configurations, 160 saved-score variants and
960 detector metric rows. Original data-allocation records, protocol locks,
candidate triggers, search trajectories, removal masks and score arrays remain
distributed. The canonical `per_seed.csv`, `summary.csv` and `common_success.csv`
are in the five-seed `audit_final_v1/` directory. These contain 960 rows,
192 aggregate groups and 180 common-success comparisons respectively.

## Environment

The original scientific runtime is Python 3.12; each research directory contains
the recorded `requirements-lock.txt`. Install that environment before using the
analysis tools. From the repository root, for example:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r five_seed/research/requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e five_seed/research
```

The lock records the original full environment, including some unused optional
packages. Editable installation alone does not install the scientific runtime.
Historical scripts bootstrap their own `historical/research/src` snapshot.
The optional `binary-v3` extra supports the preserved V3 PE API; it is not needed
for the reported V3 JSON/vector study or the V2 benign-fixture adapter.
Dependency installation and a clean-install training rerun were not performed
as part of this publication update. Windows-specific orchestration is preserved;
cross-platform training orchestration has not been validated.

## Recompute the published tables from saved evidence

These commands read existing arrays/records and write to fresh directories.
They do not train models, make model predictions or execute PE programs.
The output paths below must not already exist:

```powershell
.\.venv\Scripts\python.exe five_seed/research/scripts/summarize_saved_scores.py --artifact-root five_seed --output analysis_output/five_seed
.\.venv\Scripts\python.exe historical/research/scripts/export_frozen_results.py --artifact-root historical --output analysis_output/frozen
.\.venv\Scripts\python.exe five_seed/research/scripts/plot_sanitizer_results.py --artifact-root five_seed --output analysis_output/figure2
.\.venv\Scripts\python.exe historical/research/scripts/audit_jstis_score_tails.py --artifact-root historical --output analysis_output/historical_tails
```

The saved-score summarizer reproduces the three canonical five-seed CSVs
byte-for-byte. The frozen exporter reproduces the ten Table III comparisons and
all 54 Figure 1 source points. The historical tail analysis reproduces the
distributed `rank_tails.csv` and `final_fpr.csv`; its original paired-score,
reference-rank, threshold and Calibration caches are bundled.

The exact Figure 1 image and source-point CSV are in `historical/figures/`.
The Figure 2 dotplot and its source rows are in `five_seed/figures/`; its
results-only plotting script reproduces the image in the revised Word paper.

`export_independent_details.py` also exports the saved per-endpoint thresholds,
integer counts and pointwise confidence intervals. `audit_independent_results.py`
is the original scientific aggregation program with original full-artifact/model
hash checks. Use `summarize_saved_scores.py` for the bundled saved-results route.

## Benign-fixture evidence and preserved original code

The V-D fixture package records 20 cases under Wine 10.0 and 20 under Mono
6.14.1, with the expected/actual outputs, exits and raw streams. These are two
benign arithmetic base programs with four variants each; no malware functionality
or general Windows compatibility follows from them. Matching modern-adapter
attribution arrays, scores and the two original classifier checkpoints are
included. The attribution diagnostic does not establish identical-binary parity
with the legacy benchmark extractor.

`analyze_benign_attribution.py` and `prepare_benign_fixtures.py` are portable
entry points for the original source snapshots. Intentionally invoking them
performs model scoring or fixture preparation; neither was invoked during
packaging. The original hash-pinned runtime runner is supplied with the fixtures
and requires explicit controlled-VM acknowledgement for an intentional rerun.
Supplied C/C# source is not claimed to reproduce historical binary hashes under
an unspecified compiler environment.

## Original matrix prerequisites

The original formal registry binds the baseline evidence receipt and engineering
pilot gate. Those original prerequisite records and pilot checkpoint models are
included. The pilot's original 190,480,128-byte SHAP cache is distributed as three
chunks because of the per-file GitHub limit. Reassemble its exact bytes only when
preparing the original matrix prerequisites:

```powershell
.\.venv\Scripts\python.exe five_seed/research/scripts/restore_gate_prerequisites.py --root five_seed
```

This restores an existing array from its pinned chunks; it is not an experiment.
The reconstructed file is ignored by Git. The prerequisite records and restored
array reproduce the original pilot gate/registry values. Pilot data are engineering
prerequisites, not additional effectiveness results in the paper.

Raw corpora, full formal Fit/Selection/Search/Reference/Calibration/Final feature
matrices, allocation databases and formal training model weights remain external.
`five_seed/EXTERNAL_ARTIFACTS.json` records the expected identities of explicit
formal omissions. Restoring the pilot does not supply these external inputs.
The two fixture-diagnostic checkpoints and pilot checkpoints are the bundled
exceptions to the general external-model requirement.

The exclusive original evaluation launcher hashes the entire original source
inventory. That inventory includes presentation/platform modules omitted here;
the immutable original launch receipt must not be rewritten to make a new launch
look original. An intentional new training reproduction needs a separately
versioned namespace and its own source inventory. This artifact establishes
saved-evidence consistency, not an independently executed full training rerun.

## Scientific scope and publication provenance

Scientific source modules are retained conservatively, including baseline
alternatives, calibration/fusion, dataset preparation and the CLI. Their presence
does not mean every alternative is a reported experiment. The older two-cell IF32
script is historical context; Tables VI-VII use the five-seed filter code.
`reporting.py` exports per-run scientific CSV/Markdown summaries, not the Word
manuscript. The frozen, fresh three-seed and five-seed protocols use different
access models and share some source pools; they are not independent-file replicas.
The attacker-owned benign surrogate experiment has not been run.

`PUBLICATION_PROVENANCE.json` records the narrow anonymity/path-only derivatives
and their original/published hashes. Private home-directory paths and an author
comment were removed; runtime observations and scientific input identities are
preserved. The separately bound target-audit manifest is not confused with the
fixture runtime manifest. `FILES.sha256` lists the exact distributed bytes.

## Portability and explicit publication bindings

CLI config defaults now resolve against each installed cohort's own
`research/configs`, independently of the current directory. Explicit paths retain
their normal caller-relative meaning. `.gitattributes` disables text normalization
for the byte-pinned distribution; do not change locked hashes to accommodate
newline conversion. Input-path adaptations and original/published code identities
are recorded in `PUBLICATION_PROVENANCE.json`; scientific calculation bodies are
unchanged.

Original scientific verification source is retained:
`five_seed/research/scripts/audit_research_release.py` and
`revision/saved_evidence_audit.py` in both scientific snapshots. These inspect
scientific role/data/score/receipt identities, not manuscript layout. Full original
verifier modes need external formal inputs and have not been claimed as a
clean-install execution of this lightweight release. Optional regression tests
and manuscript QA remain excluded.

The modern-only probe defaults to the bundled historical fixtures and accepts
`--fixture-root`. Its `--preflight-only` mode checks dependencies and all fixture
hashes without importing the PE adapter, parsing PE files or producing vectors.
This preflight is not legacy-extractor parity evidence.

The target-audit manifest and two frozen run locks are path-only publication
derivatives using publication-root-relative paths. Original `manifest_sha256` /
`lock_sha256` fields in their experimental receipts are unchanged. Those fields
identify original private bytes, not the redacted bytes. Inspect both identities:

```powershell
.\.venv\Scripts\python.exe historical/research/scripts/verify_publication_bindings.py --artifact-root .
```

`PUBLICATION_DERIVATIVE_MATCH` verifies a declared original-to-published relation;
it is distinct from `DIRECT_ORIGINAL_HASH_MATCH` and cannot prove private original
bytes from hashes alone. A scientific-content digest covers every non-redacted
JSON value. Do not use public derivative locks to resume an immutable historical
experiment that requires original lock equality. Preserve the original receipts
and use a separately versioned namespace for an intentional new training run.

Post-training score caches do not retain every final edited feature vector or
per-view coordinate list. Edit-budget/trigger-retention rules are inspectable in
the producer code, while score outcomes can be checked from the saved arrays;
those arrays alone do not reconstruct every perturbation.
