# Reproduction Guide (Three-Dataset Pipeline)

All scripts are environment-parameterized so no author-specific paths are embedded.

## 1. Environment Variables

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `XSENTINEL_REPO` | Repository root directory | Auto-detected from script location |
| `XSENTINEL_WORK_DIR` | Output directory for splits, checkpoints, and bundles | `<repo>/work` |
| `BODMAS_NPZ_PATH` | Path to `bodmas.npz` | `<repo>/data/public/bodmas/bodmas.npz` |
| `BODMAS_META_PATH` | Path to `bodmas_metadata.csv` | `<repo>/data/public/bodmas/bodmas_metadata.csv` |
| `EMBER2024_SRC_DIR` | Read-only directory containing raw `EMBER2024` files | `./data/ember2024_raw` |
| `EXP2_ARCHIVE_DIR` / `EXP3_ARCHIVE_DIR` | Optional archived Track 1 model/score directories | `<repo>/archive/...` |
| `BENIGN_FIXTURE_PATH` / `BENIGN_PE_DIR` | Benign PE fixtures directory for Track 4 | `<work>/fixtures` |
| `AUDIT_BASE_DIR` / `AUDIT_DATA_DIR` / `AUDIT_OUT_DIR` | Paths for `scripts/audit_*.py` | `<repo>/outputs`, `data`, `evidence` |
| `ISOLATION_PROFILE_PATH` | Optional sandbox profile JSON for manifest recording | `/run/isolation/active-profile.json` |
| `ANONYMITY_EXTRA_PATTERNS_FILE` | Optional regex file for local double-blind checks | Unset |

## 2. Prepare Disjoint Splits

1. **EMBER2018 v2:** Place or materialize `ember2018_split.npz` under `$XSENTINEL_WORK_DIR/data/ember2018/`.
2. **EMBER2024 v3 PE (read-only streaming):**
   ```bash
   EMBER2024_SRC_DIR=/path/to/ember2024_readonly python3 eval_v2/prep_ember2024_split.py
   ```

## 3. Run Experimental Tracks

```bash
python3 eval_v2/run_track1_archived_bodmas.py
python3 eval_v2/run_gap1_track1_clean_if32.py
python3 eval_v2/run_track2_family_disjoint.py
python3 eval_v2/run_track3_temporal_drift.py
python3 eval_v2/run_gap2_track3_m3_shifts.py
python3 eval_v2/run_track4_benign_pe_gates.py
python3 eval_v2/run_gap3_phase2a_expanded.py
python3 eval_v2/run_ember_tracks.py --dataset ember2018
python3 eval_v2/run_ember_tracks.py --dataset ember2024
```

## 4. Audits and Outputs

```bash
python3 eval_v2/run_phase4_audits_3ds.py
python3 eval_v2/build_figures_and_bundle.py
python3 eval_v2/build_supplementary.py
python3 eval_v2/run_anonymity_audit.py
```

Outputs are written under `$XSENTINEL_WORK_DIR` and remain git-ignored.

## 5. Unit Tests

```bash
PYTHONPATH=src:eval_v2:scripts python3 -m pytest -q tests/
```
