"""Phase 4 (3-Dataset Unified Audit): Tracks 1–3 (BODMAS) + Track 5 (EMBER2018) + Track 6 (EMBER2024).

Produces:
  - EXPERIMENT_RESULTS_MASTER.csv (all 5 tracks)
  - statistical_audit.json (exact Joint=ASR-H/E check, FPR tie audit, M2/M4 CIs + Cohen's dz + Full/IF32-Random contrasts)
  - dataset_and_leakage_audit.json (BODMAS + EMBER2018 + EMBER2024 provenance & disjointness audits)
"""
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
    # 1. Master CSV unifying all 5 tracks (keep_default_na=False preserves literal "None")
    track_files = [
        "track1_m2_matched_fpr.csv",
        "track2_m2_matched_fpr.csv",
        "track3_temporal_m2.csv",
        "track5_ember2018_m2_matched_fpr.csv",
        "track6_ember2024_m2_matched_fpr.csv",
    ]
    dfs = []
    loaded_tracks = []
    for fname in track_files:
        p = OUT_DIR / fname
        if p.exists():
            d = pd.read_csv(p, keep_default_na=False)
            dfs.append(d)
            loaded_tracks.append({"file": fname, "rows": int(len(d))})
        else:
            raise FileNotFoundError(f"Missing required track CSV: {p}")

    master = pd.concat(dfs, ignore_index=True, sort=False)
    for col in ("asr_pct", "recall_pct", "h_over_e_pct", "joint_miss_pct", "test_fpr_pct", "target_fpr", "auroc", "pauroc_0.001", "pauroc_0.01", "removed_count", "poisons_removed"):
        if col in master.columns:
            master[col] = pd.to_numeric(master[col], errors="coerce")
    master_path = OUT_DIR / "EXPERIMENT_RESULTS_MASTER.csv"
    master.to_csv(master_path, index=False)

    # Verify Joint == ASR - H/E identity on every row
    valid = master["asr_pct"].notna() & master["h_over_e_pct"].notna() & master["joint_miss_pct"].notna()
    max_err = float(np.abs(master.loc[valid, "joint_miss_pct"] - (master.loc[valid, "asr_pct"] - master.loc[valid, "h_over_e_pct"])).max())
    assert max_err < 1e-10, f"Identity violation: {max_err}"

    # 2. Key M2 paired tests (Filter - None, plus IF32 - Random)
    m2_tests = {}
    specs = [
        ("track1_archived_bodmas", "LightGBM", "IF_Top32_SHAP", "static_spread_10"),
        ("track1_archived_bodmas", "LightGBM", "IF_Top32_SHAP", "reduced_aware"),
        ("track1_archived_bodmas", "LightGBM", "Random_Control_5pct", "static_spread_10"),
        ("track2_family_disjoint", "LightGBM", "IF32", "static_spread_10"),
        ("track2_family_disjoint", "LightGBM", "IF32", "reduced_aware"),
        ("track2_family_disjoint", "HistGradientBoosting", "IF32", "static_spread_10"),
        ("track2_family_disjoint", "HistGradientBoosting", "Random", "static_spread_10"),
        ("track2_family_disjoint", "HistGradientBoosting", "AC-S", "static_spread_10"),
        ("track3_temporal", "LightGBM", "IF32", "static_spread_10"),
        ("track5_ember2018", "LightGBM", "IF32", "static_spread_10"),
        ("track5_ember2018", "LightGBM", "IF32", "reduced_aware"),
        ("track5_ember2018", "LightGBM", "Random", "static_spread_10"),
        ("track5_ember2018", "HistGradientBoosting", "IF32", "static_spread_10"),
        ("track5_ember2018", "HistGradientBoosting", "Random", "static_spread_10"),
        ("track6_ember2024", "LightGBM", "IF32", "static_spread_10"),
        ("track6_ember2024", "LightGBM", "IF32", "reduced_aware"),
        ("track6_ember2024", "LightGBM", "Random", "static_spread_10"),
        ("track6_ember2024", "HistGradientBoosting", "IF32", "static_spread_10"),
        ("track6_ember2024", "HistGradientBoosting", "Random", "static_spread_10"),
    ]
    for trk, lrn, flt, arm in specs:
        for meth in ("Reduced", "VMC", "Full", "BGS", "TADR", "Raw_kNN_top32"):
            for mode in ("native_cal", "matched_fpr_0.5pct", "matched_fpr_0.8pct"):
                sub_n = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == arm) & (master["filter"] == "None") & (master["method"] == meth) & (master["op_mode"] == mode)].sort_values("seed")
                sub_f = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == arm) & (master["filter"] == flt) & (master["method"] == meth) & (master["op_mode"] == mode)].sort_values("seed")
                if len(sub_n) == 0 or len(sub_f) == 0:
                    continue
                mg = sub_f.merge(sub_n, on="seed", suffixes=("_f", "_n"))
                key = f"{trk}|{lrn}|{arm}|{flt}|{meth}|{mode}"
                m2_tests[key] = {
                    "delta_asr_pp": paired_stats((mg["asr_pct_f"] - mg["asr_pct_n"]).to_numpy()),
                    "delta_h_over_e_pp": paired_stats((mg["h_over_e_pct_f"] - mg["h_over_e_pct_n"]).to_numpy()),
                    "delta_joint_pp": paired_stats((mg["joint_miss_pct_f"] - mg["joint_miss_pct_n"]).to_numpy()),
                    "delta_pauc01": paired_stats((mg["pauroc_0.01_f"] - mg["pauroc_0.01_n"]).to_numpy()),
                }

    # Explicit IF32 - Random contrasts at matched_fpr_0.5pct (Static)
    if32_vs_rnd = {}
    for trk, lrn, flt_if, flt_rnd in [
        ("track1_archived_bodmas", "LightGBM", "IF_Top32_SHAP", "Random_Control_5pct"),
        ("track2_family_disjoint", "LightGBM", "IF32", "Random"),
        ("track2_family_disjoint", "HistGradientBoosting", "IF32", "Random"),
        ("track3_temporal", "LightGBM", "IF32", "Random"),
        ("track5_ember2018", "LightGBM", "IF32", "Random"),
        ("track5_ember2018", "HistGradientBoosting", "IF32", "Random"),
        ("track6_ember2024", "LightGBM", "IF32", "Random"),
        ("track6_ember2024", "HistGradientBoosting", "IF32", "Random"),
    ]:
        for meth in ("Reduced", "VMC", "Full", "BGS"):
            si = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == "static_spread_10") & (master["filter"] == flt_if) & (master["method"] == meth) & (master["op_mode"] == "matched_fpr_0.5pct")].sort_values("seed")
            sr = master[(master["track"] == trk) & (master["learner"] == lrn) & (master["arm"] == "static_spread_10") & (master["filter"] == flt_rnd) & (master["method"] == meth) & (master["op_mode"] == "matched_fpr_0.5pct")].sort_values("seed")
            if len(si) and len(sr):
                mg = si.merge(sr, on="seed", suffixes=("_if", "_rnd"))
                if32_vs_rnd[f"{trk}|{lrn}|{meth}"] = paired_stats((mg["joint_miss_pct_if"] - mg["joint_miss_pct_rnd"]).to_numpy())

    # 3. FPR tie-deviation audit on matched_fpr_* modes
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

    # 4. M4 paired AUROC differences (sym_dev - one_sided) across ALL 5 tracks
    m4_tests = {}
    for fname, trk in [
        ("track1_m4_twosided_results.csv", "T1"),
        ("track2_m4_twosided.csv", "T2"),
        ("track3_temporal_m4.csv", "T3"),
        ("track5_ember2018_m4_twosided.csv", "T5_EMBER2018"),
        ("track6_ember2024_m4_twosided.csv", "T6_EMBER2024"),
    ]:
        d4 = pd.read_csv(OUT_DIR / fname)
        d4r = d4[d4["method"].isin(["Reduced", "VMC", "Full"])]
        for (lrn, arm, meth), g in d4r.groupby(["learner", "arm", "method"]):
            entry = {
                "n_seeds": int(len(g)),
                "one_sided_auroc_mean": round(float(g["one_sided_auroc"].mean()), 4),
                "sym_dev_auroc_mean": round(float(g["sym_dev_auroc"].mean()), 4),
                "one_sided_recall_nat_mean": round(float(g["one_sided_recall_pct"].mean()), 4),
                "split_tail_recall_nat_mean": round(float(g["split_tail_recall_pct"].mean()), 4),
                "split_tail_recall_low_mean": round(float(g["split_tail_recall_low_pct"].mean()), 4),
                "sym_dev_fpr_nat_mean": round(float(g["sym_dev_native_fpr_pct"].mean()), 4),
                "delta_auroc_sym_minus_1s": paired_stats((g["sym_dev_auroc"] - g["one_sided_auroc"]).to_numpy()),
                "delta_recall_split_minus_1s": paired_stats((g["split_tail_recall_pct"] - g["one_sided_recall_pct"]).to_numpy()),
            }
            if "mal_succ_median" in g.columns:
                entry["ref_median_mean"] = round(float(g["ref_median"].mean()), 4)
                entry["ben_median_mean"] = round(float(g["ben_median"].mean()), 4)
                entry["mal_succ_median_mean"] = round(float(g["mal_succ_median"].mean()), 4)
            if "sym_dev_recall_0.5pct" in g.columns:
                entry["one_sided_recall_0.5pct_mean"] = round(float(g["one_sided_recall_0.5pct"].mean()), 4)
                entry["sym_dev_recall_0.5pct_mean"] = round(float(g["sym_dev_recall_0.5pct"].mean()), 4)
                entry["one_sided_joint_0.5pct_mean"] = round(float(g["one_sided_joint_0.5pct"].mean()), 4)
                entry["sym_dev_joint_0.5pct_mean"] = round(float(g["sym_dev_joint_0.5pct"].mean()), 4)
            m4_tests[f"{trk}|{lrn}|{arm}|{meth}"] = entry

    stat_out = {
        "loaded_tracks": loaded_tracks,
        "master_csv_rows": int(len(master)),
        "identity_valid_rows": int(valid.sum()),
        "max_joint_identity_abs_error": max_err,
        "non_independence_note": "Paired seeds share underlying source records within each split; Wilcoxon p-values are descriptive/exploratory only (low power at n=3 or n=5).",
        "fpr_tie_audit": fpr_audit,
        "m2_paired_tests": m2_tests,
        "if32_minus_random_matched_0.5pct": if32_vs_rnd,
        "m4_paired_tests": m4_tests,
    }
    (OUT_DIR / "statistical_audit.json").write_text(json.dumps(stat_out, indent=2), encoding="utf-8")

    # 5. Dataset Provenance & Data Leakage Audit (BODMAS + EMBER2018 + EMBER2024)
    bod_npz = Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz"))
    bod_meta = Path(os.environ.get("BODMAS_META_PATH", REPO / "data/public/bodmas/bodmas_metadata.csv"))
    with np.load(bod_npz, allow_pickle=False) as z:
        X, y = z["X"], z["y"]
    meta = pd.read_csv(bod_meta)
    row_hashes = np.array([hashlib.blake2b(X[i].tobytes(), digest_size=8).digest() for i in range(len(X))])
    n_unique_vec = int(len(np.unique(row_hashes)))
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

    e18_audit = json.loads((OUT_DIR / "ember2018_split_audit.json").read_text(encoding="utf-8"))
    e24_audit = json.loads((OUT_DIR / "ember2024_split_audit.json").read_text(encoding="utf-8"))
    sp_checks["track5_ember2018"] = {
        "roles": list(e18_audit["role_counts"].keys()),
        "duplicates_within_roles": int(e18_audit["duplicate_feature_vec_within_fit"] + e18_audit["duplicate_feature_vec_within_final"]),
        "index_overlaps_across_roles": int(e18_audit["cross_role_index_overlaps_train"]),
        "identical_feature_vec_fit_vs_final": int(e18_audit["identical_feature_vec_fit_vs_final"]),
    }
    sp_checks["track6_ember2024"] = {
        "roles": list(e24_audit["role_counts"].keys()),
        "duplicates_within_roles": int(e24_audit["duplicate_feature_vec_within_fit"] + e24_audit["duplicate_feature_vec_within_final"]),
        "index_overlaps_across_roles": int(e24_audit["cross_role_sha256_overlaps"]),
        "identical_feature_vec_fit_vs_final": int(e24_audit["identical_feature_vec_fit_vs_final"]),
    }

    ds_audit = {
        "bodmas": {
            "bodmas_npz_sha256": sha256_stream(bod_npz),
            "bodmas_npz_bytes": int(bod_npz.stat().st_size),
            "bodmas_metadata_sha256": sha256_stream(bod_meta),
            "bodmas_metadata_bytes": int(bod_meta.stat().st_size),
            "shape": [int(X.shape[0]), int(X.shape[1])],
            "dtype": str(X.dtype),
            "n_benign": int((y == 0).sum()),
            "n_malware": int((y == 1).sum()),
            "n_families_non_null": int(meta["family"].nunique()),
            "unique_sha_count": int(meta["sha"].nunique()),
            "unique_feature_vectors": n_unique_vec,
            "duplicate_feature_vectors": int(len(X) - n_unique_vec),
            "non_finite_values": int((~np.isfinite(X)).sum()),
        },
        "ember2018": e18_audit,
        "ember2024": e24_audit,
        "split_disjointness_checks": sp_checks,
    }
    (OUT_DIR / "dataset_and_leakage_audit.json").write_text(json.dumps(ds_audit, indent=2), encoding="utf-8")
    print("=== PHASE 4 (3-DATASET) AUDITS DONE ===")
    print(f"Master CSV: {len(master)} rows across {len(loaded_tracks)} tracks, max_err={max_err:.2e}")
    print("FPR tie audit:", json.dumps(fpr_audit, indent=2))
    print("Split checks:", json.dumps(sp_checks, indent=2))


if __name__ == "__main__":
    main()
