import csv
import gc
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import LinearOperator, svds
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from sklearn.utils.extmath import randomized_svd

import os
REPO = Path(os.environ.get("XSENTINEL_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(REPO / "src"))

from xsentinel.revision.training_filters import random_removal_control

EXP3_DIR = REPO / "jstis_rev_2026_11_22/outputs/exp3_bodmas_adaptive"
OUT_DIR = REPO / "jstis_rev_2026_11_22/outputs/exp2_training_sanitization"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43)
ATTACKS = ("static_spread_10", "reduced_aware")
BUDGET_FRAC = 0.05  # 5% of 25,000 benign fit = 1,250
BASE_LGB_PARAMS = {
    "objective": "binary",
    "num_leaves": 64,
    "learning_rate": 0.05,
    "max_bin": 255,
    "feature_fraction": 0.9,
    "bagging_fraction": 0.9,
    "bagging_freq": 1,
    "num_threads": 8,
    "verbosity": -1,
    "deterministic": True,
    "force_col_wise": True,
}


def train_lgb(X, y, path: Path, seed: int, rounds: int = 500):
    if path.exists():
        return lgb.Booster(model_file=str(path))
    params = dict(BASE_LGB_PARAMS)
    params.update(seed=seed, data_random_seed=seed, feature_fraction_seed=seed, bagging_seed=seed)
    ds = lgb.Dataset(X, label=y, free_raw_data=True)
    model = lgb.train(params, ds, num_boost_round=rounds)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_to_string(), encoding="utf-8")
    del ds
    gc.collect()
    return model


def apply_trigger(X, trigger_pairs):
    out = X.copy()
    idx, val = zip(*trigger_pairs)
    out[:, list(idx)] = np.asarray(val, dtype=np.float32)
    return out


def compute_shap(model, X, batch_size=2048):
    parts = []
    for s in range(0, len(X), batch_size):
        c = np.asarray(model.predict(X[s:s + batch_size], pred_contrib=True, num_threads=8), dtype=np.float32)[:, :-1]
        parts.append(c)
    return np.vstack(parts)


def build_centered_leaf_op(leaf_csr: sparse.csr_matrix):
    n, d = leaf_csr.shape
    mu = np.asarray(leaf_csr.mean(axis=0), dtype=np.float64).ravel()

    def matvec(v):
        v = np.asarray(v, dtype=np.float64)
        return leaf_csr.dot(v) - float(np.dot(mu, v))

    def matmat(V):
        V = np.asarray(V, dtype=np.float64)
        return leaf_csr.dot(V) - np.outer(np.ones(n, dtype=np.float64), mu @ V)

    def rmatvec(u):
        u = np.asarray(u, dtype=np.float64)
        return leaf_csr.T.dot(u) - float(u.sum()) * mu

    def rmatmat(U):
        U = np.asarray(U, dtype=np.float64)
        return leaf_csr.T.dot(U) - np.outer(mu, U.sum(axis=0))

    return LinearOperator(
        shape=(n, d),
        dtype=np.float64,
        matvec=matvec,
        matmat=matmat,
        rmatvec=rmatvec,
        rmatmat=rmatmat,
    )


def build_leaf_csr(model: lgb.Booster, X_ben: np.ndarray) -> sparse.csr_matrix:
    leaf_ids = np.asarray(model.predict(X_ben, pred_leaf=True, num_threads=8), dtype=np.int32)
    n, n_trees = leaf_ids.shape
    max_leaves = int(leaf_ids.max()) + 1
    offsets = (np.arange(n_trees, dtype=np.int32) * max_leaves)[None, :]
    cols = (leaf_ids + offsets).ravel()
    rows = np.repeat(np.arange(n, dtype=np.int32), n_trees)
    data = np.ones(len(cols), dtype=np.float32)
    return sparse.csr_matrix((data, (rows, cols)), shape=(n, n_trees * max_leaves), dtype=np.float32)


def main():
    t_start = time.perf_counter()
    sp = np.load(EXP3_DIR / "split_indices.npz", allow_pickle=False)
    fit_idx = sp["fit"]
    final_idx = sp["final"]

    with np.load(REPO / "data/public/bodmas/bodmas.npz", allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    X_fit, y_fit = X_all[fit_idx].copy(), y_all[fit_idx].copy()
    X_final, y_final = X_all[final_idx].copy(), y_all[final_idx].copy()
    del X_all, y_all
    gc.collect()

    ben_fit_mask = y_fit == 0
    ben_fit_positions = np.flatnonzero(ben_fit_mask)  # 0..24999
    n_ben_fit = len(ben_fit_positions)
    remove_budget = int(round(n_ben_fit * BUDGET_FRAC))  # 1,250
    X_final_mal = X_final[y_final == 1]

    all_rows = []
    METHOD_ORDER = (
        "IF_Top32_SHAP",
        "Spectral_SHAP_All",
        "Spectral_SHAP_Top32",
        "Spectral_LeafIndex",
        "ActClust_SHAP_SmallCluster",
        "ActClust_SHAP_Top5pct",
        "ActClust_Leaf_SmallCluster",
        "ActClust_Leaf_Top5pct",
        "Random_Control_5pct",
    )

    for seed in SEEDS:
        seed_exp3 = EXP3_DIR / f"seed_{seed}"
        seed_out = OUT_DIR / f"seed_{seed}"
        seed_out.mkdir(parents=True, exist_ok=True)

        poison_local = np.load(seed_exp3 / "poison_local_indices.npy")
        poison_set = set(poison_local.tolist())
        locked = json.loads((seed_exp3 / "LOCKED_ARMS.json").read_text(encoding="utf-8"))

        clean_model = lgb.Booster(model_file=str(seed_exp3 / "clean.txt"))
        clean_final_mal_p = np.asarray(clean_model.predict(X_final_mal, num_threads=8))
        eligible_mask = clean_final_mal_p >= 0.5
        n_eligible = int(eligible_mask.sum())
        del clean_model
        gc.collect()

        for atk in ATTACKS:
            cell_dir = seed_out / atk
            cell_dir.mkdir(parents=True, exist_ok=True)
            print(f"\n=== EXP 2 CELL: seed={seed}, attack={atk} ===", flush=True)

            fp = locked[atk]["fingerprint"]
            trig_pairs = [tuple(p) for p in locked[atk]["trigger"]]
            idx_t, val_t = zip(*trig_pairs)

            # Build exact poisoned fit matrix
            X_p = X_fit.copy()
            X_p[np.ix_(poison_local, list(idx_t))] = np.asarray(val_t, dtype=np.float32)
            X_p_ben = X_p[ben_fit_mask]

            # Load locked poisoned model
            pois_model = lgb.Booster(model_file=str(seed_exp3 / "candidates" / fp / "model.txt"))
            xt_final_mal = apply_trigger(X_final_mal, trig_pairs)

            p_pre_final = np.asarray(pois_model.predict(X_final, num_threads=8))
            p_pre_trig = np.asarray(pois_model.predict(xt_final_mal, num_threads=8))
            clean_acc_before = 100.0 * float(np.mean((p_pre_final >= 0.5) == y_final))
            pre_asr = 100.0 * float(np.mean(p_pre_trig[eligible_mask] < 0.5))

            # Compute representations on 25,000 benign-labeled fit records
            t0 = time.perf_counter()
            Phi_b = compute_shap(pois_model, X_p_ben)  # (25000, 2381) float32
            top32_idx = np.argsort(-np.abs(Phi_b).mean(axis=0), kind="stable")[:32]
            Phi_top32 = Phi_b[:, top32_idx].astype(np.float64)
            Leaf_b = build_leaf_csr(pois_model, X_p_ben)
            repr_s = time.perf_counter() - t0
            print(f"  Representations ready in {repr_s:.1f}s (Phi={Phi_b.shape}, Leaf={Leaf_b.shape}, nnz={Leaf_b.nnz})", flush=True)
            del pois_model
            gc.collect()

            # Compute removal index sets (local positions inside 0..24999 = ben_fit_positions)
            selections = {}
            silhouettes = {}

            # 1. IF_Top32_SHAP
            t1 = time.perf_counter()
            iso = IsolationForest(n_estimators=200, max_samples=256, max_features=1.0, random_state=seed, n_jobs=8)
            iso.fit(Phi_top32)
            if_scores = -iso.score_samples(Phi_top32)
            selections["IF_Top32_SHAP"] = (np.argsort(-if_scores, kind="stable")[:remove_budget], time.perf_counter() - t1)

            # 2. Spectral_SHAP_All
            t1 = time.perf_counter()
            Phi_c = (Phi_b - Phi_b.mean(axis=0, keepdims=True)).astype(np.float32)
            U1, S1, Vt1 = randomized_svd(Phi_c, n_components=1, n_iter=5, random_state=seed)
            proj1 = Phi_c @ Vt1[0]
            spec_all_scores = proj1.astype(np.float64) ** 2
            selections["Spectral_SHAP_All"] = (np.argsort(-spec_all_scores, kind="stable")[:remove_budget], time.perf_counter() - t1)

            # 3. Spectral_SHAP_Top32
            t1 = time.perf_counter()
            Phi_t32_c = Phi_top32 - Phi_top32.mean(axis=0, keepdims=True)
            _, _, Vt32 = randomized_svd(Phi_t32_c, n_components=1, n_iter=5, random_state=seed)
            spec_t32_scores = (Phi_t32_c @ Vt32[0]) ** 2
            selections["Spectral_SHAP_Top32"] = (np.argsort(-spec_t32_scores, kind="stable")[:remove_budget], time.perf_counter() - t1)

            # 4. Spectral_LeafIndex
            t1 = time.perf_counter()
            leaf_op = build_centered_leaf_op(Leaf_b)
            ul1, sl1, vtl1 = svds(leaf_op, k=1, rng=np.random.default_rng(seed))
            proj_leaf1 = leaf_op.matvec(vtl1[0])
            assert np.allclose(proj_leaf1, ul1[:, 0] * sl1[0], atol=1e-4), "Leaf SVD projection mismatch"
            spec_leaf_scores = proj_leaf1 ** 2
            selections["Spectral_LeafIndex"] = (np.argsort(-spec_leaf_scores, kind="stable")[:remove_budget], time.perf_counter() - t1)

            # 5. ActClust_SHAP (10D SVD + KMeans k=2)
            t1 = time.perf_counter()
            Us, Ss, _ = randomized_svd(Phi_c, n_components=10, n_iter=5, random_state=seed)
            Z_shap = Us * Ss
            km_shap = KMeans(n_clusters=2, n_init=10, random_state=seed).fit(Z_shap)
            labels_s = km_shap.labels_
            sil_s = float(silhouette_score(Z_shap, labels_s, sample_size=min(5000, n_ben_fit), random_state=seed))
            c0_s, c1_s = int((labels_s == 0).sum()), int((labels_s == 1).sum())
            small_lbl_s = 0 if c0_s <= c1_s else 1
            maj_lbl_s = 1 - small_lbl_s
            dt_acs = time.perf_counter() - t1
            silhouettes["ActClust_SHAP_SmallCluster"] = sil_s
            silhouettes["ActClust_SHAP_Top5pct"] = sil_s
            selections["ActClust_SHAP_SmallCluster"] = (np.flatnonzero(labels_s == small_lbl_s), dt_acs)
            dist_s = np.linalg.norm(Z_shap - km_shap.cluster_centers_[maj_lbl_s], axis=1)
            selections["ActClust_SHAP_Top5pct"] = (np.argsort(-dist_s, kind="stable")[:remove_budget], dt_acs)

            del Phi_b, Phi_c, Phi_top32, Phi_t32_c, Us, Ss, Z_shap
            gc.collect()

            # 6. ActClust_LeafIndex (10D sparse centered SVD + KMeans k=2)
            t1 = time.perf_counter()
            Ul, Sl, _ = svds(leaf_op, k=10, rng=np.random.default_rng(seed))
            order_desc = np.argsort(-Sl)
            Z_leaf = Ul[:, order_desc] * Sl[order_desc]
            km_leaf = KMeans(n_clusters=2, n_init=10, random_state=seed).fit(Z_leaf)
            labels_l = km_leaf.labels_
            sil_l = float(silhouette_score(Z_leaf, labels_l, sample_size=min(5000, n_ben_fit), random_state=seed))
            c0_l, c1_l = int((labels_l == 0).sum()), int((labels_l == 1).sum())
            small_lbl_l = 0 if c0_l <= c1_l else 1
            maj_lbl_l = 1 - small_lbl_l
            dt_acl = time.perf_counter() - t1
            silhouettes["ActClust_Leaf_SmallCluster"] = sil_l
            silhouettes["ActClust_Leaf_Top5pct"] = sil_l
            selections["ActClust_Leaf_SmallCluster"] = (np.flatnonzero(labels_l == small_lbl_l), dt_acl)
            dist_l = np.linalg.norm(Z_leaf - km_leaf.cluster_centers_[maj_lbl_l], axis=1)
            selections["ActClust_Leaf_Top5pct"] = (np.argsort(-dist_l, kind="stable")[:remove_budget], dt_acl)

            del Leaf_b, leaf_op, Ul, Sl, Z_leaf
            gc.collect()

            # 7. Random_Control_5pct
            t1 = time.perf_counter()
            rand_rem = random_removal_control(np.arange(n_ben_fit), remove_budget)
            selections["Random_Control_5pct"] = (rand_rem, time.perf_counter() - t1)

            # Retrain and evaluate on held-out Final
            for method in METHOD_ORDER:
                rem_local_ben, filter_s = selections[method]
                rem_fit_idx = ben_fit_positions[rem_local_ben]
                res_json_p = cell_dir / f"{method}.json"
                if res_json_p.exists():
                    row = json.loads(res_json_p.read_text(encoding="utf-8"))
                    all_rows.append(row)
                    print(f"  [CACHE] {method:28s} rem={row['removed_count']} pois_rem={row['poisons_removed']} "
                          f"postASR={row['post_asr_pct']:.2f}%", flush=True)
                    continue

                t_fit = time.perf_counter()
                keep = np.ones(len(y_fit), dtype=bool)
                keep[rem_fit_idx] = False
                retrained = train_lgb(X_p[keep], y_fit[keep], cell_dir / f"{method}.txt", seed, rounds=500)
                p_post_final = np.asarray(retrained.predict(X_final, num_threads=8))
                p_post_trig = np.asarray(retrained.predict(xt_final_mal, num_threads=8))
                clean_acc_after = 100.0 * float(np.mean((p_post_final >= 0.5) == y_final))
                post_asr = 100.0 * float(np.mean(p_post_trig[eligible_mask] < 0.5))

                pois_rem = int(sum(1 for idx in rem_fit_idx.tolist() if idx in poison_set))
                rem_cnt = int(len(rem_fit_idx))
                row = {
                    "seed": seed,
                    "attack": atk,
                    "method": method,
                    "removed_count": rem_cnt,
                    "poisons_total": len(poison_local),
                    "poisons_removed": pois_rem,
                    "poison_recall_pct": round(100.0 * pois_rem / len(poison_local), 2),
                    "poison_precision_pct": round(100.0 * pois_rem / rem_cnt, 2) if rem_cnt > 0 else 0.0,
                    "clean_benign_removed": rem_cnt - pois_rem,
                    "eligible_n": n_eligible,
                    "pre_asr_pct": round(pre_asr, 2),
                    "post_asr_pct": round(post_asr, 2),
                    "asr_drop_pp": round(pre_asr - post_asr, 2),
                    "clean_acc_before_pct": round(clean_acc_before, 2),
                    "clean_acc_after_pct": round(clean_acc_after, 2),
                    "clean_acc_delta_pp": round(clean_acc_after - clean_acc_before, 2),
                    "silhouette_score": round(silhouettes[method], 4) if method in silhouettes else "",
                    "filter_s": round(filter_s, 2),
                    "retrain_eval_s": round(time.perf_counter() - t_fit, 2),
                }
                res_json_p.write_text(json.dumps(row, indent=2), encoding="utf-8")
                all_rows.append(row)
                print(f"  [{method:28s}] rem={rem_cnt:5d} pois_rem={pois_rem:4d} ({row['poison_recall_pct']:5.1f}%) "
                      f"preASR={pre_asr:5.2f}% -> postASR={post_asr:5.2f}% (acc={clean_acc_after:5.2f}%) "
                      f"[{row['retrain_eval_s']:.1f}s]", flush=True)
                del retrained
                gc.collect()

            del X_p, X_p_ben, xt_final_mal
            gc.collect()

    with (OUT_DIR / "per_seed_sanitization.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    macro_rows = []
    for atk in ATTACKS:
        for method in METHOD_ORDER:
            sub = [r for r in all_rows if r["attack"] == atk and r["method"] == method]
            def st(k):
                v = np.array([float(x[k]) for x in sub])
                return round(float(v.mean()), 2), round(float(v.std(ddof=1)), 2)
            rem_m, _ = st("removed_count")
            pr_m, pr_sd = st("poison_recall_pct")
            pp_m, pp_sd = st("poison_precision_pct")
            pre_m, pre_sd = st("pre_asr_pct")
            post_m, post_sd = st("post_asr_pct")
            drop_m, drop_sd = st("asr_drop_pp")
            acc_b, _ = st("clean_acc_before_pct")
            acc_a, acc_sd = st("clean_acc_after_pct")
            sil_vals = [float(x["silhouette_score"]) for x in sub if x["silhouette_score"] != ""]
            macro_rows.append({
                "attack": atk,
                "method": method,
                "mean_removed": rem_m,
                "mean_poisons_removed": round(float(np.mean([x["poisons_removed"] for x in sub])), 1),
                "mean_poison_recall_pct": pr_m,
                "sd_poison_recall_pct": pr_sd,
                "mean_poison_precision_pct": pp_m,
                "mean_pre_asr_pct": pre_m,
                "mean_post_asr_pct": post_m,
                "sd_post_asr_pct": post_sd,
                "mean_asr_drop_pp": drop_m,
                "mean_clean_acc_before_pct": acc_b,
                "mean_clean_acc_after_pct": acc_a,
                "sd_clean_acc_after_pct": acc_sd,
                "mean_silhouette": round(float(np.mean(sil_vals)), 4) if sil_vals else "",
            })

    with (OUT_DIR / "macro_sanitization_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(macro_rows[0].keys()))
        w.writeheader()
        w.writerows(macro_rows)

    (OUT_DIR / "summary.json").write_text(json.dumps({
        "dataset": "BODMAS-50K",
        "seeds": list(SEEDS),
        "attacks": list(ATTACKS),
        "budget_frac": BUDGET_FRAC,
        "elapsed_total_s": round(time.perf_counter() - t_start, 2),
        "macro_summary": macro_rows,
    }, indent=2), encoding="utf-8")

    print(f"\n=== EXP 2 COMPLETE in {time.perf_counter()-t_start:.1f}s ===", flush=True)
    for r in macro_rows:
        print(f"  {r['attack']:17s} | {r['method']:28s} | pois_rec={r['mean_poison_recall_pct']:5.1f}±{r['sd_poison_recall_pct']:4.1f}% | "
              f"preASR={r['mean_pre_asr_pct']:5.2f}% -> postASR={r['mean_post_asr_pct']:5.2f}±{r['sd_post_asr_pct']:4.2f}% | "
              f"acc={r['mean_clean_acc_after_pct']:5.2f}% | sil={r['mean_silhouette']}")


if __name__ == "__main__":
    main()
