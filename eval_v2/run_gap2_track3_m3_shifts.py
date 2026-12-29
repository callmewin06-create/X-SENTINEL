"""Gap 2: Collect missing Track 3 (Temporal Drift <2020 -> >=2020) M3 mechanism shifts across 5 seeds."""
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
    SCHEMA_V2,
    compute_alert_scores,
    dist_summary,
    if32_scores_and_mask,
    spectral_scores_dense,
    strict_threshold,
    trigger_abs_shap_share,
)
from run_track2_family_disjoint import apply_trigger, canonical, pred_lgb_p_shap, train_lgb
from xsentinel.attacks.selectors import select_primary
from xsentinel.revision.training_filters import random_removal_control

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
MODEL_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track3_temporal_drift"
SEEDS = (17, 29, 43, 59, 71)
POISON_BENIGN_FRAC = 0.04
FILTER_BUDGET_FRAC = 0.05
NUM_THREADS = 4


def main():
    t0 = time.perf_counter()
    print("=== GAP 2 START: Track 3 M3 mechanism shifts (static_spread_10, 5 seeds) ===", flush=True)
    sp = np.load(MODEL_DIR / "temporal_split.npz", allow_pickle=False)
    roles = {k: sp[k] for k in sp.files}
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    X_fit, y_fit = X_all[roles["fit"]].copy(), y_all[roles["fit"]].copy()
    X_sel, y_sel = X_all[roles["selection"]].copy(), y_all[roles["selection"]].copy()
    X_ref = X_all[roles["reference"]].copy()
    X_cal = X_all[roles["calibration"]].copy()
    X_fin, y_fin = X_all[roles["final"]].copy(), y_all[roles["final"]].copy()
    del X_all, y_all
    gc.collect()

    X_ben, X_mal = X_fin[y_fin == 0].copy(), X_fin[y_fin == 1].copy()
    ben_fit_mask = y_fit == 0
    ben_fit_pos = np.flatnonzero(ben_fit_mask)
    n_ben_fit = len(ben_fit_pos)
    n_poison = int(round(n_ben_fit * POISON_BENIGN_FRAC))
    remove_budget = int(round(n_ben_fit * FILTER_BUDGET_FRAC))
    behav_idx = SCHEMA_V2.views["behavioral"]

    rows = []
    for seed in SEEDS:
        ts = time.perf_counter()
        poison_local = np.random.default_rng(seed).choice(ben_fit_pos, n_poison, replace=False)

        clean_m = train_lgb(X_fit, y_fit, seed, rounds=500)
        beh_m = train_lgb(X_fit, y_fit, seed, rounds=150, view_indices=behav_idx)
        clean_fin_mal_p = np.asarray(clean_m.predict(X_mal, num_threads=NUM_THREADS), dtype=np.float64)
        eligible_mask = clean_fin_mal_p >= 0.5
        _, phi_sel = pred_lgb_p_shap(clean_m, X_sel[:2000])
        static_trig, _ = select_primary(
            clean_m, X_sel[:2000], schema=SCHEMA_V2,
            family="spread_structural", profile="feature_restricted",
            geometry={"structural": 10}, selector="legacy_rare", phi=phi_sel,
        )
        static_trig = canonical(zip(static_trig.indices, static_trig.values))
        del clean_m, phi_sel
        gc.collect()

        pb_ref = np.asarray(beh_m.predict(X_ref[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_cal = np.asarray(beh_m.predict(X_cal[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_ben = np.asarray(beh_m.predict(X_ben[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

        idx_t, val_t = zip(*static_trig)
        X_p = X_fit.copy()
        X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
        X_p_ben = X_p[ben_fit_mask].copy()
        X_mal_trig = apply_trigger(X_mal, static_trig)
        pb_mal = np.asarray(beh_m.predict(X_mal_trig[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

        def _fe(X_tr, y_tr):
            m = train_lgb(X_tr, y_tr, seed, rounds=500)
            pr, phr = pred_lgb_p_shap(m, X_ref)
            pc, phc = pred_lgb_p_shap(m, X_cal)
            pb, phb = pred_lgb_p_shap(m, X_ben)
            pm, phm = pred_lgb_p_shap(m, X_mal_trig)
            sc, metas = compute_alert_scores(phr, pr, pb_ref, phc, pc, pb_cal, phb, pb, pb_ben, phm, pm, pb_mal, X_ref, X_cal, X_ben, X_mal_trig, schema=SCHEMA_V2)
            top32 = np.argsort(-np.abs(phr).mean(axis=0), kind="stable")[:32]
            tsh = trigger_abs_shap_share(phm, [int(j) for j in idx_t])
            del phr, phc, phb, phm
            gc.collect()
            return m, {"scores": sc, "metas": metas, "success": pm < 0.5, "top32": top32, "tshare": tsh}

        m_n, rn = _fe(X_p, y_fit)
        rnd_idx = random_removal_control(np.arange(n_ben_fit), remove_budget)
        rnd_m = np.zeros(n_ben_fit, dtype=bool); rnd_m[rnd_idx] = True
        _, if_m = if32_scores_and_mask(X_p_ben, rn["top32"], remove_budget, seed=seed)
        _, phi_pben = pred_lgb_p_shap(m_n, X_p_ben, batch_size=1024)
        sp_s = spectral_scores_dense(phi_pben, seed=seed)
        sp_m = np.zeros(n_ben_fit, dtype=bool); sp_m[np.argsort(-sp_s, kind="stable")[:remove_budget]] = True
        del phi_pben, m_n
        gc.collect()

        none_succ = eligible_mask & rn["success"]
        for flt_name, fm in (("Random", rnd_m), ("IF32", if_m), ("Spec-S", sp_m)):
            keep = np.ones(len(X_p), dtype=bool); keep[ben_fit_pos[fm]] = False
            mf, rf = _fe(X_p[keep], y_fit[keep])
            del mf
            gc.collect()
            f_succ = eligible_mask & rf["success"]
            common = none_succ & f_succ
            for subset_name, mn, mf_m in (("own", none_succ, f_succ), ("common", common, common)):
                for feat_name, an, af in (
                    ("VMC", rn["scores"]["mal"]["VMC"], rf["scores"]["mal"]["VMC"]),
                    ("BGS", rn["scores"]["mal"]["BGS"], rf["scores"]["mal"]["BGS"]),
                    ("rank_VMC", rn["scores"]["mal"]["rank_VMC"], rf["scores"]["mal"]["rank_VMC"]),
                    ("rank_BGS", rn["scores"]["mal"]["rank_BGS"], rf["scores"]["mal"]["rank_BGS"]),
                    ("Reduced", rn["scores"]["mal"]["Reduced"], rf["scores"]["mal"]["Reduced"]),
                    ("eval_p", rn["metas"]["mal"]["p"], rf["metas"]["mal"]["p"]),
                    ("trig_abs_shap_share", rn["tshare"], rf["tshare"]),
                ):
                    sn, sf = dist_summary(an[mn]), dist_summary(af[mf_m])
                    rows.append({
                        "track": "track3_temporal", "dataset": "BODMAS_temporal", "learner": "LightGBM",
                        "seed": seed, "arm": "static_spread_10", "filter": flt_name,
                        "subset": subset_name, "feature": feat_name,
                        "n_none": sn["n"], "n_flt": sf["n"],
                        "none_mean": sn["mean"], "none_median": sn["median"],
                        "flt_mean": sf["mean"], "flt_median": sf["median"],
                        "delta_mean": (sf["mean"] - sn["mean"]) if (sn["mean"] is not None and sf["mean"] is not None) else None,
                        "delta_median": (sf["median"] - sn["median"]) if (sn["median"] is not None and sf["median"] is not None) else None,
                    })
            for meth in ("VMC", "BGS", "Reduced"):
                tn = strict_threshold(rn["scores"]["cal"][meth], 0.01)
                tf = strict_threshold(rf["scores"]["cal"][meth], 0.01)
                bn, bf = dist_summary(rn["scores"]["ben"][meth]), dist_summary(rf["scores"]["ben"][meth])
                rows.append({
                    "track": "track3_temporal", "dataset": "BODMAS_temporal", "learner": "LightGBM",
                    "seed": seed, "arm": "static_spread_10", "filter": flt_name,
                    "subset": "test_benign", "feature": f"{meth}_cal_thr_shift",
                    "n_none": bn["n"], "n_flt": bf["n"],
                    "none_mean": bn["mean"], "none_median": tn,
                    "flt_mean": bf["mean"], "flt_median": tf,
                    "delta_mean": bf["mean"] - bn["mean"], "delta_median": tf - tn,
                })
            del rf
            gc.collect()
        del beh_m, X_p, X_p_ben, X_mal_trig, rn
        gc.collect()
        print(f"  [gap2 s{seed}] done in {time.perf_counter()-ts:.1f}s", flush=True)

    df = pd.DataFrame(rows)
    out_csv = OUT_DIR / "track3_temporal_m3_mechanism_shifts.csv"
    df.to_csv(out_csv, index=False)
    print(f"=== GAP 2 DONE in {time.perf_counter()-t0:.1f}s ===")
    print(df[(df["filter"] == "IF32") & (df["subset"] == "common")].groupby("feature")[["none_mean", "flt_mean", "delta_mean"]].mean().round(4).to_string())


if __name__ == "__main__":
    main()
