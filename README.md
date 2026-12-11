# Attribution-concentration evaluation: paper artifact

This release accompanies the single-file manuscript in `paper/X_SENTINEL_paper.docx`
and its PDF export. It contains existing source snapshots and saved experimental
evidence, not new experiments. Read `PAPER_ARTIFACT_MAP.json` for the table/figure mapping.

## Primary five-seed study

`five_seed/` preserves the audited `FINAL_SAVED_EVIDENCE` reproduction package:
two datasets, seeds 17/29/43/59/71, three search objectives plus the static control,
40 unfiltered endpoints, six sanitization adaptations, 120 filter configurations,
160 saved-score variants and 960 detector metric rows. The source contains the
Reduced oracle, attack search, training filters, evaluator and verification scripts.

Verify package hashes without executing models:

```powershell
py -3.12 five_seed/research/scripts/verify_independent_package.py --root five_seed
```

After obtaining the scientific dependencies recorded in `five_seed/research/requirements-lock.txt`,
verify saved counts, thresholds, pointwise confidence intervals, removal masks,
summary arithmetic and common-success comparisons:

```powershell
py -3.12 five_seed/research/scripts/verify_independent_package.py --root five_seed --scores
```

These verification commands use saved arrays; they do not retrain models or execute
PE files. Original Windows orchestration is not claimed to be Linux-validated.
The package's README describes dependencies and optional expensive reruns separately.

## Historical context

`historical/` contains frozen benchmark records, the fresh three-seed summaries and
saved scores, and retained code for the historical protocols. Historical and new
studies use different access models and share some source pools. Do not pool them
as independent replications. The additional EMBER2024-only seeds from the older
spread experiment are not the five-seed direct-oracle study.

## Scope and external prerequisites

The release supports checking saved evidence and inspecting implementation.
Raw source datasets, full Fit feature arrays and model weights are external
prerequisites for training/prediction reruns. `five_seed/EXTERNAL_ARTIFACTS.json`
records expected hashes for explicit omissions. Hash/score checks do not establish
a clean-install independent training rerun, malware functionality or population FPR.
Attacker-owned benign surrogate feedback has not been evaluated.

The paper is one self-contained manuscript; this repository guide is not a separate
paper appendix. Original scientific receipts are preserved byte-for-byte. The
five corrected Table III entries are recorded in `paper/CORRECTIONS.json`.

## Anonymity substitutions

`PUBLICATION_SANITIZATION.json` records presentation-only contact-link and
authoring-helper machine-path substitutions. Scientific computation sources and
original experimental receipts are unchanged. Original launch-snapshot hashes
remain historical records; updated publication hashes cover the substituted files.

## Paper-table verification

Run `python verify_paper_table.py` from this directory to check all ten Table III
rows against the saved fixed-threshold CSV, including VMC. This uses only
Python standard-library arithmetic and reads the manuscript XML; no models run.
