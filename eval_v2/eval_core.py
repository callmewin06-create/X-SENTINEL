"""Shared evaluation core for M2 (matched FPR & pAUROC), M3 (mechanism), and M4 (two-sided alerts)."""
from __future__ import annotations

import os

import math
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import LinearOperator, svds
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score, silhouette_score
from sklearn.utils.extmath import randomized_svd

REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
for _src_cand in (REPO / "src", REPO / "research" / "src"):
    if _src_cand.is_dir() and str(_src_cand) not in sys.path:
        sys.path.insert(0, str(_src_cand))

from xsentinel.baselines.raw_feature_outlier import RawFeatureOutlier
from xsentinel.baselines.scores import tadr as x_tadr
from xsentinel.detection.calibration import rank as ecdf_rank
from xsentinel.detection.calibration import threshold as cal_threshold
from xsentinel.detection.components import primary_components
from xsentinel.schema import V2_PRIMARY, get_schema

SCHEMA_V2 = get_schema(V2_PRIMARY)
ALERT_METHODS = ("VMC", "BGS", "Reduced", "Full", "TADR", "Raw_kNN_top32")
MATCHED_FPRS = (0.001, 0.005, 0.008)


def strict_threshold(scores: np.ndarray, fpr: float) -> float:
    """Return threshold such that at most floor(n * fpr) scores are STRICTLY above it."""
    s = np.sort(np.asarray(scores, dtype=np.float64))
    if s.ndim != 1 or len(s) == 0 or not np.isfinite(s).all() or not (0.0 <= fpr < 1.0):
        raise ValueError("Invalid scores or target FPR")
    allowed = math.floor(len(s) * fpr)
    idx = max(0, min(len(s) - 1, len(s) - allowed - 1))
    return float(s[idx])


def two_sided_thresholds(cal_scores: np.ndarray, alpha: float = 0.01) -> Tuple[float, float]:
    """Split-tail thresholds on benign calibration scores (alpha/2 per tail, strict exceedance)."""
    s = np.sort(np.asarray(cal_scores, dtype=np.float64))
    if s.ndim != 1 or len(s) == 0 or not np.isfinite(s).all() or not (0.0 < alpha < 1.0):
        raise ValueError("Invalid calibration scores or alpha")
    n = len(s)
    k = math.floor(n * (alpha / 2.0))
    # Strict < q_low hits at most k samples; strict > q_high hits at most k samples.
    q_low = float(s[min(n - 1, k)])
    q_high = float(s[max(0, n - k - 1)])
    return q_low, q_high


def two_sided_deviation_score(ref_scores: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """Symmetric tail deviation d(s) = |r_ref(s) - 0.5| where r_ref is right-ECDF rank on trusted benign."""
    r = ecdf_rank(ref_scores, scores)
    return np.abs(r - 0.5)


def roc_and_pauroc(pos_scores: np.ndarray, neg_scores: np.ndarray, max_fprs: Sequence[float] = (0.001, 0.01)) -> Dict[str, Optional[float]]:
    """Compute AUROC and normalized trapezoidal partial AUROC over [0, max_fpr] with tied scores grouped."""
    pos = np.asarray(pos_scores, dtype=np.float64)
    neg = np.asarray(neg_scores, dtype=np.float64)
    if len(pos) == 0 or len(neg) == 0:
        out: Dict[str, Optional[float]] = {"auroc": None}
        for mf in max_fprs:
            out[f"pauroc_{mf:g}"] = None
        return out

    y = np.r_[np.ones(len(pos), dtype=np.int8), np.zeros(len(neg), dtype=np.int8)]
    s = np.r_[pos, neg]
    auroc = float(roc_auc_score(y, s))

    # Build empirical ROC grouping tied scores together.
    order = np.argsort(-s, kind="mergesort")
    s_ord = s[order]
    y_ord = y[order]
    distinct = np.r_[np.where(np.diff(s_ord) != 0)[0], len(s_ord) - 1]
    tps = np.cumsum(y_ord)[distinct].astype(np.float64)
    fps = (1 + distinct - np.cumsum(y_ord)[distinct]).astype(np.float64)
    tpr = np.r_[0.0, tps / float(len(pos))]
    fpr = np.r_[0.0, fps / float(len(neg))]

    out = {"auroc": auroc}
    for mf in max_fprs:
        if mf <= 0.0:
            out[f"pauroc_{mf:g}"] = None
            continue
        # Clip ROC curve at x = mf by linear interpolation (matches standard trapezoidal pROC).
        mask = fpr <= mf
        f_sub = fpr[mask]
        t_sub = tpr[mask]
        if f_sub[-1] < mf:
            idx_next = len(f_sub)
            f0, f1 = fpr[idx_next - 1], fpr[idx_next]
            t0, t1 = tpr[idx_next - 1], tpr[idx_next]
            t_interp = t0 + (t1 - t0) * ((mf - f0) / (f1 - f0)) if f1 > f0 else t1
            f_sub = np.r_[f_sub, mf]
            t_sub = np.r_[t_sub, t_interp]
        area = float(np.trapezoid(t_sub, f_sub))
        out[f"pauroc_{mf:g}"] = area / float(mf)
    return out


def compute_alert_scores(
    phi_ref: np.ndarray, p_ref: np.ndarray, pb_ref: Optional[np.ndarray],
    phi_cal: np.ndarray, p_cal: np.ndarray, pb_cal: Optional[np.ndarray],
    phi_ben: np.ndarray, p_ben: np.ndarray, pb_ben: Optional[np.ndarray],
    phi_mal: np.ndarray, p_mal: np.ndarray, pb_mal: Optional[np.ndarray],
    X_ref: np.ndarray, X_cal: np.ndarray, X_ben: np.ndarray, X_mal: np.ndarray,
    schema=SCHEMA_V2,
    raw_seed: int = 20261030,
) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, Dict[str, np.ndarray]]]:
    """Compute all 6 alert scores + component metadata for ref, cal, test_ben, test_mal."""
    raw_knn = RawFeatureOutlier(method="knn", top_k=32, seed=raw_seed).fit(X_ref)

    def _one(phi, p, pb, X):
        sc, shares, net = primary_components(phi, p, schema, pb)
        out = {
            "VMC": sc["M3_view_mass"].astype(np.float64),
            "BGS": sc["M4_shap_behavioral_conflict"].astype(np.float64),
            "TADR": sc["TADR"].astype(np.float64),
            "Raw_kNN_top32": raw_knn.score(X).astype(np.float64),
        }
        if "M4_prob_gap" in sc:
            out["BPG"] = sc["M4_prob_gap"].astype(np.float64)
        total_abs = np.abs(phi).sum(axis=1).astype(np.float64)
        share_mat = np.stack([shares[v] for v in ("structural", "behavioral", "metadata")], axis=1)
        dom_idx = np.argmax(share_mat, axis=1).astype(np.int8)
        meta = {
            "p": np.asarray(p, dtype=np.float64),
            "total_abs": total_abs,
            "dominant_view": dom_idx,
            "share_structural": shares["structural"].astype(np.float64),
            "share_behavioral": shares["behavioral"].astype(np.float64),
            "share_metadata": shares["metadata"].astype(np.float64),
        }
        return out, meta

    s_ref, m_ref = _one(phi_ref, p_ref, pb_ref, X_ref)
    s_cal, m_cal = _one(phi_cal, p_cal, pb_cal, X_cal)
    s_ben, m_ben = _one(phi_ben, p_ben, pb_ben, X_ben)
    s_mal, m_mal = _one(phi_mal, p_mal, pb_mal, X_mal)

    # Equal right-ECDF rank fusion using trusted reference pool (500 benign).
    for d in (s_ref, s_cal, s_ben, s_mal):
        r_vmc = ecdf_rank(s_ref["VMC"], d["VMC"])
        r_bgs = ecdf_rank(s_ref["BGS"], d["BGS"])
        d["rank_VMC"] = r_vmc
        d["rank_BGS"] = r_bgs
        d["Reduced"] = 0.5 * (r_vmc + r_bgs)
        if "BPG" in s_ref:
            r_bpg = ecdf_rank(s_ref["BPG"], d["BPG"])
            d["rank_BPG"] = r_bpg
            d["Full"] = 0.5 * (r_vmc + r_bpg)

    scores = {"ref": s_ref, "cal": s_cal, "ben": s_ben, "mal": s_mal}
    metas = {"ref": m_ref, "cal": m_cal, "ben": m_ben, "mal": m_mal}
    return scores, metas


def evaluate_method_operating_points(
    cal_s: np.ndarray,
    ben_s: np.ndarray,
    mal_s: np.ndarray,
    eligible_mask: np.ndarray,
    success_mask: np.ndarray,
    matched_fprs: Sequence[float] = MATCHED_FPRS,
    native_fpr: float = 0.01,
) -> List[Dict]:
    """Evaluate native calibrated + matched test-FPR operating points with exact Joint = ASR - H/E."""
    E = int(eligible_mask.sum())
    succ_elig = eligible_mask & success_mask
    S = int(succ_elig.sum())
    asr = (S / E) if E > 0 else float("nan")

    pos_s = mal_s[succ_elig]
    auc_info = roc_and_pauroc(pos_s, ben_s, max_fprs=(0.001, 0.01))

    rows: List[Dict] = []

    # 1. Native calibrated operating point (strict > threshold on cal_benign)
    thr_nat = strict_threshold(cal_s, native_fpr)
    ben_flags = ben_s > thr_nat
    mal_hits = mal_s[succ_elig] > thr_nat
    H = int(mal_hits.sum())
    h_over_e = (H / E) if E > 0 else float("nan")
    joint = ((S - H) / E) if E > 0 else float("nan")
    recall = (H / S) if S > 0 else float("nan")
    if E > 0:
        assert abs(joint - (asr - h_over_e)) < 1e-12, f"Joint identity failed: {joint} vs {asr - h_over_e}"
    rows.append({
        "op_mode": "native_cal",
        "target_fpr": float(native_fpr),
        "threshold": float(thr_nat),
        "E": E, "S": S, "H": H,
        "asr_pct": asr * 100.0 if E > 0 else None,
        "recall_pct": recall * 100.0 if S > 0 else None,
        "h_over_e_pct": h_over_e * 100.0 if E > 0 else None,
        "joint_miss_pct": joint * 100.0 if E > 0 else None,
        "test_fpr_pct": float(ben_flags.mean()) * 100.0,
        "benign_alert_count": int(ben_flags.sum()),
        "n_test_benign": int(len(ben_s)),
        "auroc": auc_info["auroc"],
        "pauroc_0.001": auc_info["pauroc_0.001"],
        "pauroc_0.01": auc_info["pauroc_0.01"],
    })

    # 2. Matched test-FPR operating points (strict > threshold on test_benign, post-hoc fair comparison)
    for mf in matched_fprs:
        thr_m = strict_threshold(ben_s, mf)
        ben_flags_m = ben_s > thr_m
        mal_hits_m = mal_s[succ_elig] > thr_m
        Hm = int(mal_hits_m.sum())
        h_over_e_m = (Hm / E) if E > 0 else float("nan")
        joint_m = ((S - Hm) / E) if E > 0 else float("nan")
        recall_m = (Hm / S) if S > 0 else float("nan")
        if E > 0:
            assert abs(joint_m - (asr - h_over_e_m)) < 1e-12
        rows.append({
            "op_mode": f"matched_fpr_{mf*100:.1f}pct",
            "target_fpr": float(mf),
            "threshold": float(thr_m),
            "E": E, "S": S, "H": Hm,
            "asr_pct": asr * 100.0 if E > 0 else None,
            "recall_pct": recall_m * 100.0 if S > 0 else None,
            "h_over_e_pct": h_over_e_m * 100.0 if E > 0 else None,
            "joint_miss_pct": joint_m * 100.0 if E > 0 else None,
            "test_fpr_pct": float(ben_flags_m.mean()) * 100.0,
            "benign_alert_count": int(ben_flags_m.sum()),
            "n_test_benign": int(len(ben_s)),
            "auroc": auc_info["auroc"],
            "pauroc_0.001": auc_info["pauroc_0.001"],
            "pauroc_0.01": auc_info["pauroc_0.01"],
        })
    return rows


def evaluate_two_sided(
    ref_s: np.ndarray,
    cal_s: np.ndarray,
    ben_s: np.ndarray,
    mal_s: np.ndarray,
    eligible_mask: np.ndarray,
    success_mask: np.ndarray,
    alpha: float = 0.01,
    matched_fprs: Sequence[float] = MATCHED_FPRS,
) -> Dict:
    """Compare 1-sided vs 2-sided split-tail (alpha/2) alert & symmetric deviation score d=|r_ref - 0.5|."""
    E = int(eligible_mask.sum())
    succ_elig = eligible_mask & success_mask
    S = int(succ_elig.sum())
    asr = (S / E) if E > 0 else float("nan")

    # 1-sided native
    thr1 = strict_threshold(cal_s, alpha)
    b1 = ben_s > thr1
    h1 = int((mal_s[succ_elig] > thr1).sum())
    roc1 = roc_and_pauroc(mal_s[succ_elig], ben_s, max_fprs=(0.001, 0.01))

    # 2-sided split-tail native
    q_lo, q_hi = two_sided_thresholds(cal_s, alpha=alpha)
    b2 = (ben_s < q_lo) | (ben_s > q_hi)
    m2 = (mal_s[succ_elig] < q_lo) | (mal_s[succ_elig] > q_hi)
    h2 = int(m2.sum())
    h2_lo = int((mal_s[succ_elig] < q_lo).sum())
    h2_hi = int((mal_s[succ_elig] > q_hi).sum())

    # Symmetric deviation score d(s) = |r_ref(s) - 0.5|
    d_cal = two_sided_deviation_score(ref_s, cal_s)
    d_ben = two_sided_deviation_score(ref_s, ben_s)
    d_mal = two_sided_deviation_score(ref_s, mal_s[succ_elig])
    roc_d = roc_and_pauroc(d_mal, d_ben, max_fprs=(0.001, 0.01))

    # Symmetric deviation at native cal (alpha=0.01) & matched FPRs
    thr_d_nat = strict_threshold(d_cal, alpha)
    bd_nat = d_ben > thr_d_nat
    hd_nat = int((d_mal > thr_d_nat).sum())

    out = {
        "E": E, "S": S,
        "asr_pct": asr * 100.0 if E > 0 else None,
        "one_sided_auroc": roc1["auroc"],
        "one_sided_pauroc_0.001": roc1["pauroc_0.001"],
        "one_sided_pauroc_0.01": roc1["pauroc_0.01"],
        "one_sided_fpr_pct": float(b1.mean()) * 100.0,
        "one_sided_recall_pct": (h1 / S) * 100.0 if S > 0 else None,
        "one_sided_joint_pct": ((S - h1) / E) * 100.0 if E > 0 else None,
        "split_tail_q_low": q_lo,
        "split_tail_q_high": q_hi,
        "split_tail_fpr_pct": float(b2.mean()) * 100.0,
        "split_tail_recall_pct": (h2 / S) * 100.0 if S > 0 else None,
        "split_tail_recall_low_pct": (h2_lo / S) * 100.0 if S > 0 else None,
        "split_tail_recall_high_pct": (h2_hi / S) * 100.0 if S > 0 else None,
        "split_tail_joint_pct": ((S - h2) / E) * 100.0 if E > 0 else None,
        "sym_dev_auroc": roc_d["auroc"],
        "sym_dev_pauroc_0.001": roc_d["pauroc_0.001"],
        "sym_dev_pauroc_0.01": roc_d["pauroc_0.01"],
        "sym_dev_native_fpr_pct": float(bd_nat.mean()) * 100.0,
        "sym_dev_native_recall_pct": (hd_nat / S) * 100.0 if S > 0 else None,
        "sym_dev_native_joint_pct": ((S - hd_nat) / E) * 100.0 if E > 0 else None,
    }
    for mf in matched_fprs:
        t1 = strict_threshold(ben_s, mf)
        td = strict_threshold(d_ben, mf)
        hm1 = int((mal_s[succ_elig] > t1).sum())
        hmd = int((d_mal > td).sum())
        tag = f"{mf*100:.1f}pct"
        out[f"one_sided_fpr_{tag}_actual"] = float((ben_s > t1).mean()) * 100.0
        out[f"one_sided_recall_{tag}"] = (hm1 / S) * 100.0 if S > 0 else None
        out[f"one_sided_joint_{tag}"] = ((S - hm1) / E) * 100.0 if E > 0 else None
        out[f"sym_dev_fpr_{tag}_actual"] = float((d_ben > td).mean()) * 100.0
        out[f"sym_dev_recall_{tag}"] = (hmd / S) * 100.0 if S > 0 else None
        out[f"sym_dev_joint_{tag}"] = ((S - hmd) / E) * 100.0 if E > 0 else None
    return out


def dist_summary(vals: np.ndarray) -> Dict[str, Optional[float]]:
    a = np.asarray(vals, dtype=np.float64)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return {"n": 0, "mean": None, "std": None, "median": None, "p10": None, "p25": None, "p75": None, "p90": None}
    q10, q25, q50, q75, q90 = np.quantile(a, [0.10, 0.25, 0.50, 0.75, 0.90])
    return {
        "n": int(len(a)),
        "mean": float(a.mean()),
        "std": float(a.std(ddof=1)) if len(a) > 1 else 0.0,
        "median": float(q50),
        "p10": float(q10),
        "p25": float(q25),
        "p75": float(q75),
        "p90": float(q90),
    }


def cliffs_delta_and_auc(removed: np.ndarray, retained: np.ndarray) -> Dict[str, Optional[float]]:
    """Compute Cliff's delta = 2*AUC - 1 measuring P(removed > retained) - P(removed < retained)."""
    rem = np.asarray(removed, dtype=np.float64)
    ret = np.asarray(retained, dtype=np.float64)
    if len(rem) == 0 or len(ret) == 0:
        return {"auc_rem_gt_ret": None, "cliffs_delta": None}
    auc = float(roc_auc_score(np.r_[np.ones(len(rem)), np.zeros(len(ret))], np.r_[rem, ret]))
    return {"auc_rem_gt_ret": auc, "cliffs_delta": 2.0 * auc - 1.0}


def trigger_abs_shap_share(phi: np.ndarray, trigger_indices: Sequence[int]) -> np.ndarray:
    """Fraction of total |SHAP| mass placed on the trigger coordinate set."""
    total = np.abs(phi).sum(axis=1).astype(np.float64)
    trig_mass = np.abs(phi[:, list(trigger_indices)]).sum(axis=1).astype(np.float64)
    return np.divide(trig_mass, total, out=np.zeros(len(phi), dtype=np.float64), where=total > 1e-9)


def build_centered_leaf_op(leaf_csr: sparse.csr_matrix) -> LinearOperator:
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

    return LinearOperator(shape=(n, d), dtype=np.float64, matvec=matvec, matmat=matmat, rmatvec=rmatvec, rmatmat=rmatmat)


def spectral_scores_dense(M: np.ndarray, seed: int = 17) -> np.ndarray:
    """Squared projection onto leading centered singular direction (dense matrix)."""
    Mc = np.asarray(M, dtype=np.float32)
    Mc = Mc - Mc.mean(axis=0, keepdims=True)
    U, S, _ = randomized_svd(Mc, n_components=1, n_iter=3, random_state=seed)
    return (U[:, 0] * S[0]) ** 2


def spectral_scores_sparse(M_csr: sparse.csr_matrix, seed: int = 17) -> np.ndarray:
    """Squared projection onto leading centered singular direction (sparse matrix)."""
    op = build_centered_leaf_op(M_csr)
    rng = np.random.default_rng(seed)
    v0 = rng.standard_normal(min(op.shape))
    U, S, _ = svds(op, k=1, v0=v0)
    return (U[:, 0] * S[0]) ** 2


def activation_clustering_mask(M, is_sparse: bool, seed: int = 17, n_pcs: int = 10, min_sil: float = 0.15) -> Tuple[np.ndarray, float]:
    """2-cluster PCA + KMeans activation clustering; removes smaller cluster only if <50% and sil >= min_sil."""
    n = M.shape[0]
    k_eff = min(n_pcs, min(M.shape) - 1)
    if is_sparse:
        op = build_centered_leaf_op(M)
        rng = np.random.default_rng(seed)
        U, S, _ = svds(op, k=k_eff, v0=rng.standard_normal(min(op.shape)))
        Z = U * S[None, :]
    else:
        Mc = np.asarray(M, dtype=np.float32)
        Mc = Mc - Mc.mean(axis=0, keepdims=True)
        U, S, _ = randomized_svd(Mc, n_components=k_eff, n_iter=3, random_state=seed)
        Z = U * S[None, :]
    km = KMeans(n_clusters=2, n_init=10, random_state=seed)
    labels = km.fit_predict(Z)
    sample_n = min(2000, n)
    rng = np.random.default_rng(seed)
    idx_s = rng.choice(n, sample_n, replace=False) if n > sample_n else np.arange(n)
    sil = float(silhouette_score(Z[idx_s], labels[idx_s])) if len(np.unique(labels[idx_s])) == 2 else 0.0
    c0, c1 = int((labels == 0).sum()), int((labels == 1).sum())
    if c0 == c1 or sil < min_sil:
        return np.zeros(n, dtype=bool), sil
    small = 0 if c0 < c1 else 1
    return (labels == small), sil


def if32_scores_and_mask(X_ben: np.ndarray, top32_idx: np.ndarray, budget_count: int, seed: int = 17) -> Tuple[np.ndarray, np.ndarray]:
    """Higher score = MORE anomalous (negated sklearn score_samples)."""
    clf = IsolationForest(n_estimators=200, max_samples=min(256, len(X_ben)), random_state=seed, n_jobs=4)
    clf.fit(X_ben[:, top32_idx])
    anom = -clf.score_samples(X_ben[:, top32_idx])
    order = np.argsort(-anom, kind="stable")
    mask = np.zeros(len(X_ben), dtype=bool)
    mask[order[:budget_count]] = True
    return anom, mask
