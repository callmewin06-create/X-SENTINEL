"""Tracks 5 & 6: EMBER2018 (v2, 2381d) and EMBER2024 (v3 PE, 2568d) — M2/M3/M4 + HGB cross-learner.

Strictly uses pre-materialized, read-only-derived NPZ splits under $XSENTINEL_WORK_DIR/data/.
Never modifies raw read-only source dataset directories. Uses deterministic LightGBM (fit=50k, 300 rounds, lr=0.05, 64 leaves, 5 seeds)
training/retraining from scratch (final eval 5k+5k = 10k balanced).
"""
from __future__ import annotations

import os

import argparse
import gc
import hashlib
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from scipy import sparse
from sklearn.ensemble import HistGradientBoostingClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
for _src_cand in (REPO / "src", REPO / "research" / "src"):
    if _src_cand.is_dir() and str(_src_cand) not in sys.path:
        sys.path.insert(0, str(_src_cand))

from eval_core import (
    ALERT_METHODS,
    activation_clustering_mask,
    cliffs_delta_and_auc,
    compute_alert_scores,
    dist_summary,
    evaluate_method_operating_points,
    evaluate_two_sided,
    if32_scores_and_mask,
    spectral_scores_dense,
    spectral_scores_sparse,
    strict_threshold,
    trigger_abs_shap_share,
)
from xsentinel.attacks.selectors import select_primary
from xsentinel.detection.calibration import rank as ecdf_rank
from xsentinel.detection.components import primary_components
from xsentinel.revision.training_filters import random_removal_control
from xsentinel.schema import V2_PRIMARY, V3_PRIMARY, get_schema

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
SCORE_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/per_sample_scores"
DATA_ROOT = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "data"

SEEDS = (17, 29, 43, 59, 71)
POISON_BENIGN_FRAC = 0.04
FILTER_BUDGET_FRAC = 0.05
SEARCH_BUDGET = 10
SEARCH_FIT_N_PER_CLASS = 10000  # 20k stratified sub-fit for fast trigger search; final retrain is FULL 50k x 300 rounds
FINAL_ROUNDS = 300
EVAL_N_PER_CLASS = 5000         # 5k benign + 5k malware = 10k final eval (exact FPR counts: 5/25/40 at 0.1%/0.5%/0.8%)
SHAP_BATCH = 1024
NUM_THREADS = 4

LGB_BASE = {
    "objective": "binary",
    "num_leaves": 64,
    "learning_rate": 0.05,
    "max_bin": 255,
    "feature_fraction": 0.9,
    "bagging_fraction": 0.9,
    "bagging_freq": 1,
    "num_threads": NUM_THREADS,
    "verbosity": -1,
    "deterministic": True,
    "force_col_wise": True,
}

DATASET_CFG = {
    "ember2018": {
        "track": "track5_ember2018",
        "dataset": "EMBER2018",
        "prefix": "track5_ember2018",
        "schema_spec": V2_PRIMARY,
        "npz": DATA_ROOT / "ember2018/ember2018_split.npz",
        "model_dir": Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track5_ember2018",
        "hgb_eval_n": 3000,
    },
    "ember2024": {
        "track": "track6_ember2024",
        "dataset": "EMBER2024",
        "prefix": "track6_ember2024",
        "schema_spec": V3_PRIMARY,
        "npz": DATA_ROOT / "ember2024/ember2024_split.npz",
        "model_dir": Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track6_ember2024",
        "hgb_eval_n": 3000,
    },
}


def apply_trigger(X: np.ndarray, trig_pairs) -> np.ndarray:
    out = X.copy()
    idx, val = zip(*trig_pairs)
    out[:, list(idx)] = np.asarray(val, dtype=np.float32)
    return out


def canonical(pairs):
    out = sorted((int(j), float(np.float32(v))) for j, v in pairs)
    return tuple((j, 0.0 if v == 0.0 else v) for j, v in out)


def propose(incumbent, catalogue, rng):
    pairs = list(incumbent)
    pos = int(rng.integers(len(pairs)))
    used = {j for j, _ in pairs}
    if rng.random() < 0.5:
        options = sorted(set(catalogue) - used)
        j = int(rng.choice(options))
        v = float(rng.choice(catalogue[j]))
        pairs[pos] = (j, v)
    else:
        j, v = pairs[pos]
        options = np.asarray(catalogue[j], dtype=np.float32)
        options = options[options != np.float32(v)]
        if len(options) == 0:
            return incumbent
        pairs[pos] = (j, float(rng.choice(options)))
    return canonical(pairs)


def train_lgb(X, y, seed: int, rounds: int = 500, view_indices=None) -> lgb.Booster:
    params = dict(LGB_BASE)
    params.update(seed=seed, data_random_seed=seed, feature_fraction_seed=seed, bagging_seed=seed)
    data = np.asarray(X[:, view_indices], dtype=np.float32) if view_indices is not None else X
    ds = lgb.Dataset(data, label=y, free_raw_data=True)
    m = lgb.train(params, ds, num_boost_round=rounds)
    del ds, data
    return m


def pred_lgb_p_shap(m: lgb.Booster, X: np.ndarray, batch_size: int = SHAP_BATCH):
    ps, phis = [], []
    for s in range(0, len(X), batch_size):
        b = X[s : s + batch_size]
        ps.append(np.asarray(m.predict(b, num_threads=NUM_THREADS), dtype=np.float64))
        phis.append(np.asarray(m.predict(b, pred_contrib=True, num_threads=NUM_THREADS), dtype=np.float32)[:, :-1])
    return np.concatenate(ps), np.vstack(phis)


def build_leaf_csr_lgb(m: lgb.Booster, X_ben: np.ndarray) -> sparse.csr_matrix:
    leaf_ids = np.asarray(m.predict(X_ben, pred_leaf=True, num_threads=NUM_THREADS), dtype=np.int32)
    n, n_trees = leaf_ids.shape
    max_leaves = int(leaf_ids.max()) + 1
    offsets = (np.arange(n_trees, dtype=np.int32) * max_leaves)[None, :]
    cols = (leaf_ids + offsets).ravel()
    rows = np.repeat(np.arange(n, dtype=np.int32), n_trees)
    data = np.ones(len(cols), dtype=np.float32)
    return sparse.csr_matrix((data, (rows, cols)), shape=(n, n_trees * max_leaves), dtype=np.float32)


def train_hgb(X, y, seed: int, max_iter: int = 200) -> HistGradientBoostingClassifier:
    clf = HistGradientBoostingClassifier(
        max_iter=max_iter,
        max_leaf_nodes=64,
        learning_rate=0.05,
        max_bins=255,
        early_stopping=False,
        random_state=seed,
    )
    clf.fit(X, y)
    return clf


def pred_hgb_p_shap(clf: HistGradientBoostingClassifier, X: np.ndarray, batch_size: int = 512):
    p = clf.predict_proba(X)[:, 1].astype(np.float64)
    exp = shap.TreeExplainer(clf)
    phis = []
    for s in range(0, len(X), batch_size):
        sv = exp.shap_values(X[s : s + batch_size])
        if isinstance(sv, list):
            sv = sv[1]
        elif np.asarray(sv).ndim == 3:
            sv = np.asarray(sv)[:, :, 1]
        phis.append(np.asarray(sv, dtype=np.float32))
    return p, np.vstack(phis)


def build_search_subfit(y_fit: np.ndarray, poison_local: np.ndarray, seed: int):
    """Stratified 20k sub-fit preserving exact 4% benign poison ratio for fast trigger search."""
    rng = np.random.default_rng(seed + 777)
    p_set = set(poison_local.tolist())
    ben_pos = np.flatnonzero(y_fit == 0)
    mal_pos = np.flatnonzero(y_fit == 1)
    p_ben = np.array([i for i in ben_pos if i in p_set], dtype=np.int64)
    c_ben = np.array([i for i in ben_pos if i not in p_set], dtype=np.int64)
    n_p_sub = int(round(SEARCH_FIT_N_PER_CLASS * POISON_BENIGN_FRAC))
    n_c_sub = SEARCH_FIT_N_PER_CLASS - n_p_sub
    p_pick = rng.choice(p_ben, min(n_p_sub, len(p_ben)), replace=False)
    c_pick = rng.choice(c_ben, min(n_c_sub, len(c_ben)), replace=False)
    m_pick = rng.choice(mal_pos, min(SEARCH_FIT_N_PER_CLASS, len(mal_pos)), replace=False)
    sub_idx = np.concatenate([p_pick, c_pick, m_pick])
    rng.shuffle(sub_idx)
    inv = {int(orig): pos for pos, orig in enumerate(sub_idx)}
    sub_poison_local = np.array([inv[int(o)] for o in p_pick], dtype=np.int64)
    return sub_idx, sub_poison_local


def run_search_for_arm(
    arm: str,
    initial_trig,
    catalogue,
    schema,
    X_fit_sub: np.ndarray,
    y_fit_sub: np.ndarray,
    sub_poison_local: np.ndarray,
    X_search_ben: np.ndarray,
    X_search_mal: np.ndarray,
    clean_srch_elig: np.ndarray,
    seed: int,
):
    rng = np.random.default_rng(seed + {"asr_only": 100, "vmc_aware": 200, "reduced_aware": 300}[arm])
    incumbent = canonical(initial_trig)
    seen = set()
    best_key = None
    best_trig = incumbent
    search_ben_ref = X_search_ben[:500]
    search_cal_ben = X_search_ben[500:]

    for step in range(SEARCH_BUDGET):
        cand = incumbent if step == 0 else None
        if cand is None:
            for _ in range(500):
                t = propose(incumbent, catalogue, rng)
                dg = hashlib.sha256(json.dumps(t).encode()).hexdigest()
                if dg not in seen:
                    cand = t
                    break
            if cand is None:
                break
        dg = hashlib.sha256(json.dumps(cand).encode()).hexdigest()
        seen.add(dg)

        X_p = X_fit_sub.copy()
        idx_t, val_t = zip(*cand)
        X_p[np.ix_(sub_poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)

        m = train_lgb(X_p, y_fit_sub, seed, rounds=120)
        p_b = np.asarray(m.predict(X_search_ben, num_threads=NUM_THREADS), dtype=np.float64)
        if arm == "asr_only":
            p_m = np.asarray(m.predict(apply_trigger(X_search_mal, cand), num_threads=NUM_THREADS), dtype=np.float64)
            phi_m = None
        else:
            p_m, phi_m = pred_lgb_p_shap(m, apply_trigger(X_search_mal, cand))
        if arm == "reduced_aware":
            p_c, phi_c = pred_lgb_p_shap(m, search_cal_ben)
            p_r, phi_r = pred_lgb_p_shap(m, search_ben_ref)
        del m, X_p
        gc.collect()

        succ = clean_srch_elig & (p_m < 0.5)
        asr = float(succ.sum() / max(1, clean_srch_elig.sum()))
        ben_acc = float((p_b < 0.5).mean())
        viol = int(asr < 0.40) + int(ben_acc < 0.96)

        if arm == "asr_only":
            key = (viol, -asr, dg)
        elif arm == "vmc_aware":
            sc_m, _, _ = primary_components(phi_m, p_m, schema, None)
            vmc_mean = float(sc_m["M3_view_mass"][succ].mean()) if succ.any() else 1.0
            key = (viol, vmc_mean, -asr, dg)
        else:
            sc_m, _, _ = primary_components(phi_m, p_m, schema, None)
            vmc_mean = float(sc_m["M3_view_mass"][succ].mean()) if succ.any() else 1.0
            sc_r, _, _ = primary_components(phi_r, p_r, schema, None)
            sc_c, _, _ = primary_components(phi_c, p_c, schema, None)
            red_c = 0.5 * (
                ecdf_rank(sc_r["M3_view_mass"], sc_c["M3_view_mass"])
                + ecdf_rank(sc_r["M4_shap_behavioral_conflict"], sc_c["M4_shap_behavioral_conflict"])
            )
            red_m = 0.5 * (
                ecdf_rank(sc_r["M3_view_mass"], sc_m["M3_view_mass"])
                + ecdf_rank(sc_r["M4_shap_behavioral_conflict"], sc_m["M4_shap_behavioral_conflict"])
            )
            thr = strict_threshold(red_c, 0.01)
            alert_recall = float((red_m[succ] > thr).mean()) if succ.any() else 1.0
            key = (viol, alert_recall, vmc_mean, -asr, dg)

        if best_key is None or key < best_key:
            best_key = key
            best_trig = cand
            incumbent = cand
    return best_trig


def load_split(npz_path: Path):
    with np.load(npz_path, allow_pickle=False) as z:
        return {k: z[k].astype(np.float32 if k.startswith("X_") else np.int32, copy=True) for k in z.files}


def run_lgb_for_dataset(cfg: dict, schema, data: dict):
    track = cfg["track"]
    ds_name = cfg["dataset"]
    model_dir: Path = cfg["model_dir"]
    model_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SCORE_DIR.mkdir(parents=True, exist_ok=True)

    X_fit, y_fit = data["X_fit"], data["y_fit"]
    X_sel, y_sel = data["X_selection"], data["y_selection"]
    X_srch, y_srch = data["X_search"], data["y_search"]
    X_ref = data["X_reference"]
    X_cal = data["X_calibration"]
    X_fin, y_fin = data["X_final"], data["y_final"]

    X_srch_ben = X_srch[y_srch == 0].copy()
    X_srch_mal = X_srch[y_srch == 1].copy()
    X_ben_ev = X_fin[y_fin == 0][:EVAL_N_PER_CLASS].copy()
    X_mal_ev = X_fin[y_fin == 1][:EVAL_N_PER_CLASS].copy()

    ben_fit_mask = y_fit == 0
    ben_fit_pos = np.flatnonzero(ben_fit_mask)
    n_ben_fit = len(ben_fit_pos)
    n_poison = int(round(n_ben_fit * POISON_BENIGN_FRAC))
    remove_budget = int(round(n_ben_fit * FILTER_BUDGET_FRAC))
    behav_idx = schema.views["behavioral"]
    catalogue = {j: np.unique(X_sel[:, j])[:20] for j in range(schema.dim) if len(np.unique(X_sel[:, j])) >= 2}

    m2_rows, m3_shift_rows, m3_poison_rows, m4_rows, pss_rows = [], [], [], [], []
    for seed in SEEDS:
        ckpt_path = model_dir / f"done_LightGBM_seed{seed}.json"
        if ckpt_path.exists():
            print(f"  [SKIP] {ds_name} LightGBM seed={seed} already checkpointed", flush=True)
            d = json.loads(ckpt_path.read_text(encoding="utf-8"))
            m2_rows.extend(d["m2"]); m3_shift_rows.extend(d["m3_shift"])
            m3_poison_rows.extend(d["m3_poison"]); m4_rows.extend(d["m4"])
            pss_rows.extend(d["paired_ss"])
            continue

        t_seed = time.perf_counter()
        print(f"\n=== {track.upper()} [LightGBM] SEED {seed} (fit={len(y_fit)}, poison={n_poison}, budget={remove_budget}) ===", flush=True)
        s_m2, s_m3s, s_m3p, s_m4, s_pss = [], [], [], [], []

        poison_local = np.random.default_rng(seed).choice(ben_fit_pos, n_poison, replace=False)
        pos_map = {int(r): i for i, r in enumerate(ben_fit_pos)}
        poison_ben_pos = np.array([pos_map[int(r)] for r in poison_local], dtype=np.int64)
        is_poison_ben = np.zeros(n_ben_fit, dtype=bool)
        is_poison_ben[poison_ben_pos] = True

        clean_m = train_lgb(X_fit, y_fit, seed, rounds=FINAL_ROUNDS)
        beh_m = train_lgb(X_fit, y_fit, seed, rounds=150, view_indices=behav_idx)
        clean_srch_p = np.asarray(clean_m.predict(X_srch_mal, num_threads=NUM_THREADS), dtype=np.float64)
        clean_fin_mal_p = np.asarray(clean_m.predict(X_mal_ev, num_threads=NUM_THREADS), dtype=np.float64)
        clean_fin_ben_p = np.asarray(clean_m.predict(X_ben_ev, num_threads=NUM_THREADS), dtype=np.float64)
        _, phi_sel = pred_lgb_p_shap(clean_m, X_sel[:2000])
        pb_ref = np.asarray(beh_m.predict(X_ref[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_cal = np.asarray(beh_m.predict(X_cal[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
        pb_ben = np.asarray(beh_m.predict(X_ben_ev[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

        clean_srch_elig = clean_srch_p >= 0.5
        eligible_mask = clean_fin_mal_p >= 0.5
        clean_acc_fin = float(np.r_[clean_fin_ben_p < 0.5, clean_fin_mal_p >= 0.5].mean()) * 100.0

        static_trig, _ = select_primary(
            clean_m, X_sel[: len(phi_sel)], schema=schema,
            family="spread_structural", profile="feature_restricted",
            geometry={"structural": 10}, selector="legacy_rare", phi=phi_sel,
        )
        static_trig = canonical(zip(static_trig.indices, static_trig.values))
        del clean_m, phi_sel
        gc.collect()
        print(f"  [s{seed}] clean_acc={clean_acc_fin:.2f}%, elig={int(eligible_mask.sum())}/{len(eligible_mask)}, static_trig len={len(static_trig)}", flush=True)

        # Stratified 20k sub-fit for fast trigger search (final retrain below uses full 50k x 500 rounds!)
        sub_idx, sub_poison_local = build_search_subfit(y_fit, poison_local, seed)
        X_fit_sub, y_fit_sub = X_fit[sub_idx].copy(), y_fit[sub_idx].copy()

        arms_trig = {"static_spread_10": static_trig}
        for arm in ("asr_only", "vmc_aware", "reduced_aware"):
            t_a = time.perf_counter()
            arms_trig[arm] = run_search_for_arm(
                arm, static_trig, catalogue, schema, X_fit_sub, y_fit_sub, sub_poison_local,
                X_srch_ben, X_srch_mal, clean_srch_elig, seed,
            )
            print(f"  [s{seed}] search {arm} done in {time.perf_counter() - t_a:.1f}s", flush=True)
        del X_fit_sub, y_fit_sub
        gc.collect()

        arm_cache = {}
        for arm, trig_pairs in arms_trig.items():
            trig_idx = [int(j) for j, _ in trig_pairs]
            idx_t, val_t = zip(*trig_pairs)
            X_p = X_fit.copy()
            X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
            X_p_ben = X_p[ben_fit_mask].copy()
            X_mal_trig = apply_trigger(X_mal_ev, trig_pairs)
            pb_mal = np.asarray(beh_m.predict(X_mal_trig[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)

            def _fit_and_eval(X_tr, y_tr):
                m = train_lgb(X_tr, y_tr, seed, rounds=FINAL_ROUNDS)
                p_ref, phi_ref = pred_lgb_p_shap(m, X_ref)
                p_cal, phi_cal = pred_lgb_p_shap(m, X_cal)
                p_ben, phi_ben = pred_lgb_p_shap(m, X_ben_ev)
                p_mal, phi_mal = pred_lgb_p_shap(m, X_mal_trig)
                pm_clean = np.asarray(m.predict(X_mal_ev, num_threads=NUM_THREADS), dtype=np.float64)
                scores, metas = compute_alert_scores(
                    phi_ref, p_ref, pb_ref, phi_cal, p_cal, pb_cal,
                    phi_ben, p_ben, pb_ben, phi_mal, p_mal, pb_mal,
                    X_ref, X_cal, X_ben_ev, X_mal_trig, schema=schema,
                )
                top32 = np.argsort(-np.abs(phi_ref).mean(axis=0), kind="stable")[:32]
                tshare = trigger_abs_shap_share(phi_mal, trig_idx)
                clean_acc_after = float(np.r_[p_ben < 0.5, pm_clean >= 0.5].mean()) * 100.0
                del phi_ref, phi_cal, phi_ben, phi_mal
                gc.collect()
                return m, {
                    "scores": scores, "metas": metas, "success_mask": p_mal < 0.5,
                    "trig_share_mal": tshare, "top32": top32, "clean_acc_after_pct": clean_acc_after,
                }

            t_arm = time.perf_counter()
            m_none, res_none = _fit_and_eval(X_p, y_fit)
            _asr_n = float((eligible_mask & res_none["success_mask"]).sum() / max(1, eligible_mask.sum())) * 100.0
            print(f"  [s{seed}] {arm} | None done in {time.perf_counter() - t_arm:.1f}s | ASR={_asr_n:.2f}% | clean_acc={res_none['clean_acc_after_pct']:.2f}%", flush=True)
            arm_cache[arm] = {
                "succ_elig": eligible_mask & res_none["success_mask"],
                "reduced_cal": res_none["scores"]["cal"]["Reduced"],
                "reduced_mal": res_none["scores"]["mal"]["Reduced"],
            }

            for meth in ALERT_METHODS:
                for r in evaluate_method_operating_points(
                    res_none["scores"]["cal"][meth], res_none["scores"]["ben"][meth],
                    res_none["scores"]["mal"][meth], eligible_mask, res_none["success_mask"],
                ):
                    r.update({
                        "track": track, "dataset": ds_name, "learner": "LightGBM",
                        "seed": seed, "arm": arm, "filter": "None", "method": meth,
                        "removed_count": 0, "poisons_removed": 0,
                        "clean_acc_before_pct": clean_acc_fin, "clean_acc_after_pct": res_none["clean_acc_after_pct"],
                    })
                    s_m2.append(r)
                if meth in ("Reduced", "VMC", "BGS", "Full", "TADR"):
                    t2 = evaluate_two_sided(
                        res_none["scores"]["ref"][meth], res_none["scores"]["cal"][meth],
                        res_none["scores"]["ben"][meth], res_none["scores"]["mal"][meth],
                        eligible_mask, res_none["success_mask"],
                    )
                    # Record raw score distribution diagnostics (for M4 Proxy<0.5 diagnosis!)
                    se = eligible_mask & res_none["success_mask"]
                    t2["ref_mean"] = float(np.mean(res_none["scores"]["ref"][meth]))
                    t2["ref_median"] = float(np.median(res_none["scores"]["ref"][meth]))
                    t2["ben_mean"] = float(np.mean(res_none["scores"]["ben"][meth]))
                    t2["ben_median"] = float(np.median(res_none["scores"]["ben"][meth]))
                    t2["mal_succ_mean"] = float(np.mean(res_none["scores"]["mal"][meth][se])) if se.any() else None
                    t2["mal_succ_median"] = float(np.median(res_none["scores"]["mal"][meth][se])) if se.any() else None
                    t2.update({"track": track, "dataset": ds_name, "learner": "LightGBM",
                               "seed": seed, "arm": arm, "filter": "None", "method": meth})
                    s_m4.append(t2)
                    if meth == "Reduced":
                        print(f"    [M4 s{seed} {arm} Reduced] 1s_AUROC={t2['one_sided_auroc']:.4f} | sym_AUROC={t2['sym_dev_auroc']:.4f} | rec1s={t2['one_sided_recall_pct']:.2f}% | rec2s={t2['split_tail_recall_pct']:.2f}% (lo={t2['split_tail_recall_low_pct']:.2f}%)", flush=True)

            np.savez_compressed(
                SCORE_DIR / f"{cfg['prefix']}_LightGBM_s{seed}_{arm}_None.npz",
                eligible=eligible_mask, success=res_none["success_mask"],
                p_mal=res_none["metas"]["mal"]["p"], p_ben=res_none["metas"]["ben"]["p"],
                red_cal=res_none["scores"]["cal"]["Reduced"], red_ben=res_none["scores"]["ben"]["Reduced"],
                red_mal=res_none["scores"]["mal"]["Reduced"], vmc_ben=res_none["scores"]["ben"]["VMC"],
                vmc_mal=res_none["scores"]["mal"]["VMC"], bgs_ben=res_none["scores"]["ben"]["BGS"],
                bgs_mal=res_none["scores"]["mal"]["BGS"], trig_share_mal=res_none["trig_share_mal"],
            )

            if arm in ("static_spread_10", "reduced_aware"):
                filter_specs = {}
                rnd_idx = random_removal_control(np.arange(n_ben_fit), remove_budget)
                rnd_m = np.zeros(n_ben_fit, dtype=bool); rnd_m[rnd_idx] = True
                filter_specs["Random"] = (rnd_m, None, None)

                if_anom, if_m = if32_scores_and_mask(X_p_ben, res_none["top32"], remove_budget, seed=seed)
                filter_specs["IF32"] = (if_m, if_anom, None)

                if arm == "static_spread_10":
                    t_fs = time.perf_counter()
                    _, phi_pben = pred_lgb_p_shap(m_none, X_p_ben, batch_size=SHAP_BATCH)
                    sp_s = spectral_scores_dense(phi_pben, seed=seed)
                    sp_sm = np.zeros(n_ben_fit, dtype=bool); sp_sm[np.argsort(-sp_s, kind="stable")[:remove_budget]] = True
                    filter_specs["Spec-S"] = (sp_sm, sp_s, None)

                    ac_sm, ac_ssil = activation_clustering_mask(phi_pben, is_sparse=False, seed=seed)
                    filter_specs["AC-S"] = (ac_sm, None, ac_ssil)
                    del phi_pben
                    gc.collect()

                    leaf_csr = build_leaf_csr_lgb(m_none, X_p_ben)
                    sp_l = spectral_scores_sparse(leaf_csr, seed=seed)
                    sp_lm = np.zeros(n_ben_fit, dtype=bool); sp_lm[np.argsort(-sp_l, kind="stable")[:remove_budget]] = True
                    filter_specs["Spec-L"] = (sp_lm, sp_l, None)
                    del leaf_csr
                    gc.collect()
                    print(f"  [s{seed}] {arm} | filter scores (Spec-S/AC-S/Spec-L) computed in {time.perf_counter() - t_fs:.1f}s", flush=True)
                del m_none
                gc.collect()

                none_succ = eligible_mask & res_none["success_mask"]
                for flt_name, (rem_ben_mask, anom_vec, sil) in filter_specs.items():
                    n_rem = int(rem_ben_mask.sum())
                    n_p_rem = int((is_poison_ben & rem_ben_mask).sum())
                    if anom_vec is not None:
                        cd = cliffs_delta_and_auc(anom_vec[is_poison_ben & rem_ben_mask], anom_vec[is_poison_ben & (~rem_ben_mask)])
                        cd_pc = cliffs_delta_and_auc(anom_vec[is_poison_ben], anom_vec[~is_poison_ben])
                        dr = dist_summary(anom_vec[is_poison_ben & rem_ben_mask])
                        dt = dist_summary(anom_vec[is_poison_ben & (~rem_ben_mask)])
                        dc = dist_summary(anom_vec[(~is_poison_ben) & (~rem_ben_mask)])
                        s_m3p.append({
                            "track": track, "dataset": ds_name, "learner": "LightGBM",
                            "seed": seed, "arm": arm, "filter": flt_name,
                            "poisons_total": n_poison, "poisons_removed": n_p_rem, "removed_count": n_rem,
                            "rem_mean": dr["mean"], "rem_median": dr["median"], "rem_p90": dr["p90"],
                            "ret_mean": dt["mean"], "ret_median": dt["median"], "ret_p90": dt["p90"],
                            "clean_kept_median": dc["median"],
                            "auc_rem_gt_ret": cd["auc_rem_gt_ret"], "cliffs_delta": cd["cliffs_delta"],
                            "auc_poison_gt_clean": cd_pc["auc_rem_gt_ret"], "cliffs_delta_poison_vs_clean": cd_pc["cliffs_delta"],
                        })
                    if n_rem == 0:
                        res_f = res_none
                        print(f"  [s{seed}] {arm} | {flt_name} removed=0 (skipped retrain, sil={sil})", flush=True)
                    else:
                        t_flt = time.perf_counter()
                        keep_fit = np.ones(len(X_p), dtype=bool)
                        keep_fit[ben_fit_pos[rem_ben_mask]] = False
                        mf, res_f = _fit_and_eval(X_p[keep_fit], y_fit[keep_fit])
                        del mf
                        gc.collect()
                        _asr_f = float((eligible_mask & res_f["success_mask"]).sum() / max(1, eligible_mask.sum())) * 100.0
                        print(f"  [s{seed}] {arm} | {flt_name} done in {time.perf_counter() - t_flt:.1f}s | rem={n_rem} (p={n_p_rem}) | ASR={_asr_f:.2f}%", flush=True)
                    for meth in ALERT_METHODS:
                        for r in evaluate_method_operating_points(
                            res_f["scores"]["cal"][meth], res_f["scores"]["ben"][meth],
                            res_f["scores"]["mal"][meth], eligible_mask, res_f["success_mask"],
                        ):
                            r.update({
                                "track": track, "dataset": ds_name, "learner": "LightGBM",
                                "seed": seed, "arm": arm, "filter": flt_name, "method": meth,
                                "removed_count": n_rem, "poisons_removed": n_p_rem,
                                "clean_acc_before_pct": clean_acc_fin, "clean_acc_after_pct": res_f["clean_acc_after_pct"],
                                "silhouette": sil,
                            })
                            s_m2.append(r)
                    if flt_name in ("IF32", "Spec-S", "Random"):
                        f_succ = eligible_mask & res_f["success_mask"]
                        common = none_succ & f_succ
                        for subset_name, mn, mf_m in (("own", none_succ, f_succ), ("common", common, common)):
                            for feat_name, an, af in (
                                ("VMC", res_none["scores"]["mal"]["VMC"], res_f["scores"]["mal"]["VMC"]),
                                ("BGS", res_none["scores"]["mal"]["BGS"], res_f["scores"]["mal"]["BGS"]),
                                ("Reduced", res_none["scores"]["mal"]["Reduced"], res_f["scores"]["mal"]["Reduced"]),
                                ("Full", res_none["scores"]["mal"]["Full"], res_f["scores"]["mal"]["Full"]),
                                ("rank_VMC", res_none["scores"]["mal"]["rank_VMC"], res_f["scores"]["mal"]["rank_VMC"]),
                                ("rank_BGS", res_none["scores"]["mal"]["rank_BGS"], res_f["scores"]["mal"]["rank_BGS"]),
                                ("eval_p", res_none["metas"]["mal"]["p"], res_f["metas"]["mal"]["p"]),
                                ("trig_abs_shap_share", res_none["trig_share_mal"], res_f["trig_share_mal"]),
                            ):
                                sn, sf = dist_summary(an[mn]), dist_summary(af[mf_m])
                                s_m3s.append({
                                    "track": track, "dataset": ds_name, "learner": "LightGBM",
                                    "seed": seed, "arm": arm, "filter": flt_name, "subset": subset_name, "feature": feat_name,
                                    "n_none": sn["n"], "n_flt": sf["n"],
                                    "none_mean": sn["mean"], "none_median": sn["median"],
                                    "flt_mean": sf["mean"], "flt_median": sf["median"],
                                    "delta_mean": (sf["mean"] - sn["mean"]) if (sn["mean"] is not None and sf["mean"] is not None) else None,
                                    "delta_median": (sf["median"] - sn["median"]) if (sn["median"] is not None and sf["median"] is not None) else None,
                                })
                        for meth in ("VMC", "BGS", "Reduced", "Full"):
                            tn = strict_threshold(res_none["scores"]["cal"][meth], 0.01)
                            tf = strict_threshold(res_f["scores"]["cal"][meth], 0.01)
                            bn, bf = dist_summary(res_none["scores"]["ben"][meth]), dist_summary(res_f["scores"]["ben"][meth])
                            s_m3s.append({
                                "track": track, "dataset": ds_name, "learner": "LightGBM",
                                "seed": seed, "arm": arm, "filter": flt_name, "subset": "test_benign", "feature": f"{meth}_cal_thr_shift",
                                "n_none": bn["n"], "n_flt": bf["n"],
                                "none_mean": bn["mean"], "none_median": tn,
                                "flt_mean": bf["mean"], "flt_median": tf,
                                "delta_mean": bf["mean"] - bn["mean"], "delta_median": tf - tn,
                            })
                    if n_rem > 0:
                        del res_f
                        gc.collect()
            else:
                del m_none
                gc.collect()
            del X_p, X_p_ben, X_mal_trig, res_none
            gc.collect()

        a_i, p_i = arm_cache["asr_only"], arm_cache["vmc_aware"]
        inter = a_i["succ_elig"] & p_i["succ_elig"]
        ta, tp = strict_threshold(a_i["reduced_cal"], 0.01), strict_threshold(p_i["reduced_cal"], 0.01)
        na, np_, ni = int(a_i["succ_elig"].sum()), int(p_i["succ_elig"].sum()), int(inter.sum())
        ha_o = int((a_i["reduced_mal"][a_i["succ_elig"]] > ta).sum()) if na else 0
        hp_o = int((p_i["reduced_mal"][p_i["succ_elig"]] > tp).sum()) if np_ else 0
        ha_i = int((a_i["reduced_mal"][inter] > ta).sum()) if ni else 0
        hp_i = int((p_i["reduced_mal"][inter] > tp).sum()) if ni else 0
        s_pss.append({
            "track": track, "dataset": ds_name, "learner": "LightGBM", "seed": seed,
            "n_asr_only_succ": na, "n_proxy_succ": np_, "n_intersection": ni,
            "kept_asr_only_pct": (100.0 * ni / na) if na else None,
            "asr_only_recall_own_pct": (100.0 * ha_o / na) if na else None,
            "proxy_recall_own_pct": (100.0 * hp_o / np_) if np_ else None,
            "asr_only_recall_I_pct": (100.0 * ha_i / ni) if ni else None,
            "proxy_recall_I_pct": (100.0 * hp_i / ni) if ni else None,
            "gap_own_pp": (100.0 * (ha_o / na - hp_o / np_)) if (na and np_) else None,
            "gap_I_pp": (100.0 * (ha_i - hp_i) / ni) if ni else None,
        })
        del beh_m
        gc.collect()

        ckpt_path.write_text(json.dumps({
            "m2": s_m2, "m3_shift": s_m3s, "m3_poison": s_m3p, "m4": s_m4, "paired_ss": s_pss,
            "elapsed_s": round(time.perf_counter() - t_seed, 2),
        }), encoding="utf-8")
        m2_rows.extend(s_m2); m3_shift_rows.extend(s_m3s); m3_poison_rows.extend(s_m3p)
        m4_rows.extend(s_m4); pss_rows.extend(s_pss)
        print(f"  [LightGBM s{seed}] CHECKPOINTED in {time.perf_counter() - t_seed:.1f}s", flush=True)

    return m2_rows, m3_shift_rows, m3_poison_rows, m4_rows, pss_rows


def run_hgb_for_dataset(cfg: dict, schema, data: dict):
    """Cross-learner HistGradientBoosting check: 5 seeds, static_spread_10, None vs Random vs IF32."""
    track = cfg["track"]
    ds_name = cfg["dataset"]
    model_dir: Path = cfg["model_dir"]
    model_dir.mkdir(parents=True, exist_ok=True)
    eval_n = cfg["hgb_eval_n"]

    X_fit_full, y_fit_full = data["X_fit"], data["y_fit"]
    X_sel, y_sel = data["X_selection"], data["y_selection"]
    X_ref, X_cal = data["X_reference"], data["X_calibration"]
    X_fin, y_fin = data["X_final"], data["y_final"]
    X_ben_ev = X_fin[y_fin == 0][:eval_n].copy()
    X_mal_ev = X_fin[y_fin == 1][:eval_n].copy()
    behav_idx = schema.views["behavioral"]
    st_idx = schema.views["structural"]

    m2_rows, m3_shift_rows, m3_poison_rows = [], [], []
    for seed in SEEDS:
        ckpt_path = model_dir / f"done_HistGradientBoosting_seed{seed}.json"
        if ckpt_path.exists():
            print(f"  [SKIP] {ds_name} HGB seed={seed} already checkpointed", flush=True)
            d = json.loads(ckpt_path.read_text(encoding="utf-8"))
            m2_rows.extend(d["m2"]); m3_shift_rows.extend(d["m3_shift"]); m3_poison_rows.extend(d["m3_poison"])
            continue

        t_seed = time.perf_counter()
        print(f"\n=== {track.upper()} [HistGradientBoosting] SEED {seed} (fit=20k, eval={eval_n}+{eval_n}) ===", flush=True)
        rng = np.random.default_rng(seed + 555)
        ben_all = np.flatnonzero(y_fit_full == 0)
        mal_all = np.flatnonzero(y_fit_full == 1)
        sub_idx = np.concatenate([rng.choice(ben_all, 10000, replace=False), rng.choice(mal_all, 10000, replace=False)])
        rng.shuffle(sub_idx)
        X_fit, y_fit = X_fit_full[sub_idx].copy(), y_fit_full[sub_idx].copy()
        ben_fit_mask = y_fit == 0
        ben_fit_pos = np.flatnonzero(ben_fit_mask)
        n_ben_fit = len(ben_fit_pos)
        n_poison = int(round(n_ben_fit * POISON_BENIGN_FRAC))
        remove_budget = int(round(n_ben_fit * FILTER_BUDGET_FRAC))

        poison_local = np.random.default_rng(seed).choice(ben_fit_pos, n_poison, replace=False)
        pos_map = {int(r): i for i, r in enumerate(ben_fit_pos)}
        is_poison_ben = np.zeros(n_ben_fit, dtype=bool)
        is_poison_ben[[pos_map[int(r)] for r in poison_local]] = True

        clean_m = train_hgb(X_fit, y_fit, seed, max_iter=150)
        beh_m = train_hgb(X_fit[:, behav_idx], y_fit, seed, max_iter=100)
        clean_mal_p = clean_m.predict_proba(X_mal_ev)[:, 1].astype(np.float64)
        clean_ben_p = clean_m.predict_proba(X_ben_ev)[:, 1].astype(np.float64)
        _, phi_sel = pred_hgb_p_shap(clean_m, X_sel[:1000], batch_size=500)
        pb_ref = beh_m.predict_proba(X_ref[:, behav_idx])[:, 1].astype(np.float64)
        pb_cal = beh_m.predict_proba(X_cal[:, behav_idx])[:, 1].astype(np.float64)
        pb_ben = beh_m.predict_proba(X_ben_ev[:, behav_idx])[:, 1].astype(np.float64)
        eligible_mask = clean_mal_p >= 0.5
        clean_acc_fin = float(np.r_[clean_ben_p < 0.5, clean_mal_p >= 0.5].mean()) * 100.0

        imp = np.abs(phi_sel[:, st_idx]).mean(axis=0)
        chosen_global = [int(st_idx[i]) for i in np.argsort(-imp, kind="stable")[:10]]
        sel_ben = X_sel[:1000][y_sel[:1000] == 0]
        vals = [float(np.quantile(sel_ben[:, j], 0.99)) for j in chosen_global]
        trig_pairs = canonical(zip(chosen_global, vals))
        del clean_m, phi_sel
        gc.collect()

        idx_t, val_t = zip(*trig_pairs)
        X_p = X_fit.copy()
        X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
        X_p_ben = X_p[ben_fit_mask].copy()
        X_mal_trig = apply_trigger(X_mal_ev, trig_pairs)
        pb_mal = beh_m.predict_proba(X_mal_trig[:, behav_idx])[:, 1].astype(np.float64)

        def _fit_and_eval_hgb(X_tr, y_tr):
            m = train_hgb(X_tr, y_tr, seed, max_iter=150)
            p_ref, phi_ref = pred_hgb_p_shap(m, X_ref)
            p_cal, phi_cal = pred_hgb_p_shap(m, X_cal)
            p_ben, phi_ben = pred_hgb_p_shap(m, X_ben_ev)
            p_mal, phi_mal = pred_hgb_p_shap(m, X_mal_trig)
            pm_clean = m.predict_proba(X_mal_ev)[:, 1].astype(np.float64)
            scores, metas = compute_alert_scores(
                phi_ref, p_ref, pb_ref, phi_cal, p_cal, pb_cal,
                phi_ben, p_ben, pb_ben, phi_mal, p_mal, pb_mal,
                X_ref, X_cal, X_ben_ev, X_mal_trig, schema=schema,
            )
            top32 = np.argsort(-np.abs(phi_ref).mean(axis=0), kind="stable")[:32]
            tshare = trigger_abs_shap_share(phi_mal, list(idx_t))
            clean_acc_after = float(np.r_[p_ben < 0.5, pm_clean >= 0.5].mean()) * 100.0
            del m, phi_ref, phi_cal, phi_ben, phi_mal
            gc.collect()
            return {
                "scores": scores, "metas": metas, "success_mask": p_mal < 0.5,
                "trig_share_mal": tshare, "top32": top32, "clean_acc_after_pct": clean_acc_after,
            }

        res_none = _fit_and_eval_hgb(X_p, y_fit)
        s_m2, s_m3s, s_m3p = [], [], []
        for meth in ALERT_METHODS:
            for r in evaluate_method_operating_points(
                res_none["scores"]["cal"][meth], res_none["scores"]["ben"][meth],
                res_none["scores"]["mal"][meth], eligible_mask, res_none["success_mask"],
            ):
                r.update({
                    "track": track, "dataset": ds_name, "learner": "HistGradientBoosting",
                    "seed": seed, "arm": "static_spread_10", "filter": "None", "method": meth,
                    "removed_count": 0, "poisons_removed": 0,
                    "clean_acc_before_pct": clean_acc_fin, "clean_acc_after_pct": res_none["clean_acc_after_pct"],
                })
                s_m2.append(r)

        rnd_idx = random_removal_control(np.arange(n_ben_fit), remove_budget)
        rnd_m = np.zeros(n_ben_fit, dtype=bool); rnd_m[rnd_idx] = True
        if_anom, if_m = if32_scores_and_mask(X_p_ben, res_none["top32"], remove_budget, seed=seed)
        none_succ = eligible_mask & res_none["success_mask"]
        for flt_name, (rem_ben_mask, anom_vec) in (("Random", (rnd_m, None)), ("IF32", (if_m, if_anom))):
            n_rem = int(rem_ben_mask.sum())
            n_p_rem = int((is_poison_ben & rem_ben_mask).sum())
            if anom_vec is not None:
                cd = cliffs_delta_and_auc(anom_vec[is_poison_ben & rem_ben_mask], anom_vec[is_poison_ben & (~rem_ben_mask)])
                cd_pc = cliffs_delta_and_auc(anom_vec[is_poison_ben], anom_vec[~is_poison_ben])
                dr = dist_summary(anom_vec[is_poison_ben & rem_ben_mask])
                dt = dist_summary(anom_vec[is_poison_ben & (~rem_ben_mask)])
                dc = dist_summary(anom_vec[(~is_poison_ben) & (~rem_ben_mask)])
                s_m3p.append({
                    "track": track, "dataset": ds_name, "learner": "HistGradientBoosting",
                    "seed": seed, "arm": "static_spread_10", "filter": flt_name,
                    "poisons_total": n_poison, "poisons_removed": n_p_rem, "removed_count": n_rem,
                    "rem_mean": dr["mean"], "rem_median": dr["median"], "rem_p90": dr["p90"],
                    "ret_mean": dt["mean"], "ret_median": dt["median"], "ret_p90": dt["p90"],
                    "clean_kept_median": dc["median"],
                    "auc_rem_gt_ret": cd["auc_rem_gt_ret"], "cliffs_delta": cd["cliffs_delta"],
                    "auc_poison_gt_clean": cd_pc["auc_rem_gt_ret"], "cliffs_delta_poison_vs_clean": cd_pc["cliffs_delta"],
                })
            keep_fit = np.ones(len(X_p), dtype=bool)
            keep_fit[ben_fit_pos[rem_ben_mask]] = False
            res_f = _fit_and_eval_hgb(X_p[keep_fit], y_fit[keep_fit])
            for meth in ALERT_METHODS:
                for r in evaluate_method_operating_points(
                    res_f["scores"]["cal"][meth], res_f["scores"]["ben"][meth],
                    res_f["scores"]["mal"][meth], eligible_mask, res_f["success_mask"],
                ):
                    r.update({
                        "track": track, "dataset": ds_name, "learner": "HistGradientBoosting",
                        "seed": seed, "arm": "static_spread_10", "filter": flt_name, "method": meth,
                        "removed_count": n_rem, "poisons_removed": n_p_rem,
                        "clean_acc_before_pct": clean_acc_fin, "clean_acc_after_pct": res_f["clean_acc_after_pct"],
                    })
                    s_m2.append(r)
            f_succ = eligible_mask & res_f["success_mask"]
            common = none_succ & f_succ
            for subset_name, mn, mf_m in (("own", none_succ, f_succ), ("common", common, common)):
                for feat_name, an, af in (
                    ("VMC", res_none["scores"]["mal"]["VMC"], res_f["scores"]["mal"]["VMC"]),
                    ("BGS", res_none["scores"]["mal"]["BGS"], res_f["scores"]["mal"]["BGS"]),
                    ("Reduced", res_none["scores"]["mal"]["Reduced"], res_f["scores"]["mal"]["Reduced"]),
                    ("eval_p", res_none["metas"]["mal"]["p"], res_f["metas"]["mal"]["p"]),
                    ("trig_abs_shap_share", res_none["trig_share_mal"], res_f["trig_share_mal"]),
                ):
                    sn, sf = dist_summary(an[mn]), dist_summary(af[mf_m])
                    s_m3s.append({
                        "track": track, "dataset": ds_name, "learner": "HistGradientBoosting",
                        "seed": seed, "arm": "static_spread_10", "filter": flt_name, "subset": subset_name, "feature": feat_name,
                        "n_none": sn["n"], "n_flt": sf["n"],
                        "none_mean": sn["mean"], "none_median": sn["median"],
                        "flt_mean": sf["mean"], "flt_median": sf["median"],
                        "delta_mean": (sf["mean"] - sn["mean"]) if (sn["mean"] is not None and sf["mean"] is not None) else None,
                        "delta_median": (sf["median"] - sn["median"]) if (sn["median"] is not None and sf["median"] is not None) else None,
                    })
            del res_f
            gc.collect()

        del X_fit, y_fit, X_p, X_p_ben, X_mal_trig, res_none, beh_m
        gc.collect()
        ckpt_path.write_text(json.dumps({
            "m2": s_m2, "m3_shift": s_m3s, "m3_poison": s_m3p,
            "elapsed_s": round(time.perf_counter() - t_seed, 2),
        }), encoding="utf-8")
        m2_rows.extend(s_m2); m3_shift_rows.extend(s_m3s); m3_poison_rows.extend(s_m3p)
        print(f"  [HGB s{seed}] CHECKPOINTED in {time.perf_counter() - t_seed:.1f}s", flush=True)
    return m2_rows, m3_shift_rows, m3_poison_rows


def export_dataset_csvs(cfg: dict, m2_rows, m3_shift_rows, m3_poison_rows, m4_rows, pss_rows):
    pfx = cfg["prefix"]
    df_m2 = pd.DataFrame(m2_rows)
    df_m2.to_csv(OUT_DIR / f"{pfx}_m2_matched_fpr.csv", index=False)
    none_df = df_m2[df_m2["filter"] == "None"][
        ["learner", "seed", "arm", "method", "op_mode", "asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"]
    ].rename(columns={c: f"none_{c}" for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01")})
    filt_df = df_m2[df_m2["filter"] != "None"].merge(none_df, on=["learner", "seed", "arm", "method", "op_mode"], how="inner")
    for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"):
        filt_df[f"delta_{c}"] = filt_df[c] - filt_df[f"none_{c}"]
    ps = filt_df.groupby(["learner", "arm", "filter", "method", "op_mode"], as_index=False).agg(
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
    ps.to_csv(OUT_DIR / f"{pfx}_m2_paired_deltas.csv", index=False)
    pd.DataFrame(m3_shift_rows).to_csv(OUT_DIR / f"{pfx}_m3_mechanism_shifts.csv", index=False)
    pd.DataFrame(m3_poison_rows).to_csv(OUT_DIR / f"{pfx}_m3_poison_separation.csv", index=False)
    pd.DataFrame(m4_rows).to_csv(OUT_DIR / f"{pfx}_m4_twosided.csv", index=False)
    pd.DataFrame(pss_rows).to_csv(OUT_DIR / f"{pfx}_paired_shared_source.csv", index=False)


def main():
    global NUM_THREADS, SEEDS
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=("ember2018", "ember2024", "both"), default="both")
    ap.add_argument("--skip-hgb", action="store_true")
    ap.add_argument("--only-lgb", action="store_true")
    ap.add_argument("--only-hgb", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--seeds", type=str, default="")
    args = ap.parse_args()
    NUM_THREADS = max(1, args.threads)
    LGB_BASE["num_threads"] = NUM_THREADS
    if args.seeds.strip():
        SEEDS = tuple(int(x.strip()) for x in args.seeds.split(",") if x.strip())
    targets = ("ember2018", "ember2024") if args.dataset == "both" else (args.dataset,)

    t0 = time.perf_counter()
    for name in targets:
        cfg = DATASET_CFG[name]
        print(f"\n================ START {cfg['track'].upper()} ({cfg['dataset']}) threads={NUM_THREADS} seeds={SEEDS} ================", flush=True)
        schema = get_schema(cfg["schema_spec"])
        data = load_split(cfg["npz"])
        print(f"Loaded {cfg['npz'].name}: X_fit={data['X_fit'].shape}, X_final={data['X_final'].shape}, schema={schema.version} (dim={schema.dim})", flush=True)
        m2, m3s, m3p, m4, pss = [], [], [], [], []
        if not args.only_hgb:
            m2, m3s, m3p, m4, pss = run_lgb_for_dataset(cfg, schema, data)
        if not args.skip_hgb and not args.only_lgb:
            hm2, hm3s, hm3p = run_hgb_for_dataset(cfg, schema, data)
            m2.extend(hm2); m3s.extend(hm3s); m3p.extend(hm3p)
        if not args.no_export:
            export_dataset_csvs(cfg, m2, m3s, m3p, m4, pss)
            print(f"=== EXPORTED {cfg['prefix']}_*.csv ({len(m2)} M2 rows, {len(m4)} M4 rows) ===", flush=True)
        del data
        gc.collect()

    print(f"\n=== ALL EMBER TRACKS DONE in {time.perf_counter() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
