import numpy as np
from scipy import sparse
from eval_core import (
    activation_clustering_mask,
    cliffs_delta_and_auc,
    evaluate_method_operating_points,
    evaluate_two_sided,
    if32_scores_and_mask,
    roc_and_pauroc,
    spectral_scores_dense,
    spectral_scores_sparse,
    strict_threshold,
    trigger_abs_shap_share,
    two_sided_thresholds,
)



def test_eval_core():
    rng = np.random.default_rng(42)

    # 1. Exact Joint == ASR - H/E identity & matched FPR strict exceedance
    cal = rng.normal(0.5, 0.1, 2000)
    ben = rng.normal(0.5, 0.1, 10000)
    mal = rng.normal(0.8, 0.1, 1000)
    elig = np.ones(1000, dtype=bool)
    succ = np.arange(1000) < 800
    rows = evaluate_method_operating_points(cal, ben, mal, elig, succ)
    assert len(rows) == 4
    for r in rows:
        assert abs(r["joint_miss_pct"] - (r["asr_pct"] - r["h_over_e_pct"])) < 1e-9
        if r["op_mode"].startswith("matched_fpr_"):
            assert r["test_fpr_pct"] <= r["target_fpr"] * 100.0 + 1e-9

    # 2. Two-sided alert detects lower-tail anomaly with high AUROC and controlled FPR
    ref = rng.normal(0.5, 0.1, 500)
    cal2 = rng.normal(0.5, 0.1, 2000)
    ben2 = rng.normal(0.5, 0.1, 10000)
    mal_low = rng.normal(0.1, 0.05, 1000)
    res2 = evaluate_two_sided(ref, cal2, ben2, mal_low, elig, np.ones(1000, dtype=bool), alpha=0.01)
    assert res2["one_sided_auroc"] < 0.05, res2["one_sided_auroc"]
    assert res2["sym_dev_auroc"] > 0.95, res2["sym_dev_auroc"]
    assert res2["split_tail_fpr_pct"] <= 1.6, res2["split_tail_fpr_pct"]
    assert res2["split_tail_recall_pct"] > 95.0, res2["split_tail_recall_pct"]

    # 3. Cliff's delta & trigger share
    cd = cliffs_delta_and_auc(np.array([10.0, 11.0, 12.0]), np.array([1.0, 2.0, 3.0]))
    assert abs(cd["cliffs_delta"] - 1.0) < 1e-9
    phi = np.array([[3.0, -1.0, 6.0], [0.0, 0.0, 0.0]])
    sh = trigger_abs_shap_share(phi, [0, 1])
    assert abs(sh[0] - 0.4) < 1e-9 and sh[1] == 0.0

    # 4. Synthetic dense/sparse minority separation (40 / 1000)
    n, d, k = 1000, 32, 40
    X_d = rng.normal(0.0, 0.2, (n, d)).astype(np.float32)
    X_d[:k, :8] += 5.0
    sp_d = spectral_scores_dense(X_d, seed=17)
    top_k_d = np.argsort(-sp_d)[:k]
    assert len(set(top_k_d) & set(range(k))) == k
    mask_d, sil_d = activation_clustering_mask(X_d, is_sparse=False, seed=17)
    assert int(mask_d[:k].sum()) == k and int(mask_d[k:].sum()) == 0 and sil_d > 0.5

    X_s = np.zeros((n, 64), dtype=np.float32)
    X_s[:k, :8] = 1.0
    for i in range(k, n):
        cols = rng.choice(np.arange(8, 64), 4, replace=False)
        X_s[i, cols] = 1.0
    M_csr = sparse.csr_matrix(X_s)
    sp_s = spectral_scores_sparse(M_csr, seed=17)
    assert len(set(np.argsort(-sp_s)[:k]) & set(range(k))) == k
    mask_s, sil_s = activation_clustering_mask(M_csr, is_sparse=True, seed=17)
    assert int(mask_s[:k].sum()) == k and int(mask_s[k:].sum()) == 0 and sil_s > 0.5

    # 5. IF32 recovers minority
    anom, if_mask = if32_scores_and_mask(X_d, np.arange(d), 50, seed=17)
    assert int(if_mask[:k].sum()) == k and int(if_mask.sum()) == 50

    # 6. pAUROC sanity: perfect separation == 1.0
    p = roc_and_pauroc(np.array([1.0, 2.0]), np.array([0.0, 0.1]), max_fprs=(0.001, 0.01))
    assert p["auroc"] == 1.0 and p["pauroc_0.001"] == 1.0 and p["pauroc_0.01"] == 1.0

    print("ALL_EVAL_CORE_UNIT_TESTS_PASSED")


if __name__ == "__main__":
    test_eval_core()
