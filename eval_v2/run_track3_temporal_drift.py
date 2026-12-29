"""Track 3: Chronological Temporal-Drift Split on BODMAS (train <= 2019-12-31, final >= 2020-01-01)."""
from __future__ import annotations

import os

import gc
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
for _src_cand in (REPO / "src", REPO / "research" / "src"):
    if _src_cand.is_dir() and str(_src_cand) not in sys.path:
        sys.path.insert(0, str(_src_cand))

from eval_core import (
    ALERT_METHODS,
    SCHEMA_V2,
    cliffs_delta_and_auc,
    compute_alert_scores,
    evaluate_method_operating_points,
    evaluate_two_sided,
    if32_scores_and_mask,
    spectral_scores_dense,
    trigger_abs_shap_share,
)
from run_track2_family_disjoint import (
    apply_trigger,
    canonical,
    pred_lgb_p_shap,
    run_search_for_arm,
    train_lgb,
)
from xsentinel.attacks.selectors import select_primary
from xsentinel.revision.training_filters import random_removal_control

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
MODEL_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track3_temporal_drift"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43, 59, 71)
SPLIT_SEED = 20261228
T_CUT = "2020-01-01T00:00:00Z"
POISON_BENIGN_FRAC = 0.04
FILTER_BUDGET_FRAC = 0.05
NUM_THREADS = 4


def build_temporal_split():
    sp_path = MODEL_DIR / "temporal_split.npz"
    audit_path = OUT_DIR / "bodmas_temporal_split_audit.json"
    meta = pd.read_csv(Path(os.environ.get("BODMAS_META_PATH", REPO / "data/public/bodmas/bodmas_metadata.csv")))
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        y_all = z["y"].astype(np.int32)
    ts = pd.to_datetime(meta["timestamp"], utc=True, errors="coerce")
    cutoff = pd.Timestamp(T_CUT)

    if sp_path.exists() and audit_path.exists():
        sp = np.load(sp_path, allow_pickle=False)
        return {k: sp[k] for k in sp.files}, json.loads(audit_path.read_text(encoding="utf-8"))

    rng = np.random.default_rng(SPLIT_SEED)
    valid = ts.notna().to_numpy()
    past_b = np.flatnonzero(valid & (ts < cutoff).to_numpy() & (y_all == 0))
    past_m = np.flatnonzero(valid & (ts < cutoff).to_numpy() & (y_all == 1))
    fut_b = np.flatnonzero(valid & (ts >= cutoff).to_numpy() & (y_all == 0))
    fut_m = np.flatnonzero(valid & (ts >= cutoff).to_numpy() & (y_all == 1))
    rng.shuffle(past_b); rng.shuffle(past_m); rng.shuffle(fut_b); rng.shuffle(fut_m)

    # Past available: ~27,226 benign, 15,823 malware -> fit 10k+10k, sel 2k+2k, srch 2k+2k, ref 500, cal 2k
    # Future available: ~45,814 benign, ~41,470 malware -> final 10k+10k
    roles = {
        "fit": np.concatenate([past_b[0:10000], past_m[0:10000]]),
        "selection": np.concatenate([past_b[10000:12000], past_m[10000:12000]]),
        "search": np.concatenate([past_b[12000:14000], past_m[12000:14000]]),
        "reference": past_b[14000:14500],
        "calibration": past_b[14500:16500],
        "final": np.concatenate([fut_b[0:10000], fut_m[0:10000]]),
    }
    train_all = np.concatenate([roles["fit"], roles["selection"], roles["search"], roles["reference"], roles["calibration"]])
    max_train_ts = ts.iloc[train_all].max()
    min_final_ts = ts.iloc[roles["final"]].min()
    assert max_train_ts < min_final_ts, f"Temporal leakage: {max_train_ts} >= {min_final_ts}"

    audit = {
        "cutoff_utc": T_CUT,
        "max_train_ts_utc": str(max_train_ts),
        "min_final_ts_utc": str(min_final_ts),
        "max_final_ts_utc": str(ts.iloc[roles["final"]].max()),
        "role_counts": {k: {"n": int(len(v)), "benign": int((y_all[v] == 0).sum()), "malware": int((y_all[v] == 1).sum())} for k, v in roles.items()},
        "temporal_gap_strict": True,
    }
    np.savez_compressed(sp_path, **roles)
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return roles, audit


def main():
    t0 = time.perf_counter()
    print("=== TRACK 3 START (BODMAS Temporal Drift: <2020 -> >=2020, LightGBM 5 seeds) ===", flush=True)
    roles, audit = build_temporal_split()
    print(f"Temporal split verified: max_train={audit['max_train_ts_utc']} < min_final={audit['min_final_ts_utc']}", flush=True)

    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    X_fit, y_fit = X_all[roles["fit"]].copy(), y_all[roles["fit"]].copy()
    X_sel, y_sel = X_all[roles["selection"]].copy(), y_all[roles["selection"]].copy()
    X_srch, y_srch = X_all[roles["search"]].copy(), y_all[roles["search"]].copy()
    X_ref = X_all[roles["reference"]].copy()
    X_cal = X_all[roles["calibration"]].copy()
    X_fin, y_fin = X_all[roles["final"]].copy(), y_all[roles["final"]].copy()
    del X_all, y_all
    gc.collect()

    X_srch_ben, X_srch_mal = X_srch[y_srch == 0].copy(), X_srch[y_srch == 1].copy()
    X_ben, X_mal = X_fin[y_fin == 0].copy(), X_fin[y_fin == 1].copy()
    ben_fit_mask = y_fit == 0
    ben_fit_pos = np.flatnonzero(ben_fit_mask)
    n_ben_fit = len(ben_fit_pos)
    n_poison = int(round(n_ben_fit * POISON_BENIGN_FRAC))
    remove_budget = int(round(n_ben_fit * FILTER_BUDGET_FRAC))
    behav_idx = SCHEMA_V2.views["behavioral"]
    catalogue = {j: np.unique(X_sel[:, j])[:20] for j in range(SCHEMA_V2.dim) if len(np.unique(X_sel[:, j])) >= 2}

    m2_rows, m4_rows, m3_rows = [], [], []
    for seed in SEEDS:
        ckpt = MODEL_DIR / f"done_seed{seed}.json"
        if ckpt.exists():
            d = json.loads(ckpt.read_text(encoding="utf-8"))
            m2_rows.extend(d["m2"]); m4_rows.extend(d["m4"]); m3_rows.extend(d["m3"])
            print(f"  [SKIP] temporal seed={seed}", flush=True)
            continue
        ts0 = time.perf_counter()
        s_m2, s_m4, s_m3 = [], [], []
        poison_local = np.random.default_rng(seed).choice(ben_fit_pos, n_poison, replace=False)
        pos_map = {int(r): i for i, r in enumerate(ben_fit_pos)}
        poison_ben_pos = np.array([pos_map[int(r)] for r in poison_local], dtype=np.int64)
        is_poison_ben = np.zeros(n_ben_fit, dtype=bool)
        is_poison_ben[poison_ben_pos] = True

        clean_m = train_lgb(X_fit, y_fit, seed, rounds=500)
        beh_m = train_lgb(X_fit, y_fit, seed, rounds=150, view_indices=behav_idx)
        clean_srch_elig = np.asarray(clean_m.predict(X_srch_mal, num_threads=NUM_THREADS), dtype=np.float64) >= 0.5
        clean_fin_mal_p = np.asarray(clean_m.predict(X_mal, num_threads=NUM_THREADS), dtype=np.float64)
        eligible_mask = clean_fin_mal_p >= 0.5
        _, phi_sel = pred_lgb_p_shap(clean_m, X_sel[:2000])
        gc.collect()

        pb_ref = np.asarray(beh_m.predict(X_ref[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_cal = np.asarray(beh_m.predict(X_cal[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_ben = np.asarray(beh_m.predict(X_ben[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

        static_trig, _ = select_primary(
            clean_m, X_sel[:2000], schema=SCHEMA_V2,
            family="spread_structural", profile="feature_restricted",
            geometry={"structural": 10}, selector="legacy_rare", phi=phi_sel,
        )
        static_trig = canonical(zip(static_trig.indices, static_trig.values))
        del phi_sel, clean_m
        gc.collect()

        proxy_trig = run_search_for_arm("vmc_aware", static_trig, catalogue, X_fit, y_fit, poison_local, X_srch_ben, X_srch_mal, clean_srch_elig, seed, "LightGBM")
        oracle_trig = run_search_for_arm("reduced_aware", static_trig, catalogue, X_fit, y_fit, poison_local, X_srch_ben, X_srch_mal, clean_srch_elig, seed, "LightGBM")

        for arm, trig_pairs in (("static_spread_10", static_trig), ("vmc_aware", proxy_trig), ("reduced_aware", oracle_trig)):
            idx_t, val_t = zip(*trig_pairs)
            X_p = X_fit.copy()
            X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
            X_p_ben = X_p[ben_fit_mask].copy()
            X_mal_trig = apply_trigger(X_mal, trig_pairs)
            pb_mal = np.asarray(beh_m.predict(X_mal_trig[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

            def _fe(X_tr, y_tr):
                m = train_lgb(X_tr, y_tr, seed, rounds=500)
                pr, phr = pred_lgb_p_shap(m, X_ref)
                pc, phc = pred_lgb_p_shap(m, X_cal)
                pb, phb = pred_lgb_p_shap(m, X_ben)
                pm, phm = pred_lgb_p_shap(m, X_mal_trig)
                sc, _ = compute_alert_scores(phr, pr, pb_ref, phc, pc, pb_cal, phb, pb, pb_ben, phm, pm, pb_mal, X_ref, X_cal, X_ben, X_mal_trig, schema=SCHEMA_V2)
                top32 = np.argsort(-np.abs(phr).mean(axis=0), kind="stable")[:32]
                tsh = trigger_abs_shap_share(phm, [int(j) for j in idx_t])
                pm_clean = np.asarray(m.predict(X_mal, num_threads=NUM_THREADS), dtype=np.float64)
                acc = float((np.r_[pb < 0.5, pm_clean >= 0.5]).mean()) * 100.0
                del phr, phc, phb, phm
                gc.collect()
                return m, {"scores": sc, "success": pm < 0.5, "top32": top32, "tshare": tsh, "p_mal": pm, "acc": acc}

            m_n, rn = _fe(X_p, y_fit)
            for meth in ALERT_METHODS:
                for r in evaluate_method_operating_points(rn["scores"]["cal"][meth], rn["scores"]["ben"][meth], rn["scores"]["mal"][meth], eligible_mask, rn["success"]):
                    r.update({"track": "track3_temporal", "dataset": "BODMAS_temporal", "learner": "LightGBM", "seed": seed, "arm": arm, "filter": "None", "method": meth, "clean_acc_after_pct": rn["acc"]})
                    s_m2.append(r)
                if meth in ("Reduced", "VMC", "BGS"):
                    t2 = evaluate_two_sided(rn["scores"]["ref"][meth], rn["scores"]["cal"][meth], rn["scores"]["ben"][meth], rn["scores"]["mal"][meth], eligible_mask, rn["success"])
                    t2.update({"track": "track3_temporal", "dataset": "BODMAS_temporal", "learner": "LightGBM", "seed": seed, "arm": arm, "filter": "None", "method": meth})
                    s_m4.append(t2)

            if arm in ("static_spread_10", "reduced_aware"):
                rnd_idx = random_removal_control(np.arange(n_ben_fit), remove_budget)
                rnd_m = np.zeros(n_ben_fit, dtype=bool); rnd_m[rnd_idx] = True
                if_anom, if_m = if32_scores_and_mask(X_p_ben, rn["top32"], remove_budget, seed=seed)
                _, phi_pben = pred_lgb_p_shap(m_n, X_p_ben, batch_size=1024)
                sp_s = spectral_scores_dense(phi_pben, seed=seed)
                sp_m = np.zeros(n_ben_fit, dtype=bool); sp_m[np.argsort(-sp_s, kind="stable")[:remove_budget]] = True
                del phi_pben, m_n
                gc.collect()
                for flt_name, fm, av in (("Random", rnd_m, None), ("IF32", if_m, if_anom), ("Spec-S", sp_m, sp_s)):
                    keep = np.ones(len(X_p), dtype=bool); keep[ben_fit_pos[fm]] = False
                    mf, rf = _fe(X_p[keep], y_fit[keep])
                    del mf
                    gc.collect()
                    for meth in ALERT_METHODS:
                        for r in evaluate_method_operating_points(rf["scores"]["cal"][meth], rf["scores"]["ben"][meth], rf["scores"]["mal"][meth], eligible_mask, rf["success"]):
                            r.update({"track": "track3_temporal", "dataset": "BODMAS_temporal", "learner": "LightGBM", "seed": seed, "arm": arm, "filter": flt_name, "method": meth, "poisons_removed": int((is_poison_ben & fm).sum()), "clean_acc_after_pct": rf["acc"]})
                            s_m2.append(r)
                    if av is not None:
                        cd = cliffs_delta_and_auc(av[is_poison_ben & fm], av[is_poison_ben & (~fm)])
                        cd_all = cliffs_delta_and_auc(av[is_poison_ben], av[~is_poison_ben])
                        s_m3.append({
                            "seed": seed, "arm": arm, "filter": flt_name,
                            "poisons_removed": int((is_poison_ben & fm).sum()),
                            "auc_rem_gt_ret": cd["auc_rem_gt_ret"], "cliffs_delta": cd["cliffs_delta"],
                            "auc_poison_vs_clean": cd_all["auc_rem_gt_ret"], "cliffs_delta_all_poisons_vs_clean": cd_all["cliffs_delta"],
                        })
                    del rf
                    gc.collect()
            else:
                del m_n
                gc.collect()
            del X_p, X_p_ben, X_mal_trig, rn
            gc.collect()

        del beh_m
        gc.collect()
        ckpt.write_text(json.dumps({"m2": s_m2, "m4": s_m4, "m3": s_m3}), encoding="utf-8")
        m2_rows.extend(s_m2); m4_rows.extend(s_m4); m3_rows.extend(s_m3)
        print(f"  [temporal s{seed}] DONE in {time.perf_counter()-ts0:.1f}s", flush=True)

    df_m2 = pd.DataFrame(m2_rows)
    df_m2.to_csv(OUT_DIR / "track3_temporal_m2.csv", index=False)
    none_df = df_m2[df_m2["filter"] == "None"][["seed", "arm", "method", "op_mode", "asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"]].rename(
        columns={c: f"none_{c}" for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01")}
    )
    filt_df = df_m2[df_m2["filter"] != "None"].merge(none_df, on=["seed", "arm", "method", "op_mode"], how="inner")
    for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"):
        filt_df[f"delta_{c}"] = filt_df[c] - filt_df[f"none_{c}"]
    ps3 = filt_df.groupby(["arm", "filter", "method", "op_mode"], as_index=False).agg(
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
    )
    ps3.to_csv(OUT_DIR / "track3_temporal_m2_paired_deltas.csv", index=False)
    pd.DataFrame(m4_rows).to_csv(OUT_DIR / "track3_temporal_m4.csv", index=False)
    pd.DataFrame(m3_rows).to_csv(OUT_DIR / "track3_temporal_m3_poison.csv", index=False)
    print(f"\n=== TRACK 3 DONE in {time.perf_counter()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
