# Independent completion execution checkpoint

## Updated execution after approval of remaining-work plan, 28 November

The engineering pilot is complete (12logical/7unique fits). Formal attacks are
running. The earlier sections below are historical checkpoints, not live status.
Use study-root `MATRIX_STATUS.json`, `FILTER_STATUS.json`, `EVALUATION_STATUS.json`
and logs to inspect current state. All registered attack source bytes were
rechecked unchanged; Confirmation/Final were still unopened at this update.

New downstream code: `run_independent_filters.py`,
`evaluate_independent_study.py`, `audit_independent_results.py`, and
`revision/independent_pipeline.py`. The silhouette allocation hard-limit bug is
fixed.31 selected tests passed, including an inert toy score/cache round trip
and independent threshold/metric reconstruction. This is not a completed
sanitizer benchmark or full resource validation on the real training pool.

Workers now queued: filter session94293 waits for all attacks, then screens
Confirmation without reselection, processes6configs per static/Reduced endpoint,
validates coverage and seals filters. Evaluation session26230 waits for complete
filters, locks its evaluation protocol before materializing Final, scores all
planned endpoints and invokes the independent score audit/canonical export.
These workers train/score sequentially after the preceding stage, not in parallel
with the current training matrix. Earlier waiting sessions22429/22096 were
interrupted before any held-out access to finish code review; they are not live.

Do not edit the queued workers' imported source bytes while they wait: startup
hash guards will reject drift. If a code fix is required, interrupt only the
affected waiting worker, preserve receipts and relaunch under its exact identity.
Do not interrupt matrix session21991 to edit downstream code.

Remaining after these jobs: audit issues/resource failures if any, full parity
attempt when a pinned legacy runtime can be used, final paper/response matrix,
render QA, and extracted reproduction package. Modern static vectors for8benign
variants are saved at `benign_parity_probe_v1`; actual LIEF0.9 parity remains
unestablished. Current LIEF is0.16.6, Docker engine is unavailable, launcher has
no installed Python interpreters. No PE was executed. No final paper or entire
study completion is claimed by this checkpoint.

User approved the whole plan in `docs/plans/JSTIS_INDEPENDENT_COMPLETION_PLAN_2026_11_26.md`.
This checkpoint is not a completed study or a paper-readiness decision.

Output root: `outputs/jstis_self_service_2026_11_26/independent_completion/`.
Scientific interpreter: root `.venv/Scripts/python.exe`. Old locked scientific
source, models and arrays are unchanged; additions live in versioned scripts/modules.

## Live work started 28 November 2026

- Engineering pilot EMBER2018/seed17/budget4, worker PID6016, exec session59434;
  log `logs/pilot_EMBER2018_seed17.log`. Clean fit completed in123.73seconds,
  clean peak working set3,929,411,584bytes. First candidate was recorded; do not
  interpret pilot effectiveness or mix its candidates into formal results.
- EMBER2024 oracle materialization was rerun with an immutable source snapshot,
  session40145, log `logs/materialize_EMBER2024_oracle.log`. Earlier preprocessing
  output is preserved at `data/EMBER2024/oracle_preflight_before_source_snapshot`.
  The earlier process had read its script before an unrelated held-out-gate edit;
  regeneration avoids an ambiguous script hash at completion. No formal V3 search
  used the earlier output. Compare array hashes after regeneration.
- Serial matrix driver PID12624, exec session21991;
  log `logs/matrix_driver.log`, live state `MATRIX_STATUS.json`.
  It waits for the pilot seal and both completed oracle pools, validates an
  engineering/resource gate without selecting by effectiveness, snapshots and
  registers code, then runs all ten formal cells with one training subprocess.
  It stops at `ALL_ATTACKS_LOCKED`, with Confirmation/Final unopened.

Check live status and logs before starting/resuming any process. A stale exec
session ID is not evidence that the process failed; inspect saved receipts first.
The driver uses an OS file lock to reject a second matrix driver. Formal source
must remain byte-identical after registration. Infrastructure failures are not
`NO_VALID_ATTACK`; resume existing candidate cache under its exact protocol.

## Verification already recorded

- `baseline_audit/REPORT.json`: PASS,4,737 assertions,1,399 hash comparisons,
  1,301 unique old files including216 frozen primary artifacts.
- From research cwd: `../.venv/Scripts/python.exe -m pytest
  tests/test_independent_filters.py tests/test_independent_study.py
  tests/test_trigger_invariants.py -q`:22 passed.
- Tests cover canonical Reduced scores, strict ties, different arm objectives,
  deterministic bounded replay, infrastructure errors, global held-out gates,
  sparse leaf-category invariance, centering, spectral numerical agreement,
  AC separation and degenerate representations. These do not prove efficacy.
- Threadpoolctl3.7's Windows module snapshot returned ANSI-mangled DLL paths in
  the Unicode workspace. The new process-local `windows_threadpools` shim resolves
  existing handles using the wide-character API. Installed dependencies were not
  edited. The formerly failing filter tests then passed.

## Current execution checkpoint on 29 November 2026

This section supersedes the pending implementation list from 28 November.
The process IDs and session IDs in the preceding historical log are obsolete.
Read live phase status files before any resume; never launch a duplicate worker.

- Pilot and resource gate passed; the formal matrix completed all10cells,
  480logical evaluations and389candidate-model fits. The global attack seal
  exists. Exact shared candidates are not independent fits.
- Confirmation has been materialized and all40logical screens recorded after
  the global attack seal, without reselection.
- Sanitizer orchestration is implemented and its source/recipe frozen in
  `FILTER_PROTOCOL.json`. Masks, embeddings, retained-data identities, exact
  model reuse and recovery reporting are wired. The live serial worker is
  session48778; progress is `FILTER_STATUS.json` and
  `logs/filter_driver.log`. Count completed `filters/**/RESULT.json` records
  against120; a partial count is not a global filter seal.
- The Final evaluator and independent auditor are implemented and covered by
  synthetic score/cache tests. Evaluator session66008 waits for the global
  filter seal. Its source must remain unchanged while waiting. It then locks
  the evaluation contract, opens Final, exports scores and runs the new auditor.
- Modern benign fixture extraction is recorded, but legacy-extractor parity
  remains unestablished. No additional malware evidence has returned from Phuc.
- The selected-trigger audit covers40logical endpoints/39unique specs:
  0hard contradictions,32unresolved and7with no detected contradiction.
  These are necessary-rule findings, not functionality certification.
- The two-column Word builder now retains native display/inline math. The
  historical-content layout probe was rendered and inspected on all13pages.
  A separately prepared article draft includes the new methods and explicit
  research questions, while withholding new Final results.
- Reproduction code previews have extracted-package software/hash QA.
  `verify_independent_package.py --root . --scores` will additionally recompute
  bundled saved-score arithmetic in a final evidence package. It cannot replace
  independently rerunning the omitted feature arrays/model weights.

## Remaining execution and release gates

1. Finish all120filter outcomes or registered scientific N/A cases, with
   masks/models locked before Final. Preserve infrastructure failures and resume
   exact identities; do not lower budgets or hot-patch frozen source.
2. Let the queued evaluator finish and inspect the independent Final audit,
   per-seed denominators, Confirmation failures, common-success contrasts,
   utility, poison recovery and all observed FPR exceedances.
3. Assemble tables/figures/supplement from the canonical audited CSV. Rewrite
   both abstracts, research-question answers and conclusion around the actual
   new results. Keep historical three-seed evidence separate from five-seed
   results. Finish outstanding bibliography fields and17-item responses.
4. Generate article Word and journal LaTeX/PDF in the official JSTIS templates,
   both with two-column narrative as requested. Render and inspect every final
   article/supplement page; the format probe does not waive this gate.
5. Build the final evidence reproduction ZIP and validate its extracted
   manifest, software tests and saved-score arithmetic. Record external input/
   model prerequisites; do not claim full training reproduction from smoke tests.

Phuc's malware VM evidence, legacy parity and author-supplied publication
metadata remain explicitly separate. No new final paper or final reproduction
release exists until these local release gates pass; malware evidence is not
silently inferred from feature-space success.
