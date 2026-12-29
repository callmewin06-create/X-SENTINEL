"""Track 2: Pre-registered 5-seed Family-Disjoint BODMAS x 2 learners (LightGBM + HistGradientBoosting)."""
from __future__ import annotations

import os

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
    SCHEMA_V2,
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

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
SCORE_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/per_sample_scores"
MODEL_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "artifacts_vm/models/track2_family_disjoint"
for d in (OUT_DIR, SCORE_DIR, MODEL_DIR):
    d.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43, 59, 71)
SPLIT_SEED = 20261227
POISON_BENIGN_FRAC = 0.04
FILTER_BUDGET_FRAC = 0.05
SEARCH_BUDGET = 5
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


def build_family_disjoint_split():
    sp_path = MODEL_DIR / "family_disjoint_split.npz"
    audit_path = OUT_DIR / "bodmas_family_split_audit.json"
    meta = pd.read_csv(Path(os.environ.get("BODMAS_META_PATH", REPO / "data/public/bodmas/bodmas_metadata.csv")))
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        y_all = z["y"].astype(np.int32)

    if sp_path.exists() and audit_path.exists():
        sp = np.load(sp_path, allow_pickle=False)
        return {k: sp[k] for k in sp.files}, json.loads(audit_path.read_text(encoding="utf-8"))

    rng = np.random.default_rng(SPLIT_SEED)
    mal_idx = np.flatnonzero(y_all == 1)
    ben_idx = np.flatnonzero(y_all == 0)
    fam_series = meta["family"].fillna("UNKNOWN_FAMILY").astype(str)

    fam_counts = fam_series.iloc[mal_idx].value_counts()
    fam_names = np.array(sorted(fam_counts.index.tolist()))
    rng.shuffle(fam_names)
    final_fams = set()
    final_count = 0
    for f in fam_names:
        if final_count < 14000:
            final_fams.add(f)
            final_count += int(fam_counts[f])
    train_fams = set(fam_names.tolist()) - final_fams
    assert len(train_fams & final_fams) == 0

    mal_train_pool = np.array([i for i in mal_idx if fam_series.iloc[i] in train_fams], dtype=np.int64)
    mal_final_pool = np.array([i for i in mal_idx if fam_series.iloc[i] in final_fams], dtype=np.int64)
    rng.shuffle(mal_train_pool)
    rng.shuffle(mal_final_pool)
    rng.shuffle(ben_idx)

    roles = {
        "fit": np.concatenate([ben_idx[0:10000], mal_train_pool[0:10000]]),
        "selection": np.concatenate([ben_idx[10000:12000], mal_train_pool[10000:12000]]),
        "search": np.concatenate([ben_idx[12000:14000], mal_train_pool[12000:14000]]),
        "reference": ben_idx[14000:14500],
        "calibration": ben_idx[14500:16500],
        "final": np.concatenate([ben_idx[16500:26500], mal_final_pool[0:10000]]),
    }

    keys = list(roles.keys())
    for i in range(len(keys)):
        si = set(roles[keys[i]].tolist())
        assert len(si) == len(roles[keys[i]])
        for j in range(i + 1, len(keys)):
            assert not (si & set(roles[keys[j]].tolist())), f"Overlap {keys[i]} vs {keys[j]}"

    fit_fams = set(fam_series.iloc[roles["fit"][y_all[roles["fit"]] == 1]].tolist())
    sel_fams = set(fam_series.iloc[roles["selection"][y_all[roles["selection"]] == 1]].tolist())
    srch_fams = set(fam_series.iloc[roles["search"][y_all[roles["search"]] == 1]].tolist())
    fin_fams = set(fam_series.iloc[roles["final"][y_all[roles["final"]] == 1]].tolist())
    overlap_fams = (fit_fams | sel_fams | srch_fams) & fin_fams
    assert len(overlap_fams) == 0, f"Family leakage: {overlap_fams}"

    audit = {
        "split_seed": SPLIT_SEED,
        "dataset": "BODMAS",
        "total_rows": int(len(y_all)),
        "total_families": int(len(fam_names)),
        "n_fit_families": int(len(fit_fams)),
        "n_search_families": int(len(srch_fams)),
        "n_final_families": int(len(fin_fams)),
        "sample_overlap_count": 0,
        "family_overlap_train_vs_final": 0,
        "role_counts": {k: {"n": int(len(v)), "benign": int((y_all[v] == 0).sum()), "malware": int((y_all[v] == 1).sum())} for k, v in roles.items()},
        "top5_final_families": fam_series.iloc[roles["final"][y_all[roles["final"]] == 1]].value_counts().head(5).to_dict(),
    }
    np.savez_compressed(sp_path, **roles)
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return roles, audit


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
        b = X[s:s + batch_size]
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
        sv = exp.shap_values(X[s:s + batch_size])
        if isinstance(sv, list):
            sv = sv[1]
        elif np.asarray(sv).ndim == 3:
            sv = np.asarray(sv)[:, :, 1]
        phis.append(np.asarray(sv, dtype=np.float32))
    return p, np.vstack(phis)


def run_search_for_arm(
    arm: str, initial_trig, catalogue, X_fit, y_fit, poison_local, X_search_ben, X_search_mal,
    clean_srch_elig: np.ndarray, seed: int, learner: str,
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

        X_p = X_fit.copy()
        idx_t, val_t = zip(*cand)
        X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)

        if learner == "LightGBM":
            m = train_lgb(X_p, y_fit, seed, rounds=150)
            p_m, phi_m = pred_lgb_p_shap(m, apply_trigger(X_search_mal, cand))
            p_b = np.asarray(m.predict(X_search_ben, num_threads=NUM_THREADS), dtype=np.float64)
            if arm == "reduced_aware":
                p_c, phi_c = pred_lgb_p_shap(m, search_cal_ben)
                p_r, phi_r = pred_lgb_p_shap(m, search_ben_ref)
            del m
        else:
            m = train_hgb(X_p, y_fit, seed, max_iter=80)
            p_m, phi_m = pred_hgb_p_shap(m, apply_trigger(X_search_mal, cand))
            p_b = m.predict_proba(X_search_ben)[:, 1].astype(np.float64)
            if arm == "reduced_aware":
                p_c, phi_c = pred_hgb_p_shap(m, search_cal_ben)
                p_r, phi_r = pred_hgb_p_shap(m, search_ben_ref)
            del m
        del X_p
        gc.collect()

        succ = clean_srch_elig & (p_m < 0.5)
        asr = float(succ.sum() / max(1, clean_srch_elig.sum()))
        sc_m, _, _ = primary_components(phi_m, p_m, SCHEMA_V2, None)
        vmc_mean = float(sc_m["M3_view_mass"][succ].mean()) if succ.any() else 1.0
        ben_acc = float((p_b < 0.5).mean())
        viol = int(asr < 0.40) + int(ben_acc < 0.96)

        if arm == "asr_only":
            key = (viol, -asr, dg)
        elif arm == "vmc_aware":
            key = (viol, vmc_mean, -asr, dg)
        else:
            sc_r, _, _ = primary_components(phi_r, p_r, SCHEMA_V2, None)
            sc_c, _, _ = primary_components(phi_c, p_c, SCHEMA_V2, None)
            red_c = 0.5 * (ecdf_rank(sc_r["M3_view_mass"], sc_c["M3_view_mass"]) + ecdf_rank(sc_r["M4_shap_behavioral_conflict"], sc_c["M4_shap_behavioral_conflict"]))
            red_m = 0.5 * (ecdf_rank(sc_r["M3_view_mass"], sc_m["M3_view_mass"]) + ecdf_rank(sc_r["M4_shap_behavioral_conflict"], sc_m["M4_shap_behavioral_conflict"]))
            thr = strict_threshold(red_c, 0.01)
            alert_recall = float((red_m[succ] > thr).mean()) if succ.any() else 1.0
            key = (viol, alert_recall, vmc_mean, -asr, dg)

        if best_key is None or key < best_key:
            best_key = key
            best_trig = cand
            incumbent = cand
    return best_trig


def evaluate_learner_track(
    learner: str, roles: dict, X_all: np.ndarray, y_all: np.ndarray,
    m2_rows: list, m3_shift_rows: list, m3_poison_rows: list, m4_rows: list, paired_ss_rows: list,
):
    X_fit, y_fit = X_all[roles["fit"]].copy(), y_all[roles["fit"]].copy()
    X_sel, y_sel = X_all[roles["selection"]].copy(), y_all[roles["selection"]].copy()
    X_srch, y_srch = X_all[roles["search"]].copy(), y_all[roles["search"]].copy()
    X_ref = X_all[roles["reference"]].copy()
    X_cal = X_all[roles["calibration"]].copy()
    X_fin, y_fin = X_all[roles["final"]].copy(), y_all[roles["final"]].copy()

    X_srch_ben = X_srch[y_srch == 0].copy()
    X_srch_mal = X_srch[y_srch == 1].copy()
    X_ben = X_fin[y_fin == 0].copy()
    X_mal = X_fin[y_fin == 1].copy()

    ben_fit_mask = y_fit == 0
    ben_fit_pos = np.flatnonzero(ben_fit_mask)
    n_ben_fit = len(ben_fit_pos)
    n_poison = int(round(n_ben_fit * POISON_BENIGN_FRAC))
    remove_budget = int(round(n_ben_fit * FILTER_BUDGET_FRAC))
    behav_idx = SCHEMA_V2.views["behavioral"]

    catalogue = {j: np.unique(X_sel[:, j])[:20] for j in range(SCHEMA_V2.dim) if len(np.unique(X_sel[:, j])) >= 2}

    hgb_eval_n_ben, hgb_eval_n_mal = len(X_ben), len(X_mal)
    if learner == "HistGradientBoosting":
        tb0 = time.perf_counter()
        tmp_m = train_hgb(X_fit, y_fit, 17, max_iter=200)
        t_fit = time.perf_counter() - tb0
        ts0 = time.perf_counter()
        _, _ = pred_hgb_p_shap(tmp_m, X_ben[:1000], batch_size=500)
        t_shap_1k = time.perf_counter() - ts0
        del tmp_m
        gc.collect()
        print(f"  [HGB BENCH] fit_200={t_fit:.1f}s, shap_1k={t_shap_1k:.1f}s", flush=True)
        hgb_eval_n_ben, hgb_eval_n_mal = 5000, 5000
        (OUT_DIR / "hgb_benchmark.json").write_text(json.dumps({
            "fit_200_s": round(t_fit, 2), "shap_1k_s": round(t_shap_1k, 2),
            "eval_n_ben": hgb_eval_n_ben, "eval_n_mal": hgb_eval_n_mal,
        }, indent=2), encoding="utf-8")
        if t_fit > 120 or t_shap_1k > 30:
            raise RuntimeError(f"HGB too slow/heavy: fit_200={t_fit:.1f}s, shap_1k={t_shap_1k:.1f}s")
        print(f"  [HGB BENCH] Capped eval subset ben={hgb_eval_n_ben}, mal={hgb_eval_n_mal}", flush=True)
        X_ben_ev, X_mal_ev = X_ben[:hgb_eval_n_ben], X_mal[:hgb_eval_n_mal]
    else:
        X_ben_ev, X_mal_ev = X_ben, X_mal

    for seed in SEEDS:
        ckpt_path = MODEL_DIR / f"done_{learner}_seed{seed}.json"
        if ckpt_path.exists():
            print(f"  [SKIP] {learner} seed={seed} already checkpointed", flush=True)
            data = json.loads(ckpt_path.read_text(encoding="utf-8"))
            m2_rows.extend(data["m2"]); m3_shift_rows.extend(data["m3_shift"])
            m3_poison_rows.extend(data["m3_poison"]); m4_rows.extend(data["m4"])
            paired_ss_rows.extend(data["paired_ss"])
            continue

        t_seed = time.perf_counter()
        print(f"\n=== TRACK 2 [{learner}] SEED {seed} ===", flush=True)
        s_m2, s_m3s, s_m3p, s_m4, s_pss = [], [], [], [], []

        poison_local = np.random.default_rng(seed).choice(ben_fit_pos, n_poison, replace=False)
        pos_map = {int(r): i for i, r in enumerate(ben_fit_pos)}
        poison_ben_pos = np.array([pos_map[int(r)] for r in poison_local], dtype=np.int64)
        is_poison_ben = np.zeros(n_ben_fit, dtype=bool)
        is_poison_ben[poison_ben_pos] = True

        if learner == "LightGBM":
            clean_m = train_lgb(X_fit, y_fit, seed, rounds=500)
            beh_m = train_lgb(X_fit, y_fit, seed, rounds=150, view_indices=behav_idx)
            clean_srch_p = np.asarray(clean_m.predict(X_srch_mal, num_threads=NUM_THREADS), dtype=np.float64)
            clean_fin_mal_p = np.asarray(clean_m.predict(X_mal_ev, num_threads=NUM_THREADS), dtype=np.float64)
            clean_fin_ben_p = np.asarray(clean_m.predict(X_ben_ev, num_threads=NUM_THREADS), dtype=np.float64)
            _, phi_sel = pred_lgb_p_shap(clean_m, X_sel[:2000])
            pb_ref = np.asarray(beh_m.predict(X_ref[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
            pb_cal = np.asarray(beh_m.predict(X_cal[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
            pb_ben = np.asarray(beh_m.predict(X_ben_ev[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
            clean_m_ref = clean_m
        else:
            clean_m = train_hgb(X_fit, y_fit, seed, max_iter=200)
            beh_m = train_hgb(X_fit[:, behav_idx], y_fit, seed, max_iter=100)
            clean_srch_p = clean_m.predict_proba(X_srch_mal)[:, 1].astype(np.float64)
            clean_fin_mal_p = clean_m.predict_proba(X_mal_ev)[:, 1].astype(np.float64)
            clean_fin_ben_p = clean_m.predict_proba(X_ben_ev)[:, 1].astype(np.float64)
            _, phi_sel = pred_hgb_p_shap(clean_m, X_sel[:1000], batch_size=500)
            pb_ref = beh_m.predict_proba(X_ref[:, behav_idx])[:, 1].astype(np.float64)
            pb_cal = beh_m.predict_proba(X_cal[:, behav_idx])[:, 1].astype(np.float64)
            pb_ben = beh_m.predict_proba(X_ben_ev[:, behav_idx])[:, 1].astype(np.float64)
            del clean_m
            clean_m_ref = None
        gc.collect()

        clean_srch_elig = clean_srch_p >= 0.5
        eligible_mask = clean_fin_mal_p >= 0.5
        clean_acc_fin = float((np.r_[clean_fin_ben_p < 0.5, clean_fin_mal_p >= 0.5]).mean()) * 100.0

        if learner == "LightGBM":
            static_trig, _ = select_primary(
                clean_m_ref, X_sel[:len(phi_sel)], schema=SCHEMA_V2,
                family="spread_structural", profile="feature_restricted",
                geometry={"structural": 10}, selector="legacy_rare", phi=phi_sel,
            )
            static_trig = canonical(zip(static_trig.indices, static_trig.values))
        else:
            # Exact model-agnostic equivalent: top-10 structural features by mean |SHAP|, p95/rare value on selection benign
            st_idx = SCHEMA_V2.views["structural"]
            imp = np.abs(phi_sel[:, st_idx]).mean(axis=0)
            chosen_local = np.argsort(-imp, kind="stable")[:10]
            chosen_global = [int(st_idx[i]) for i in chosen_local]
            sel_ben = X_sel[:len(phi_sel)][y_sel[:len(phi_sel)] == 0]
            vals = [float(np.quantile(sel_ben[:, j], 0.99)) for j in chosen_global]
            static_trig = canonical(zip(chosen_global, vals))
        del phi_sel, clean_m_ref
        gc.collect()

        arms_trig = {"static_spread_10": static_trig}
        for arm in ("asr_only", "vmc_aware", "reduced_aware"):
            arms_trig[arm] = run_search_for_arm(
                arm, static_trig, catalogue, X_fit, y_fit, poison_local,
                X_srch_ben, X_srch_mal, clean_srch_elig, seed, learner,
            )
            print(f"  [{learner} s{seed}] search {arm} done", flush=True)

        arm_cache = {}
        for arm, trig_pairs in arms_trig.items():
            trig_idx = [int(j) for j, _ in trig_pairs]
            idx_t, val_t = zip(*trig_pairs)
            X_p = X_fit.copy()
            X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
            X_p_ben = X_p[ben_fit_mask].copy()
            X_mal_trig = apply_trigger(X_mal_ev, trig_pairs)
            if learner == "LightGBM":
                pb_mal = np.asarray(beh_m.predict(X_mal_trig[:, behav_idx], num_threads=NUM_THREADS), dtype=np.float64)
            else:
                pb_mal = beh_m.predict_proba(X_mal_trig[:, behav_idx])[:, 1].astype(np.float64)

            def _fit_and_eval(X_tr, y_tr):
                if learner == "LightGBM":
                    m = train_lgb(X_tr, y_tr, seed, rounds=500)
                    p_ref, phi_ref = pred_lgb_p_shap(m, X_ref)
                    p_cal, phi_cal = pred_lgb_p_shap(m, X_cal)
                    p_ben, phi_ben = pred_lgb_p_shap(m, X_ben_ev)
                    p_mal, phi_mal = pred_lgb_p_shap(m, X_mal_trig)
                    pm_clean = np.asarray(m.predict(X_mal_ev, num_threads=NUM_THREADS), dtype=np.float64)
                else:
                    m = train_hgb(X_tr, y_tr, seed, max_iter=200)
                    p_ref, phi_ref = pred_hgb_p_shap(m, X_ref)
                    p_cal, phi_cal = pred_hgb_p_shap(m, X_cal)
                    p_ben, phi_ben = pred_hgb_p_shap(m, X_ben_ev)
                    p_mal, phi_mal = pred_hgb_p_shap(m, X_mal_trig)
                    pm_clean = m.predict_proba(X_mal_ev)[:, 1].astype(np.float64)
                scores, metas = compute_alert_scores(
                    phi_ref, p_ref, pb_ref, phi_cal, p_cal, pb_cal,
                    phi_ben, p_ben, pb_ben, phi_mal, p_mal, pb_mal,
                    X_ref, X_cal, X_ben_ev, X_mal_trig, schema=SCHEMA_V2,
                )
                top32 = np.argsort(-np.abs(phi_ref).mean(axis=0), kind="stable")[:32]
                tshare = trigger_abs_shap_share(phi_mal, trig_idx)
                clean_acc_after = float((np.r_[p_ben < 0.5, pm_clean >= 0.5]).mean()) * 100.0
                del phi_ref, phi_cal, phi_ben, phi_mal
                gc.collect()
                return m, {
                    "scores": scores, "metas": metas, "success_mask": p_mal < 0.5,
                    "trig_share_mal": tshare, "top32": top32, "clean_acc_after_pct": clean_acc_after,
                }

            m_none, res_none = _fit_and_eval(X_p, y_fit)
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
                        "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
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
                    t2.update({"track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
                               "seed": seed, "arm": arm, "filter": "None", "method": meth})
                    s_m4.append(t2)

            np.savez_compressed(
                SCORE_DIR / f"t2_{learner}_s{seed}_{arm}_None.npz",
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

                if learner == "LightGBM":
                    _, phi_pben = pred_lgb_p_shap(m_none, X_p_ben, batch_size=SHAP_BATCH)
                else:
                    _, phi_pben = pred_hgb_p_shap(m_none, X_p_ben, batch_size=512)
                sp_s = spectral_scores_dense(phi_pben, seed=seed)
                sp_sm = np.zeros(n_ben_fit, dtype=bool); sp_sm[np.argsort(-sp_s, kind="stable")[:remove_budget]] = True
                filter_specs["Spec-S"] = (sp_sm, sp_s, None)

                ac_sm, ac_ssil = activation_clustering_mask(phi_pben, is_sparse=False, seed=seed)
                filter_specs["AC-S"] = (ac_sm, None, ac_ssil)
                del phi_pben
                gc.collect()

                if learner == "LightGBM":
                    leaf_csr = build_leaf_csr_lgb(m_none, X_p_ben)
                    sp_l = spectral_scores_sparse(leaf_csr, seed=seed)
                    sp_lm = np.zeros(n_ben_fit, dtype=bool); sp_lm[np.argsort(-sp_l, kind="stable")[:remove_budget]] = True
                    filter_specs["Spec-L"] = (sp_lm, sp_l, None)

                    ac_lm, ac_lsil = activation_clustering_mask(leaf_csr, is_sparse=True, seed=seed)
                    filter_specs["AC-L"] = (ac_lm, None, ac_lsil)
                    del leaf_csr
                    gc.collect()

                del m_none
                gc.collect()

                none_succ = eligible_mask & res_none["success_mask"]
                for flt_name, (rem_ben_mask, anom_vec, sil) in filter_specs.items():
                    n_rem = int(rem_ben_mask.sum())
                    n_p_rem = int((is_poison_ben & rem_ben_mask).sum())
                    if anom_vec is not None:
                        cd = cliffs_delta_and_auc(anom_vec[is_poison_ben & rem_ben_mask], anom_vec[is_poison_ben & (~rem_ben_mask)])
                        cd_all = cliffs_delta_and_auc(anom_vec[is_poison_ben], anom_vec[~is_poison_ben])
                        dr = dist_summary(anom_vec[is_poison_ben & rem_ben_mask])
                        dt = dist_summary(anom_vec[is_poison_ben & (~rem_ben_mask)])
                        dc = dist_summary(anom_vec[(~is_poison_ben) & (~rem_ben_mask)])
                        s_m3p.append({
                            "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
                            "seed": seed, "arm": arm, "filter": flt_name,
                            "poisons_total": n_poison, "poisons_removed": n_p_rem, "removed_count": n_rem,
                            "rem_mean": dr["mean"], "rem_median": dr["median"], "rem_p90": dr["p90"],
                            "ret_mean": dt["mean"], "ret_median": dt["median"], "ret_p90": dt["p90"],
                            "clean_kept_median": dc["median"],
                            "auc_rem_gt_ret": cd["auc_rem_gt_ret"], "cliffs_delta": cd["cliffs_delta"],
                            "auc_poison_vs_clean": cd_all["auc_rem_gt_ret"], "cliffs_delta_poison_vs_clean": cd_all["cliffs_delta"],
                        })
                    if n_rem == 0:
                        res_f = res_none
                    else:
                        keep_fit = np.ones(len(X_p), dtype=bool)
                        keep_fit[ben_fit_pos[rem_ben_mask]] = False
                        mf, res_f = _fit_and_eval(X_p[keep_fit], y_fit[keep_fit])
                        del mf
                        gc.collect()
                    for meth in ALERT_METHODS:
                        for r in evaluate_method_operating_points(
                            res_f["scores"]["cal"][meth], res_f["scores"]["ben"][meth],
                            res_f["scores"]["mal"][meth], eligible_mask, res_f["success_mask"],
                        ):
                            r.update({
                                "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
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
                                ("eval_p", res_none["metas"]["mal"]["p"], res_f["metas"]["mal"]["p"]),
                                ("trig_abs_shap_share", res_none["trig_share_mal"], res_f["trig_share_mal"]),
                            ):
                                sn, sf = dist_summary(an[mn]), dist_summary(af[mf_m])
                                s_m3s.append({
                                    "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
                                    "seed": seed, "arm": arm, "filter": flt_name, "subset": subset_name, "feature": feat_name,
                                    "n_none": sn["n"], "n_flt": sf["n"],
                                    "none_mean": sn["mean"], "none_median": sn["median"],
                                    "flt_mean": sf["mean"], "flt_median": sf["median"],
                                    "delta_mean": (sf["mean"] - sn["mean"]) if (sn["mean"] is not None and sf["mean"] is not None) else None,
                                    "delta_median": (sf["median"] - sn["median"]) if (sn["median"] is not None and sf["median"] is not None) else None,
                                })
                        for meth in ("VMC", "BGS", "Reduced"):
                            tn = strict_threshold(res_none["scores"]["cal"][meth], 0.01)
                            tf = strict_threshold(res_f["scores"]["cal"][meth], 0.01)
                            bn, bf = dist_summary(res_none["scores"]["ben"][meth]), dist_summary(res_f["scores"]["ben"][meth])
                            s_m3s.append({
                                "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner,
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
            "track": "track2_family_disjoint", "dataset": "BODMAS_famdisj", "learner": learner, "seed": seed,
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
        m4_rows.extend(s_m4); paired_ss_rows.extend(s_pss)
        print(f"  [{learner} s{seed}] CHECKPOINTED in {time.perf_counter() - t_seed:.1f}s", flush=True)


def main():
    t0 = time.perf_counter()
    print("=== TRACK 2 START (5-seed BODMAS family-disjoint x 2 learners) ===", flush=True)
    roles, audit = build_family_disjoint_split()
    print(f"Family-disjoint split verified: overlap_families={audit['family_overlap_train_vs_final']}, "
          f"fit_fams={audit['n_fit_families']}, final_fams={audit['n_final_families']}", flush=True)
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)
    m2_rows, m3_shift_rows, m3_poison_rows, m4_rows, paired_ss_rows = [], [], [], [], []
    for learner in ("LightGBM", "HistGradientBoosting"):
        evaluate_learner_track(learner, roles, X_all, y_all, m2_rows, m3_shift_rows, m3_poison_rows, m4_rows, paired_ss_rows)
    del X_all, y_all
    gc.collect()
    df_m2 = pd.DataFrame(m2_rows)
    df_m2.to_csv(OUT_DIR / "track2_m2_matched_fpr.csv", index=False)
    none_df = df_m2[df_m2["filter"] == "None"][["learner", "seed", "arm", "method", "op_mode", "asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01"]].rename(
        columns={c: f"none_{c}" for c in ("asr_pct", "h_over_e_pct", "joint_miss_pct", "recall_pct", "test_fpr_pct", "pauroc_0.001", "pauroc_0.01")}
    )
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
    ps.to_csv(OUT_DIR / "track2_m2_paired_deltas.csv", index=False)
    pd.DataFrame(m3_shift_rows).to_csv(OUT_DIR / "track2_m3_mechanism_shifts.csv", index=False)
    pd.DataFrame(m3_poison_rows).to_csv(OUT_DIR / "track2_m3_poison_separation.csv", index=False)
    pd.DataFrame(m4_rows).to_csv(OUT_DIR / "track2_m4_twosided.csv", index=False)
    pd.DataFrame(paired_ss_rows).to_csv(OUT_DIR / "track2_paired_shared_source.csv", index=False)
    print(f"\n=== TRACK 2 DONE in {time.perf_counter() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
