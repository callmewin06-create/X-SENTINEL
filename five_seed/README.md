# Independent study reproduction package

This package preserves the workspace layout: `research/src`, `research/scripts`,
`research/tests` and scientific outputs under `outputs/`. Use the recorded
Python3.12scientific runtime, not the V3 platform environment. No PE is executed
by the software smoke tests. No database, web service or deployment is needed.

## Software smoke test

From the extracted root, verify every bundled manifest hash first:

```powershell
py -3.12 research/scripts/verify_independent_package.py --root .
```

For a FINAL_SAVED_EVIDENCE package, after installing the pinned scientific
dependencies, add `--scores` to independently recompute saved score counts,
pointwise intervals, strict Calibration thresholds and canonical CSV rates.
This requires no original corpus or model weights. It checks saved evidence
consistency, not independent model execution or training reproduction.

From the extracted package root, create an isolated environment with Python3.12,
then install the exact dependencies in `research/requirements-lock.txt`.
On Windows:

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r research/requirements-lock.txt
Set-Location research
../.venv/Scripts/python.exe -m pytest tests/test_independent_filters.py tests/test_independent_study.py tests/test_independent_pipeline.py tests/test_independent_evaluation.py tests/test_trigger_invariants.py tests/test_article_release_guards.py -q
```

On Linux the interpreter is `.venv/bin/python`; dependency availability remains
platform-specific. The original experiments ran on Windows; do not call the
Windows-only orchestration Linux-validated. Software tests use synthetic arrays,
inert headers and temporary paths; passing them is not an effectiveness result.

## Data and expensive scientific execution

This package does not bundle raw corpora, private malware, huge Fit feature
arrays or model weights. Stage1 metadata manifests/IDs and saved evidence hashes
identify inputs; acquire the public dataset version and reconstruct arrays with
the exact schema, order, labels, dtype and SHA256. Missing arrays must be restored
to their declared identities; do not substitute newly sampled data and call it a
reproduction. The Fit/Selection/Search pools are historically reused. Fresh roles
do not imply temporal/family independence. Seven-role metadata does not replace
the actual source arrays or prove functionality of malware.

First use `FORMAL_REGISTRY.json` and archived protocol locks to verify code/pool
identity. The historical exclusion ledger and source datasets are external
prerequisites for rerunning allocation from scratch. If unavailable, validation
scope is saved-evidence consistency plus software tests, not full scientific
reproduction. Manifests intentionally retain scientific source hashes; missing
external artifacts are not silently accepted as PASS.

The `*_STATUS.json` files are observations, not completion proof. Completion
requires seals and auditor evidence. The pipeline is serial: all attacks locked,
Confirmation without reselection, all filters/models locked, Final, audit.
Final evaluation must not be used to select models, masks or hyperparameters.
An original study namespace is immutable; a new independent reproduction needs
explicitly versioned roles/protocols rather than overwriting the supplied run.

## Package scope

Read `PACKAGE_SCOPE.json`: CODE_PREVIEW contains runnable software but is not the
final evidence release. FINAL_SAVED_EVIDENCE contains audited summaries/scores
and manifests but still requires separately obtained input arrays/model weights
for full training/prediction reruns. No journal submission/acceptance, author
consent, malware-functionality proof or population FPR certification is implied.

## What final evidence verification covers

Final mode bundles original protocol/seal receipts, attack trajectories and
candidate trigger/result records, filter masks/removal receipts, and all160
logical saved-score variants. The verifier recomputes saved counts, pointwise
intervals, strict thresholds, canonical CSV summaries and common-success
contrasts. It checks mask/source-ID/poison-recovery consistency.

`EXTERNAL_ARTIFACTS.json` lists files named by original scientific receipts but
not bundled, with expected SHA256. These omissions are intentional. The original
full seal validator/auditor cannot be rerun without restoring them. Model weights
and feature arrays are absent. Package checks are saved-evidence consistency,
not training/prediction execution or independent attestation. The original audit
wrote PASS before a Windows console-encoding error while printing its output
path; this package does not rewrite its original scientific artifacts.

Authoring helpers are source snapshots, not a self-contained Word renderer.
Canonical documents/templates and the Codex document runtime are external. Use
the separate publication-source package for the final paper. No identifying
operator VM reports, Phuc answers, executables or local session history are
included.
