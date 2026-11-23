# Attribution Concentration Fails Under Adaptive Poisoning: Anonymous Artifact

Companion reproducibility package for **"Attribution Concentration Fails Under Adaptive Poisoning: An Evaluation on LightGBM PE Classifiers"** (submitted to JSTIS under double-blind review).

## Repository Layout

- `src/xsentinel/`: Core scientific implementation (schema-versioned PE views V2/V3, exact TreeSHAP component extraction, VMC/TADR/BGS/BPG calibration, selectors, baselines, and training-time filter utilities).
- `scripts/exp1_pe_trigger_audit.py`: Automated PE/COFF header bounds, Windows >96-section loader cap, hash/histogram invertibility, and coupled layout audit across all 102 persisted trigger specifications (`63/102` realizability barriers; `18/102` hard PE violations).
- `scripts/exp2_training_sanitization_baselines.py`: Training-time sanitization benchmark (`54` retrained LightGBM models across 3 seeds × 2 attacks × 9 configurations: Spectral Signatures on SHAP-All/SHAP-Top32/Sparse Leaf-Index, Activation Clustering on SHAP & Leaf-Index, IF-Top32-SHAP, and Random-5% control) on BODMAS-50K.
- `scripts/exp3_bodmas_adaptive_reduced.py`: Direct `Reduced`-aware adaptive poisoning evaluation (`Static-10`, `ASR-only`, `VMC-aware`, `Reduced-aware`) under a strictly disjoint 7-role split on BODMAS-50K (`50K/10K/10K/10K/500/2K/20K`).
- `scripts/exp4_regen_figures.py`: Reproduction script for publication figures (`fig1_recall_vs_asr`, `fig2_clean_data_budgets`, `fig3_adaptive_and_sanitization`).
- `results/`: Verified experimental CSV/JSON tables, 300 DPI PNG and vector PDF figures, and `SHA256SUMS.txt`.
- `SUPPLEMENTARY_MATERIAL.md`: Full legacy cohort tables (`Tables S-I` to `S-III`) and complete Exp 1–3 supplementary tables (`Tables S-IV` to `S-VI`) relocated from the compact main paper.

## Dataset Scope & Integrity Check

- **PE/COFF Audit (`Exp 1`):** Operates on the persisted EMBER2018/EMBER2024 trigger specifications (`54` frozen + `36` fresh static + `12` fresh adaptive).
- **Retraining & Sanitization (`Exp 2`, `Exp 3`):** Executed under strictly disjoint splits on **BODMAS-50K** using the identical 2,381-feature EMBER V2 schema (`data/public/bodmas/bodmas.npz`; raw dataset files are excluded due to size and third-party distribution terms).
- **Checksum Verification:**
  ```bash
  cd results && sha256sum -c SHA256SUMS.txt
  ```

## Reproducing Experiments

Set `PYTHONPATH=src` and optionally `XSENTINEL_ROOT=/path/to/data_and_triggers_root`:
```bash
PYTHONPATH=src python3 scripts/exp1_pe_trigger_audit.py
PYTHONPATH=src python3 scripts/exp3_bodmas_adaptive_reduced.py
PYTHONPATH=src python3 scripts/exp2_training_sanitization_baselines.py
PYTHONPATH=src python3 scripts/exp4_regen_figures.py
```
