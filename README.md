# X-SENTINEL research code and saved results

This artifact contains the implementations and existing experimental records
used for the revised paper. No experiment was rerun for this publication update.

## Contents

| Paper component | Code | Saved results |
| --- | --- | --- |
| Tables IV-VIII; Figure 2; five-seed attack and sanitization study | `five_seed/research/scripts/` and `five_seed/research/src/xsentinel/` | `five_seed/outputs/jstis_self_service_2026_11_26/independent_completion/` |
| Table III; Figure 1; frozen 54-configuration benchmark | `historical/research/src/xsentinel/primary_workflow.py`, `primary_reporting.py` | `historical/outputs/primary/`; `historical/analysis/fixed_threshold_per_run.csv` |
| Historical three-seed static/adaptive context | `historical/research/scripts/run_jstis_attacks.py`, `evaluate_jstis_followup.py`, `summarize_jstis_followup.py` | `historical/outputs/jstis_revision_2026_11_09/followup/` |
| Bounded post-training evasion | `historical/research/scripts/run_multiview_adaptive_2026_10_27.py` | `historical/outputs/teacher_revision_2026_10_27/adaptive_multiview/` |
| Necessary constraints on selected trigger specifications | `five_seed/research/scripts/audit_independent_triggers.py`, `revision/trigger_invariants.py` | `five_seed/outputs/jstis_self_service_2026_11_26/independent_completion/trigger_audit_v1/REPORT.json` |

The five-seed study includes EMBER2018 and EMBER2024, seeds 17/29/43/59/71,
40 unfiltered logical endpoints, 120 sanitizer configurations, 160 saved-score
variants, and 960 detector metric rows. The data allocation, locked protocols,
candidate records, search trajectories, removal masks and raw score arrays are
retained. Canonical tables are `per_seed.csv`, `summary.csv` and
`common_success.csv` under the five-seed `audit_final_v1/` result directory.

`audit_independent_results.py` is the original scientific aggregation program:
it computes rates, confidence intervals, seed summaries and common-success
contrasts from evaluation records. Its name does not indicate manuscript QA.
The trigger-constraint program is likewise a reported research method.

## Code layout and external prerequisites

Use the Python 3.12 environment recorded in each `research/requirements-lock.txt`.
The lock records the original full environment, including some unused optional
packages. Each `research/src` contains the transitive local dependencies of its
published research entry points and the original third-party licenses. Selected
scientific sources are retained without changes to their computation.

Run five-seed entry points from the `five_seed/` directory; historical scripts
use their original working directory and explicit CLI paths as shown by `--help`
or the source. Windows-specific orchestration is retained; Linux portability
has not been validated. Use a new output namespace for an intentional rerun.

This is a saved-evidence release. Raw corpora, full feature matrices, models,
historical allocation databases and some original frozen-model caches must be
obtained separately for training or prediction reruns. Expected external
identities for the five-seed study are in `five_seed/EXTERNAL_ARTIFACTS.json`.
Code and saved arrays do not constitute a validated clean-install training rerun.
The attacker-owned benign surrogate experiment has not been run.

The frozen, historical three-seed and five-seed protocols have different access
models and reuse some source pools. They must not be pooled as independent-file
replications. Historical launch receipts retain their original source inventories;
they may name presentation files intentionally absent from this research-only
tree. `FILES.sha256` identifies the files actually distributed here.
