"""Track 1: Zero-retrain M2 / M3 / M4 audit on archived BODMAS-50K LightGBM models (seeds 17, 29, 43)."""
from __future__ import annotations

import os

import gc
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_core import (
    ALERT_METHODS,
    MATCHED_FPRS,
    SCHEMA_V2,
    cliffs_delta_and_auc,
    compute_alert_scores,
    dist_summary,
    evaluate_method_operating_points,
    evaluate_two_sided,
    if32_scores_and_mask,
    spectral_scores_dense,
    strict_threshold,
    trigger_abs_shap_share,
)

REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
EXP3_DIR = Path(os.environ.get("EXP3_ARCHIVE_DIR", REPO / "archive/exp3_bodmas_adaptive"))
EXP2_DIR = Path(os.environ.get("EXP2_ARCHIVE_DIR", REPO / "archive/exp2_training_sanitization"))
OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
SCORE_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/per_sample_scores"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SCORE_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43)
ARMS = ("static_spread_10", "asr_only", "vmc_aware", "reduced_aware")
FILTER_ATTACKS = ("static_spread_10", "reduced_aware")
FILTERS = (
    "None",
    "Random_Control_5pct",
    "IF_Top32_SHAP",
    "Spectral_SHAP_All",
    "Spectral_SHAP_Top32",
    "Spectral_LeafIndex",
    "ActClust_SHAP_SmallCluster",
    "ActClust_SHAP_Top5pct",
    "ActClust_Leaf_SmallCluster",
    "ActClust_Leaf_Top5pct",
)
NUM_THREADS = 4
SHAP_BATCH = 1024


def apply_trigger(X: np.ndarray, trig_pairs) -> np.ndarray:
    out = X.copy()
    idx, val = zip(*trig_pairs)
    out[:, list(idx)] = np.asarray(val, dtype=np.float32)
    return out


def predict_p_and_shap(model: lgb.Booster, X: np.ndarray, batch_size: int = SHAP_BATCH):
    ps, phis = [], []
    for s in range(0, len(X), batch_size):
        b = X[s:s + batch_size]
        p = np.asarray(model.predict(b, num_threads=NUM_THREADS), dtype=np.float64)
        c = np.asarray(model.predict(b, pred_contrib=True, num_threads=NUM_THREADS), dtype=np.float32)[:, :-1]
        ps.append(p)
        phis.append(c)
    return np.concatenate(ps), np.vstack(phis)


def score_model(
    model_path: Path,
    behav_model: lgb.Booster,
    X_ref, X_cal, X_ben, X_mal_trig,
    trig_idx,
    eligible_mask: np.ndarray,
    pb_cache: dict,
):
    model = lgb.Booster(model_file=str(model_path))
    p_ref, phi_ref = predict_p_and_shap(model, X_ref)
    p_cal, phi_cal = predict_p_and_shap(model, X_cal)
    p_ben, phi_ben = predict_p_and_shap(model, X_ben)
    p_mal, phi_mal = predict_p_and_shap(model, X_mal_trig)
    del model
    gc.collect()

    scores, metas = compute_alert_scores(
        phi_ref, p_ref, pb_cache["ref"],
        phi_cal, p_cal, pb_cache["cal"],
        phi_ben, p_ben, pb_cache["ben"],
        phi_mal, p_mal, pb_cache["mal"],
        X_ref, X_cal, X_ben, X_mal_trig,
        schema=SCHEMA_V2,
    )
    trig_share_mal = trigger_abs_shap_share(phi_mal, trig_idx)
    trig_share_ben = trigger_abs_shap_share(phi_ben, trig_idx)
    success_mask = p_mal < 0.5
    # Keep mean |SHAP| on trusted ref for IF32 top-32 feature ranking
    top32_idx = np.argsort(-np.abs(phi_ref).mean(axis=0), kind="stable")[:32]
    del phi_ref, phi_cal, phi_ben, phi_mal
    gc.collect()

    return {
        "scores": scores,
        "metas": metas,
        "success_mask": success_mask,
        "eligible_mask": eligible_mask,
        "trig_share_mal": trig_share_mal,
        "trig_share_ben": trig_share_ben,
        "top32_idx": top32_idx,
    }


def main():
    t0 = time.perf_counter()
    print("=== TRACK 1 START (archived BODMAS-50K, zero retrain) ===", flush=True)
    sp = np.load(EXP3_DIR / "split_indices.npz", allow_pickle=False)
    fit_idx = sp["fit"]
    ref_idx = sp["reference"]
    cal_idx = sp["calibration"]
    final_idx = sp["final"]

    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    X_fit, y_fit = X_all[fit_idx].copy(), y_all[fit_idx].copy()
    X_ref = X_all[ref_idx].copy()
    X_cal = X_all[cal_idx].copy()
    X_final, y_final = X_all[final_idx].copy(), y_all[final_idx].copy()
    del X_all, y_all
    gc.collect()

    X_ben = X_final[y_final == 0].copy()
    X_mal = X_final[y_final == 1].copy()
    ben_fit_mask = y_fit == 0
    n_ben_fit = int(ben_fit_mask.sum())
    remove_budget = int(round(n_ben_fit * 0.05))
    behav_idx = SCHEMA_V2.views["behavioral"]

    m2_rows = []
    m3_shift_rows = []
    m3_poison_rows = []
    m4_rows = []
    paired_ss_rows = []

    for seed in SEEDS:
        print(f"\n--- Seed {seed} ---", flush=True)
        seed_exp3 = EXP3_DIR / f"seed_{seed}"
        seed_exp2 = EXP2_DIR / f"seed_{seed}"
        locked = json.loads((seed_exp3 / "LOCKED_ARMS.json").read_text(encoding="utf-8"))
        poison_local = np.load(seed_exp3 / "poison_local_indices.npy")
        # Map fit-row indices to benign-only positions
        ben_fit_positions = np.flatnonzero(ben_fit_mask)
        pos_map = {int(r): i for i, r in enumerate(ben_fit_positions)}
        poison_ben_pos = np.array([pos_map[int(r)] for r in poison_local if int(r) in pos_map], dtype=np.int64)
        is_poison_ben = np.zeros(n_ben_fit, dtype=bool)
        is_poison_ben[poison_ben_pos] = True

        clean_model = lgb.Booster(model_file=str(seed_exp3 / "clean.txt"))
        clean_mal_p = np.asarray(clean_model.predict(X_mal, num_threads=NUM_THREADS), dtype=np.float64)
        eligible_mask = clean_mal_p >= 0.5
        del clean_model
        gc.collect()

        behav_model = lgb.Booster(model_file=str(seed_exp3 / "view_behavioral.txt"))
        pb_ref = np.asarray(behav_model.predict(X_ref[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_cal = np.asarray(behav_model.predict(X_cal[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_ben = np.asarray(behav_model.predict(X_ben[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

        arm_cache = {}
        for arm in ARMS:
            fp = locked[arm]["fingerprint"]
            trig_pairs = [tuple(p) for p in locked[arm]["trigger"]]
            trig_idx = [int(j) for j, _ in trig_pairs]
            X_mal_trig = apply_trigger(X_mal, trig_pairs)
            pb_mal = np.asarray(behav_model.predict(X_mal_trig[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
            pb_cache = {"ref": pb_ref, "cal": pb_cal, "ben": pb_ben, "mal": pb_mal}

            model_path = seed_exp3 / "candidates" / fp / "model.txt"
            res_none = score_model(model_path, behav_model, X_ref, X_cal, X_ben, X_mal_trig, trig_idx, eligible_mask, pb_cache)
            arm_cache[arm] = {
                "succ_elig": eligible_mask & res_none["success_mask"],
                "reduced_mal": res_none["scores"]["mal"]["Reduced"],
                "reduced_cal": res_none["scores"]["cal"]["Reduced"],
                "reduced_ben": res_none["scores"]["ben"]["Reduced"],
                "vmc_mal": res_none["scores"]["mal"]["VMC"],
            }

            # Record M2 & M4 for unfiltered arm
            for meth in ALERT_METHODS:
                op_rows = evaluate_method_operating_points(
                    res_none["scores"]["cal"][meth],
                    res_none["scores"]["ben"][meth],
                    res_none["scores"]["mal"][meth],
                    eligible_mask,
                    res_none["success_mask"],
                )
                for r in op_rows:
                    r.update({"track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                              "seed": seed, "arm": arm, "filter": "None", "method": meth})
                    m2_rows.append(r)

                if meth in ("Reduced", "VMC", "BGS", "Full", "TADR"):
                    t2 = evaluate_two_sided(
                        res_none["scores"]["ref"][meth],
                        res_none["scores"]["cal"][meth],
                        res_none["scores"]["ben"][meth],
                        res_none["scores"]["mal"][meth],
                        eligible_mask,
                        res_none["success_mask"],
                    )
                    t2.update({"track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                               "seed": seed, "arm": arm, "filter": "None", "method": meth})
                    m4_rows.append(t2)

            # Save compact NPZ for arm=None
            np.savez_compressed(
                SCORE_DIR / f"t1_s{seed}_{arm}_None.npz",
                eligible=eligible_mask,
                success=res_none["success_mask"],
                p_mal=res_none["metas"]["mal"]["p"],
                p_ben=res_none["metas"]["ben"]["p"],
                red_cal=res_none["scores"]["cal"]["Reduced"],
                red_ben=res_none["scores"]["ben"]["Reduced"],
                red_mal=res_none["scores"]["mal"]["Reduced"],
                vmc_ben=res_none["scores"]["ben"]["VMC"],
                vmc_mal=res_none["scores"]["mal"]["VMC"],
                bgs_ben=res_none["scores"]["ben"]["BGS"],
                bgs_mal=res_none["scores"]["mal"]["BGS"],
                trig_share_mal=res_none["trig_share_mal"],
            )

            print(f"  [{arm}] None done (S={int((eligible_mask & res_none['success_mask']).sum())}/{int(eligible_mask.sum())})", flush=True)

            # Sanitization filters on static_spread_10 and reduced_aware
            if arm in FILTER_ATTACKS:
                # Reconstruct poisoned benign fit matrix once for M3 poison anomaly separation
                X_p_ben = X_fit[ben_fit_mask].copy()
                idx_t, val_t = zip(*trig_pairs)
                X_p_ben[np.ix_(poison_ben_pos, list(idx_t))] = np.asarray(val_t, dtype=np.float32)

                # Poison separation for IF32 (matches exp2 IF_Top32_SHAP)
                anom_if, mask_if = if32_scores_and_mask(X_p_ben, res_none["top32_idx"], remove_budget, seed=seed)
                cd_if = cliffs_delta_and_auc(anom_if[is_poison_ben & mask_if], anom_if[is_poison_ben & (~mask_if)])
                d_rem = dist_summary(anom_if[is_poison_ben & mask_if])
                d_ret = dist_summary(anom_if[is_poison_ben & (~mask_if)])
                d_cln = dist_summary(anom_if[(~is_poison_ben) & (~mask_if)])
                exp2_if_meta = json.loads((seed_exp2 / arm / "IF_Top32_SHAP.json").read_text(encoding="utf-8"))
                m3_poison_rows.append({
                    "track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                    "seed": seed, "arm": arm, "filter": "IF_Top32_SHAP",
                    "poisons_total": int(is_poison_ben.sum()),
                    "poisons_removed_recomputed": int((is_poison_ben & mask_if).sum()),
                    "poisons_removed_archived": int(exp2_if_meta["poisons_removed"]),
                    "rem_mean": d_rem["mean"], "rem_median": d_rem["median"], "rem_p90": d_rem["p90"],
                    "ret_mean": d_ret["mean"], "ret_median": d_ret["median"], "ret_p90": d_ret["p90"],
                    "clean_kept_median": d_cln["median"],
                    "auc_rem_gt_ret": cd_if["auc_rem_gt_ret"], "cliffs_delta": cd_if["cliffs_delta"],
                })

                # Also Spectral_SHAP_All poison separation
                pois_model = lgb.Booster(model_file=str(model_path))
                phi_p_ben_parts = []
                for s in range(0, len(X_p_ben), SHAP_BATCH):
                    c = np.asarray(pois_model.predict(X_p_ben[s:s + SHAP_BATCH], pred_contrib=True, num_threads=NUM_THREADS), dtype=np.float32)[:, :-1]
                    phi_p_ben_parts.append(c)
                del pois_model
                phi_p_ben = np.vstack(phi_p_ben_parts)
                del phi_p_ben_parts
                gc.collect()
                sp_scores = spectral_scores_dense(phi_p_ben, seed=seed)
                del phi_p_ben
                gc.collect()
                mask_sp = np.zeros(n_ben_fit, dtype=bool)
                mask_sp[np.argsort(-sp_scores, kind="stable")[:remove_budget]] = True
                # Top removed vs retained poisons (even if 0 removed, record distribution vs clean!)
                cd_sp = cliffs_delta_and_auc(sp_scores[is_poison_ben], sp_scores[~is_poison_ben])
                d_p = dist_summary(sp_scores[is_poison_ben])
                d_c = dist_summary(sp_scores[~is_poison_ben])
                exp2_sp_meta = json.loads((seed_exp2 / arm / "Spectral_SHAP_All.json").read_text(encoding="utf-8"))
                m3_poison_rows.append({
                    "track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                    "seed": seed, "arm": arm, "filter": "Spectral_SHAP_All",
                    "poisons_total": int(is_poison_ben.sum()),
                    "poisons_removed_recomputed": int((is_poison_ben & mask_sp).sum()),
                    "poisons_removed_archived": int(exp2_sp_meta["poisons_removed"]),
                    "rem_mean": d_p["mean"], "rem_median": d_p["median"], "rem_p90": d_p["p90"],
                    "ret_mean": d_c["mean"], "ret_median": d_c["median"], "ret_p90": d_c["p90"],
                    "clean_kept_median": d_c["median"],
                    "auc_rem_gt_ret": cd_sp["auc_rem_gt_ret"], "cliffs_delta": cd_sp["cliffs_delta"],
                    "note": "compares_all_poisons_vs_clean_benign_when_0_removed",
                })
                del X_p_ben
                gc.collect()

                none_succ = eligible_mask & res_none["success_mask"]

                for flt in FILTERS[1:]:
                    f_model_path = seed_exp2 / arm / f"{flt}.txt"
                    if not f_model_path.exists():
                        continue
                    res_f = score_model(f_model_path, behav_model, X_ref, X_cal, X_ben, X_mal_trig, trig_idx, eligible_mask, pb_cache)
                    for meth in ALERT_METHODS:
                        op_rows = evaluate_method_operating_points(
                            res_f["scores"]["cal"][meth],
                            res_f["scores"]["ben"][meth],
                            res_f["scores"]["mal"][meth],
                            eligible_mask,
                            res_f["success_mask"],
                        )
                        for r in op_rows:
                            r.update({"track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                                      "seed": seed, "arm": arm, "filter": flt, "method": meth})
                            m2_rows.append(r)

                    if flt in ("IF_Top32_SHAP", "Spectral_SHAP_All", "Random_Control_5pct"):
                        f_succ = eligible_mask & res_f["success_mask"]
                        common = none_succ & f_succ
                        for subset_name, m_none, m_flt in (("own", none_succ, f_succ), ("common", common, common)):
                            for feat_name, arr_n, arr_f in (
                                ("VMC", res_none["scores"]["mal"]["VMC"], res_f["scores"]["mal"]["VMC"]),
                                ("BGS", res_none["scores"]["mal"]["BGS"], res_f["scores"]["mal"]["BGS"]),
                                ("rank_VMC", res_none["scores"]["mal"]["rank_VMC"], res_f["scores"]["mal"]["rank_VMC"]),
                                ("rank_BGS", res_none["scores"]["mal"]["rank_BGS"], res_f["scores"]["mal"]["rank_BGS"]),
                                ("Reduced", res_none["scores"]["mal"]["Reduced"], res_f["scores"]["mal"]["Reduced"]),
                                ("eval_p", res_none["metas"]["mal"]["p"], res_f["metas"]["mal"]["p"]),
                                ("trig_abs_shap_share", res_none["trig_share_mal"], res_f["trig_share_mal"]),
                            ):
                                sn = dist_summary(arr_n[m_none])
                                sf = dist_summary(arr_f[m_flt])
                                m3_shift_rows.append({
                                    "track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                                    "seed": seed, "arm": arm, "filter": flt, "subset": subset_name, "feature": feat_name,
                                    "n_none": sn["n"], "n_flt": sf["n"],
                                    "none_mean": sn["mean"], "none_median": sn["median"], "none_p10": sn["p10"], "none_p90": sn["p90"],
                                    "flt_mean": sf["mean"], "flt_median": sf["median"], "flt_p10": sf["p10"], "flt_p90": sf["p90"],
                                    "delta_mean": (sf["mean"] - sn["mean"]) if (sn["mean"] is not None and sf["mean"] is not None) else None,
                                    "delta_median": (sf["median"] - sn["median"]) if (sn["median"] is not None and sf["median"] is not None) else None,
                                })
                        # Also record benign threshold & median/p99 shift for Reduced & VMC
                        for meth in ("VMC", "BGS", "Reduced"):
                            thr_n = strict_threshold(res_none["scores"]["cal"][meth], 0.01)
                            thr_f = strict_threshold(res_f["scores"]["cal"][meth], 0.01)
                            bn = dist_summary(res_none["scores"]["ben"][meth])
                            bf = dist_summary(res_f["scores"]["ben"][meth])
                            m3_shift_rows.append({
                                "track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM",
                                "seed": seed, "arm": arm, "filter": flt, "subset": "test_benign", "feature": f"{meth}_cal_thr_shift",
                                "n_none": bn["n"], "n_flt": bf["n"],
                                "none_mean": bn["mean"], "none_median": bn["median"], "none_p10": thr_n, "none_p90": bn["p90"],
                                "flt_mean": bf["mean"], "flt_median": bf["median"], "flt_p10": thr_f, "flt_p90": bf["p90"],
                                "delta_mean": bf["mean"] - bn["mean"],
                                "delta_median": thr_f - thr_n,
                            })
                        np.savez_compressed(
                            SCORE_DIR / f"t1_s{seed}_{arm}_{flt}.npz",
                            eligible=eligible_mask,
                            success=res_f["success_mask"],
                            p_mal=res_f["metas"]["mal"]["p"],
                            red_cal=res_f["scores"]["cal"]["Reduced"],
                            red_ben=res_f["scores"]["ben"]["Reduced"],
                            red_mal=res_f["scores"]["mal"]["Reduced"],
                            vmc_ben=res_f["scores"]["ben"]["VMC"],
                            vmc_mal=res_f["scores"]["mal"]["VMC"],
                            bgs_ben=res_f["scores"]["ben"]["BGS"],
                            bgs_mal=res_f["scores"]["mal"]["BGS"],
                            trig_share_mal=res_f["trig_share_mal"],
                        )
                    del res_f
                    gc.collect()
                print(f"  [{arm}] all 9 filters done", flush=True)

            del res_none
            gc.collect()

        # Paired shared-source check: asr_only vs vmc_aware (Proxy)
        a_info = arm_cache["asr_only"]
        p_info = arm_cache["vmc_aware"]
        inter = a_info["succ_elig"] & p_info["succ_elig"]
        thr_a = strict_threshold(a_info["reduced_cal"], 0.01)
        thr_p = strict_threshold(p_info["reduced_cal"], 0.01)
        n_a, n_p, n_i = int(a_info["succ_elig"].sum()), int(p_info["succ_elig"].sum()), int(inter.sum())
        ha_own = int((a_info["reduced_mal"][a_info["succ_elig"]] > thr_a).sum())
        hp_own = int((p_info["reduced_mal"][p_info["succ_elig"]] > thr_p).sum())
        ha_i = int((a_info["reduced_mal"][inter] > thr_a).sum())
        hp_i = int((p_info["reduced_mal"][inter] > thr_p).sum())
        paired_ss_rows.append({
            "track": "track1_archived_bodmas", "dataset": "BODMAS-50K", "learner": "LightGBM", "seed": seed,
            "n_asr_only_succ": n_a, "n_proxy_succ": n_p, "n_intersection": n_i,
            "kept_asr_only_pct": (100.0 * n_i / n_a) if n_a else None,
            "asr_only_recall_own_pct": (100.0 * ha_own / n_a) if n_a else None,
            "proxy_recall_own_pct": (100.0 * hp_own / n_p) if n_p else None,
            "asr_only_recall_I_pct": (100.0 * ha_i / n_i) if n_i else None,
            "proxy_recall_I_pct": (100.0 * hp_i / n_i) if n_i else None,
            "gap_own_pp": (100.0 * (ha_own / n_a - hp_own / n_p)) if (n_a and n_p) else None,
            "gap_I_pp": (100.0 * (ha_i - hp_i) / n_i) if n_i else None,
        })
        del behav_model
        gc.collect()

    df_m2 = pd.DataFrame(m2_rows)
    df_m2.to_csv(OUT_DIR / "track1_m2_matched_fpr.csv", index=False)

    # Build paired deltas vs None
    none_df = df_m2[df_m2["filter"] == "None"][["seed", "arm", "method", "op_mode", "asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"]].rename(
        columns={c: f"none_{c}" for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01")}
    )
    filt_df = df_m2[df_m2["filter"] != "None"].merge(none_df, on=["seed", "arm", "method", "op_mode"], how="inner")
    for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"):
        filt_df[f"delta_{c}"] = filt_df[c] - filt_df[f"none_{c}"]
    paired_sum = filt_df.groupby(["arm", "filter", "method", "op_mode"], as_index=False).agg(
        n_seeds=("seed", "count"),
        mean_delta_asr_pp=("delta_asr_pct", "mean"),
        mean_delta_h_over_e_pp=("delta_h_over_e_pct", "mean"),
        mean_delta_joint_pp=("delta_joint_miss_pct", "mean"),
        sd_delta_joint_pp=("delta_joint_miss_pct", "std"),
        n_joint_inc=("delta_joint_miss_pct", lambda s: int((s > 0).sum())),
        n_joint_dec=("delta_joint_miss_pct", lambda s: int((s < 0).sum())),
        mean_none_joint_pct=("none_joint_miss_pct", "mean"),
        mean_flt_joint_pct=("joint_miss_pct", "mean"),
        mean_none_fpr_pct=("none_test_fpr_pct", "mean"),
        mean_flt_fpr_pct=("test_fpr_pct", "mean"),
        mean_none_pauc01=("none_pauroc_0.01", "mean"),
        mean_flt_pauc01=("pauroc_0.01", "mean"),
        mean_delta_pauc01=("delta_pauroc_0.01", "mean"),
        mean_none_pauc001=("none_pauroc_0.001", "mean"),
        mean_flt_pauc001=("pauroc_0.001", "mean"),
    )
    paired_sum.to_csv(OUT_DIR / "track1_m2_paired_deltas.csv", index=False)
    pd.DataFrame(m3_shift_rows).to_csv(OUT_DIR / "track1_m3_mechanism_shifts.csv", index=False)
    pd.DataFrame(m3_poison_rows).to_csv(OUT_DIR / "track1_m3_poison_separation.csv", index=False)
    pd.DataFrame(m4_rows).to_csv(OUT_DIR / "track1_m4_twosided_results.csv", index=False)
    pd.DataFrame(paired_ss_rows).to_csv(OUT_DIR / "track1_paired_shared_source.csv", index=False)

    elapsed = time.perf_counter() - t0
    print(f"\n=== TRACK 1 DONE in {elapsed:.1f}s ===", flush=True)
    print("\n[Quick Preview] IF_Top32_SHAP on static_spread_10 (M2 native vs matched FPR):")
    print(paired_sum[(paired_sum["arm"] == "static_spread_10") & (paired_sum["filter"] == "IF_Top32_SHAP") & (paired_sum["method"].isin(["Reduced", "VMC", "BGS", "TADR"]))][
        ["method", "op_mode", "mean_delta_asr_pp", "mean_delta_h_over_e_pp", "mean_delta_joint_pp", "n_joint_inc", "n_joint_dec", "mean_delta_pauc01"]
    ].to_string(index=False))
    print("\n[Quick Preview] M4 1-sided vs 2-sided (Reduced, mean across 3 seeds):")
    df_m4 = pd.DataFrame(m4_rows)
    print(df_m4[df_m4["method"] == "Reduced"].groupby("arm")[
        ["one_sided_auroc", "sym_dev_auroc", "one_sided_recall_pct", "split_tail_recall_pct", "split_tail_fpr_pct", "one_sided_joint_0.5pct", "sym_dev_joint_0.5pct"]
    ].mean().round(3).to_string())


if __name__ == "__main__":
    main()
