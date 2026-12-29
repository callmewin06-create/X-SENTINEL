"""Phase 4: Unified master results CSV, statistical validation (CIs, Cohen's dz, Wilcoxon, FPR tie audit), and dataset/leakage audit."""
from __future__ import annotations

import os

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
EXP3_DIR = Path(os.environ.get("EXP3_ARCHIVE_DIR", REPO / "archive/exp3_bodmas_adaptive"))
T2_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track2_family_disjoint"
T3_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track3_temporal_drift"


def sha256_stream(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def paired_stats(diffs: np.ndarray) -> dict:
    a = np.asarray(diffs, dtype=np.float64)
    a = a[np.isfinite(a)]
    n = int(len(a))
    if n == 0:
        return {"n": 0}
    mean = float(a.mean())
    sd = float(a.std(ddof=1)) if n > 1 else 0.0
    if n > 1 and sd > 0:
        t_crit = float(stats.t.ppf(0.975, df=n - 1))
        se = sd / math.sqrt(n)
        ci = [mean - t_crit * se, mean + t_crit * se]
        cohen_dz = mean / sd
        try:
            _, p_wil = stats.wilcoxon(a, zero_method="wilcox")
            p_wil = float(p_wil)
        except Exception:
            p_wil = None
    else:
        ci = [mean, mean]
        cohen_dz = None
        p_wil = 1.0 if np.allclose(a, 0.0) else None
    return {
        "n": n,
        "mean": round(mean, 4),
        "sd": round(sd, 4),
        "min": round(float(a.min()), 4),
        "max": round(float(a.max()), 4),
        "ci95_t": [round(ci[0], 4), round(ci[1], 4)],
        "cohen_dz": round(cohen_dz, 4) if cohen_dz is not None else None,
        "wilcoxon_p_exploratory_non_indep": round(p_wil, 4) if p_wil is not None else None,
        "n_pos": int((a > 0).sum()),
        "n_neg": int((a < 0).sum()),
        "n_zero": int((a == 0).sum()),
    }


def main():
    # 1. Master CSV unifying Track 1, Track 2, Track 3 (keep_default_na=False so "None" stays literal!)
    dfs = []
    for fname in ("track1_m2_matched_fpr.csv", "track2_m2_matched_fpr.csv", "track3_temporal_m2.csv"):
        d = pd.read_csv(OUT_DIR / fname, keep_default_na=False)
        dfs.append(d)
    master = pd.concat(dfs, ignore_index=True, sort=False)
    for col in ("asr_pct", "recall_pct", "h_over_e_pct", "joint_miss_pct", "test_fpr_pct", "target_fpr", "auroc", "pauroc_0.001", "pauroc_0.01"):
        master[col] = pd.to_numeric(master[col], errors="coerce")
    master_path = OUT_DIR / "EXPERIMENT_RESULTS_MASTER.csv"
    master.to_csv(master_path, index=False)

    # Verify Joint == ASR - H/E identity on every single row
    valid = master["asr_pct"].notna() & master["h_over_e_pct"].notna() & master["joint_miss_pct"].notna()
    max_err = float(np.abs(master.loc[valid, "joint_miss_pct"] - (master.loc[valid, "asr_pct"] - master.loc[valid, "h_over_e_pct"])).max())
    assert max_err < 1e-10, f"Identity violation: {max_err}"

    # 2. Key Statistical Comparisons (M2 paired IF32-None, M4 2-sided vs 1-sided)
    m2_tests = {}
    for trk, lrn, flt, arm in [
        ("track1_archived_bodmas", "LightGBM", "IF_Top32_SHAP", "static_spread_10"),
        ("track1_archived_bodmas", "LightGBM", "IF_Top32_SHAP", "reduced_aware"),
        ("track1_archived_bodmas", "LightGBM", "Random_Control_5pct", "static_spread_10"),
        ("track2_family_disjoint", "LightGBM", "IF32", "static_spread_10"),
        ("track2_family_disjoint", "HistGradientBoosting", "IF32", "static_spread_10"),
        ("track2_family_disjoint", "HistGradientBoosting", "Random", "static_spread_10"),
        ("track2_family_disjoint", "HistGradientBoosting", "AC-S", "static_spread_10"),
        ("track3_temporal", "LightGBM", "IF32", "static_spread_10"),
    ]:
        for meth in ("Reduced", "VMC", "Full", "BGS", "TADR", "Raw_kNN_top32"):
            for mode in ("native_cal", "matched_fpr_0.5pct", "matched_fpr_0.8pct"):
                sub_n = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == arm) & (master["filter"] == "None") & (master["method"] == meth) & (master["op_mode"] == mode)].sort_values("seed")
                sub_f = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == arm) & (master["filter"] == flt) & (master["method"] == meth) & (master["op_mode"] == mode)].sort_values("seed")
                if len(sub_n) == 0 or len(sub_f) == 0:
                    continue
                mg = sub_f.merge(sub_n, on="seed", suffixes=("_f", "_n"))
                key = f"{trk}|{lrn}|{arm}|{flt}|{meth}|{mode}"
                if meth in ("Reduced", "VMC", "BGS") or (lrn == "HistGradientBoosting" and mode == "matched_fpr_0.5pct"):
                    m2_tests[key] = {
                        "delta_asr_pp": paired_stats((mg["asr_pct_f"] - mg["asr_pct_n"]).to_numpy()),
                        "delta_h_over_e_pp": paired_stats((mg["h_over_e_pct_f"] - mg["h_over_e_pct_n"]).to_numpy()),
                        "delta_joint_pp": paired_stats((mg["joint_miss_pct_f"] - mg["joint_miss_pct_n"]).to_numpy()),
                        "delta_pauc01": paired_stats((mg["pauroc_0.01_f"] - mg["pauroc_0.01_n"]).to_numpy()),
                    }

    # FPR tie-deviation audit on matched_fpr_* modes
    fpr_audit = {}
    for mode in ("matched_fpr_0.1pct", "matched_fpr_0.5pct", "matched_fpr_0.8pct"):
        sub = master[master["op_mode"] == mode]
        dev = sub["test_fpr_pct"] - (sub["target_fpr"] * 100.0)
        fpr_audit[mode] = {
            "n_rows": int(len(sub)),
            "max_overshoot_pp": round(float(dev.max()), 4),
            "min_undershoot_pp": round(float(dev.min()), 4),
            "mean_abs_dev_pp": round(float(dev.abs().mean()), 4),
            "n_exact_or_below": int((dev <= 1e-9).sum()),
            "n_exceeded_by_ties": int((dev > 1e-9).sum()),
        }

    # M4 paired AUROC differences (sym_dev - one_sided)
    m4_tests = {}
    for fname, trk in [("track1_m4_twosided_results.csv", "T1"), ("track2_m4_twosided.csv", "T2"), ("track3_temporal_m4.csv", "T3")]:
        d4 = pd.read_csv(OUT_DIR / fname)
        d4 = d4[d4["method"] == "Reduced"]
        for (lrn, arm), g in d4.groupby(["learner", "arm"]):
            m4_tests[f"{trk}|{lrn}|{arm}"] = {
                "one_sided_auroc_mean": round(float(g["one_sided_auroc"].mean()), 4),
                "sym_dev_auroc_mean": round(float(g["sym_dev_auroc"].mean()), 4),
                "delta_auroc_sym_minus_1s": paired_stats((g["sym_dev_auroc"] - g["one_sided_auroc"]).to_numpy()),
                "delta_recall_split_minus_1s": paired_stats((g["split_tail_recall_pct"] - g["one_sided_recall_pct"]).to_numpy()),
            }

    stat_out = {
        "master_csv_rows": int(len(master)),
        "identity_valid_rows": int(valid.sum()),
        "max_joint_identity_abs_error": max_err,
        "non_independence_note": "Paired seeds share underlying source records within each split; Wilcoxon p-values are descriptive/exploratory only (low power at n=3 or n=5).",
        "fpr_tie_audit": fpr_audit,
        "m2_paired_tests": m2_tests,
        "m4_paired_tests": m4_tests,
    }
    (OUT_DIR / "statistical_audit.json").write_text(json.dumps(stat_out, indent=2), encoding="utf-8")

    # 3. Dataset Provenance & Data Leakage Audit
    bod_npz = Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz"))
    bod_meta = Path(os.environ.get("BODMAS_META_PATH", REPO / "data/public/bodmas/bodmas_metadata.csv"))
    with np.load(bod_npz, allow_pickle=False) as z:
        X = z["X"]
        y = z["y"]
    meta = pd.read_csv(bod_meta)
    # Check duplicate feature vectors (fast rounded byte hash on float32 matrix)
    row_hashes = np.array([hashlib.blake2b(X[i].tobytes(), digest_size=8).digest() for i in range(len(X))])
    n_unique_vec = int(len(np.unique(row_hashes)))
    n_dup_vec = int(len(X) - n_unique_vec)
    n_unique_sha = int(meta["sha"].nunique())
    # Split pairwise disjointness verification
    sp_checks = {}
    for label, sp_path in [
        ("track1_bodmas50k", EXP3_DIR / "split_indices.npz"),
        ("track2_family_disjoint", T2_DIR / "family_disjoint_split.npz"),
        ("track3_temporal", T3_DIR / "temporal_split.npz"),
    ]:
        sp = np.load(sp_path, allow_pickle=False)
        keys = list(sp.files)
        overlap_total = 0
        dup_within = 0
        dup_vec_cross_fit_final = 0
        for i, ki in enumerate(keys):
            si = set(sp[ki].tolist())
            dup_within += len(sp[ki]) - len(si)
            for kj in keys[i + 1:]:
                overlap_total += len(si & set(sp[kj].tolist()))
        if "fit" in sp.files and "final" in sp.files:
            dup_vec_cross_fit_final = len(set(row_hashes[sp["fit"]].tolist()) & set(row_hashes[sp["final"]].tolist()))
        sp_checks[label] = {
            "roles": keys,
            "duplicates_within_roles": int(dup_within),
            "index_overlaps_across_roles": int(overlap_total),
            "identical_feature_vec_fit_vs_final": int(dup_vec_cross_fit_final),
        }

    ds_audit = {
        "bodmas_npz_sha256": sha256_stream(bod_npz),
        "bodmas_npz_bytes": int(bod_npz.stat().st_size),
        "bodmas_metadata_sha256": sha256_stream(bod_meta),
        "bodmas_metadata_bytes": int(bod_meta.stat().st_size),
        "shape": [int(X.shape[0]), int(X.shape[1])],
        "dtype": str(X.dtype),
        "n_benign": int((y == 0).sum()),
        "n_malware": int((y == 1).sum()),
        "n_families_non_null": int(meta["family"].nunique()),
        "n_malware_missing_family": int(meta.loc[y == 1, "family"].isna().sum()),
        "n_benign_missing_timestamp": int(pd.to_datetime(meta.loc[y == 0, "timestamp"], utc=True, errors="coerce").isna().sum()),
        "n_malware_missing_timestamp": int(pd.to_datetime(meta.loc[y == 1, "timestamp"], utc=True, errors="coerce").isna().sum()),
        "unique_sha_count": n_unique_sha,
        "unique_feature_vectors": n_unique_vec,
        "duplicate_feature_vectors": n_dup_vec,
        "non_finite_values": int((~np.isfinite(X)).sum()),
        "split_disjointness_checks": sp_checks,
    }
    (OUT_DIR / "dataset_and_leakage_audit.json").write_text(json.dumps(ds_audit, indent=2), encoding="utf-8")
    print("=== PHASE 4 AUDITS DONE ===")
    print(f"Master CSV: {len(master)} rows, max_err={max_err:.2e}")
    print(f"BODMAS: {X.shape}, dup_vecs={n_dup_vec}, non_finite={ds_audit['non_finite_values']}")
    print("Split checks:", json.dumps(sp_checks, indent=2))
    print("FPR tie audit:", json.dumps(fpr_audit, indent=2))


if __name__ == "__main__":
    main()
