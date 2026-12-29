"""Gap 1: Recompute Track 1 IF_Top32_SHAP using clean.txt top-32 (exact exp2 parity) vs poisoned top-32 ablation."""
from __future__ import annotations

import os

import gc
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_core import cliffs_delta_and_auc, dist_summary, if32_scores_and_mask

REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
EXP3_DIR = Path(os.environ.get("EXP3_ARCHIVE_DIR", REPO / "archive/exp3_bodmas_adaptive"))
EXP2_DIR = Path(os.environ.get("EXP2_ARCHIVE_DIR", REPO / "archive/exp2_training_sanitization"))
OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43)
ARMS = ("static_spread_10", "reduced_aware")
NUM_THREADS = 4


def top32_from_model(model_path: Path, X_ref: np.ndarray) -> np.ndarray:
    m = lgb.Booster(model_file=str(model_path))
    phi = np.asarray(m.predict(X_ref, pred_contrib=True, num_threads=NUM_THREADS), dtype=np.float32)[:, :-1]
    del m
    return np.argsort(-np.abs(phi).mean(axis=0), kind="stable")[:32]


def main():
    sp = np.load(EXP3_DIR / "split_indices.npz", allow_pickle=False)
    fit_idx = sp["fit"]
    ref_idx = sp["reference"]
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    X_fit, y_fit = X_all[fit_idx].copy(), y_all[fit_idx].copy()
    X_ref = X_all[ref_idx].copy()
    del X_all, y_all
    gc.collect()

    ben_mask = y_fit == 0
    ben_pos = np.flatnonzero(ben_mask)
    pos_map = {int(r): i for i, r in enumerate(ben_pos)}
    n_ben = len(ben_pos)
    budget = int(round(n_ben * 0.05))  # 1,250

    rows = []
    for seed in SEEDS:
        s3 = EXP3_DIR / f"seed_{seed}"
        s2 = EXP2_DIR / f"seed_{seed}"
        locked = json.loads((s3 / "LOCKED_ARMS.json").read_text(encoding="utf-8"))
        poison_local = np.load(s3 / "poison_local_indices.npy")
        p_ben_pos = np.array([pos_map[int(r)] for r in poison_local if int(r) in pos_map], dtype=np.int64)
        is_poison = np.zeros(n_ben, dtype=bool)
        is_poison[p_ben_pos] = True

        # Clean-model top-32 (exact exp2 parity)
        top32_clean = top32_from_model(s3 / "clean.txt", X_ref)

        for arm in ARMS:
            fp = locked[arm]["fingerprint"]
            trig_pairs = [tuple(p) for p in locked[arm]["trigger"]]
            idx_t, val_t = zip(*trig_pairs)
            X_p_ben = X_fit[ben_mask].copy()
            X_p_ben[np.ix_(p_ben_pos, list(idx_t))] = np.asarray(val_t, dtype=np.float32)

            top32_pois = top32_from_model(s3 / "candidates" / fp / "model.txt", X_ref)
            archived_meta = json.loads((s2 / arm / "IF_Top32_SHAP.json").read_text(encoding="utf-8"))
            arch_rem = int(archived_meta["poisons_removed"])

            for source_label, t32 in (("clean_model_ref", top32_clean), ("poisoned_model_ref", top32_pois)):
                anom, mask = if32_scores_and_mask(X_p_ben, t32, budget, seed=seed)
                n_rem = int((is_poison & mask).sum())
                d_rem = dist_summary(anom[is_poison & mask])
                d_ret = dist_summary(anom[is_poison & (~mask)])
                d_cln = dist_summary(anom[(~is_poison) & (~mask)])
                cd_rr = cliffs_delta_and_auc(anom[is_poison & mask], anom[is_poison & (~mask)])
                cd_pc = cliffs_delta_and_auc(anom[is_poison], anom[~is_poison])
                rows.append({
                    "seed": seed,
                    "arm": arm,
                    "top32_source": source_label,
                    "poisons_total": int(is_poison.sum()),
                    "poisons_removed": n_rem,
                    "poisons_removed_archived_exp2": arch_rem,
                    "delta_vs_archived": n_rem - arch_rem,
                    "rem_median": d_rem["median"],
                    "ret_median": d_ret["median"],
                    "clean_kept_median": d_cln["median"],
                    "auc_rem_gt_ret": cd_rr["auc_rem_gt_ret"],
                    "cliffs_delta_rem_vs_ret": cd_rr["cliffs_delta"],
                    "auc_poison_vs_clean": cd_pc["auc_rem_gt_ret"],
                    "cliffs_delta_poison_vs_clean": cd_pc["cliffs_delta"],
                    "overlap_with_clean_top32": int(len(set(t32.tolist()) & set(top32_clean.tolist()))),
                })
            del X_p_ben
            gc.collect()

    df = pd.DataFrame(rows)
    out_csv = OUT_DIR / "track1_m3_poison_clean_parity.csv"
    df.to_csv(out_csv, index=False)
    print("=== GAP 1 DONE: track1_m3_poison_clean_parity.csv ===")
    print(df[["seed", "arm", "top32_source", "poisons_removed", "poisons_removed_archived_exp2", "auc_poison_vs_clean", "cliffs_delta_poison_vs_clean", "overlap_with_clean_top32"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
