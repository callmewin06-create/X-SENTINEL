# Decomposing Two-Stage PE Backdoor Defenses (Anonymous Research Artifact)

This branch contains the **pure source code** for reproducing the three-dataset (`BODMAS`, `EMBER2018 v2`, `EMBER2024 v3 PE`) evaluation and audit pipeline. In accordance with double-blind review policy and repository hygiene standards, this branch contains **no** execution outputs, pre-computed tables, figures, manuscripts, trained models, datasets, or binary samples.

## Repository Layout

- `src/xsentinel/` — Core feature schemas (`V2_PRIMARY`, `V3_PRIMARY`), attribution signals, calibration, training-time filters, coordinate-tail diagnostics, and PE vectorization library.
- `eval_v2/` — Parameterized three-dataset evaluation, statistical audit, and artifact-building pipeline (Tracks 1–6).
- `scripts/` — Read-only replay/audit utilities (`audit_filter_budgets.py`, `audit_clean_if.py`, `audit_defensive_views.py`, `audit_paired_rates.py`).
- `tests/` — Self-contained unit tests (`test_eval_core.py`, `test_coordinate_tail.py`).
- `REPRODUCTION_GUIDE.md` — Environment variables and end-to-end reproduction steps.

## Quick Verification

```bash
python3 -m pytest -q
```

All tests run on synthetic data and require no external datasets, trained checkpoints, or PE binaries.

## License & Isolation Notice

Upstream third-party license notices for feature extraction components are preserved inside `src/xsentinel/` (`EMBER_LICENSE.txt`, `THREMBER_LICENSE.txt`). Any experiments touching real PE files should be executed solely inside an isolated offline sandbox VM.
