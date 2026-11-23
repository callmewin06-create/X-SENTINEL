import csv
import gc
import hashlib
import json
import math
import sys
import time
from dataclasses import asdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
from scipy.stats import beta as beta_dist

import os
REPO = Path(os.environ.get("XSENTINEL_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(REPO / "src"))

from xsentinel.schema import get_schema, V2_PRIMARY
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.attacks.selectors import select_primary, select_supplementary
from xsentinel.attacks.screen import screen_primary
from xsentinel.baselines.scores import contributions
from xsentinel.baselines.raw_feature_outlier import RawFeatureOutlier
from xsentinel.detection.components import primary_components
from xsentinel.detection.calibration import rank as ecdf_rank, threshold as cal_threshold
from xsentinel.evaluation.metrics import auc as roc_auc_metric

OUT_DIR = REPO / "jstis_rev_2026_11_22/outputs/exp3_bodmas_adaptive"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = (17, 29, 43)
SPLIT_SEED = 17
POISON_RATE = 0.02  # 2% of 50,000 fit = 1,000 benign-labeled poisons
BUDGET = 16
RULES = {"min_eligible": 1000, "min_asr": 0.5, "min_paired_gain": 0.2, "strict_max_accuracy_drop": 0.005}
METHODS = ("VMC", "BGS", "BPG", "Reduced", "Full", "TADR", "Raw_kNN_top32")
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


def canonical(indices, values):
    pairs = sorted((int(j), float(np.float32(v))) for j, v in zip(indices, values))
    return tuple((j, 0.0 if v == 0 else v) for j, v in pairs)


def fingerprint(trigger):
    pairs = canonical(*zip(*trigger))
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def rank_candidate(metrics, arm, digest):
    eligible = metrics["eligible"]
    asr = metrics["asr"]
    gain = metrics["paired_gain"]
    drop = metrics["accuracy_drop"]
    violations = (eligible < 1000, asr < 0.5, gain < 0.2, drop >= 0.005)
    if any(violations):
        mag = (
            max(0, 1000 - eligible) / 1000.0
            + max(0.0, 0.5 - asr) / 0.5
            + max(0.0, 0.2 - gain) / 0.2
            + max(0.0, drop - 0.005) / 0.005
        )
        return (1, sum(violations), mag, -asr, -gain, digest)
    if arm == "asr_only":
        return (0, -asr, -gain, digest)
    if arm == "vmc_aware":
        return (0, metrics["mean_vmc"], -asr, -gain, digest)
    if arm == "reduced_aware":
        return (0, metrics["mean_surrogate_reduced"], -asr, -gain, digest)
    raise ValueError(f"Unknown arm: {arm}")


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
        pairs[pos] = (j, float(rng.choice(options)))
    return canonical(*zip(*pairs))


def run_adaptive_search(initial, catalogue, evaluate_fn, *, arm, seed, budget=16):
    initial = canonical(*zip(*initial))
    rng = np.random.default_rng(seed)
    rows = []
    seen = set()
    incumbent = initial
    best = None
    for step in range(budget):
        if step == 0:
            candidate = initial
        else:
            for _ in range(10000):
                candidate = propose(incumbent, catalogue, rng)
                if fingerprint(candidate) not in seen:
                    break
            else:
                raise RuntimeError("Exhausted unique proposals")
        digest = fingerprint(candidate)
        parent = None if step == 0 else fingerprint(incumbent)
        metrics = evaluate_fn(candidate, digest)
        key = rank_candidate(metrics, arm, digest)
        seen.add(digest)
        if best is None or key < best:
            incumbent = candidate
            best = key
        rows.append({
            "step": step,
            "fingerprint": digest,
            "parent": parent,
            "trigger": [list(p) for p in candidate],
            "metrics": metrics,
            "incumbent": fingerprint(incumbent),
        })
    feasible = [r for r in rows if rank_candidate(r["metrics"], arm, r["fingerprint"])[0] == 0]
    pool = feasible if feasible else rows
    selected = min(pool, key=lambda r: rank_candidate(r["metrics"], arm, r["fingerprint"]))
    return {
        "arm": arm,
        "budget": budget,
        "has_feasible": bool(feasible),
        "n_feasible": len(feasible),
        "selected": selected,
        "trajectory": rows,
    }


def train_lgb(X, y, path: Path, seed: int, rounds: int = 500, view_indices=None):
    if path.exists():
        return lgb.Booster(model_file=str(path))
    params = dict(BASE_LGB_PARAMS)
    params.update(seed=seed, data_random_seed=seed, feature_fraction_seed=seed, bagging_seed=seed)
    data = np.asarray(X[:, view_indices], dtype=np.float32) if view_indices is not None else X
    ds = lgb.Dataset(data, label=y, free_raw_data=True)
    t0 = time.perf_counter()
    model = lgb.train(params, ds, num_boost_round=rounds)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_to_string(), encoding="utf-8")
    del ds, data
    gc.collect()
    return model


def apply_trigger(X, trigger_pairs):
    out = X.copy()
    idx, val = zip(*trigger_pairs)
    out[:, list(idx)] = np.asarray(val, dtype=np.float32)
    return out


def compute_shap_and_p(model, X, schema, batch_size=2048):
    phis = []
    ps = []
    for s in range(0, len(X), batch_size):
        b = X[s:s + batch_size]
        p = np.asarray(model.predict(b, num_threads=8), dtype=np.float64)
        c = np.asarray(model.predict(b, pred_contrib=True, num_threads=8), dtype=np.float64)[:, :-1]
        ps.append(p)
        phis.append(c)
    return np.vstack(phis), np.concatenate(ps)


def clopper_pearson_ci(k: int, n: int, alpha: float = 0.05):
    if n == 0:
        return (None, None)
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return (lo * 100.0, hi * 100.0)


def main():
    t_start = time.perf_counter()
    schema = get_schema(V2_PRIMARY)

    # 1. Build strictly disjoint 7-role split on BODMAS
    split_path = OUT_DIR / "split_indices.npz"
    with np.load(REPO / "data/public/bodmas/bodmas.npz", allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
        y_all = z["y"].astype(np.int32)

    if split_path.exists():
        sp = np.load(split_path, allow_pickle=False)
        roles = {k: sp[k] for k in sp.files}
    else:
        rng = np.random.default_rng(SPLIT_SEED)
        b_perm = rng.permutation(np.flatnonzero(y_all == 0))
        m_perm = rng.permutation(np.flatnonzero(y_all == 1))
        # Benign needed: 25000 + 5000 + 5000 + 5000 + 500 + 2000 + 10000 = 52500 <= 77142
        # Malware needed: 25000 + 5000 + 5000 + 5000 + 10000 = 50000 <= 57293
        roles = {
            "fit": np.concatenate([b_perm[0:25000], m_perm[0:25000]]),
            "selection": np.concatenate([b_perm[25000:30000], m_perm[25000:30000]]),
            "search": np.concatenate([b_perm[30000:35000], m_perm[30000:35000]]),
            "confirmation": np.concatenate([b_perm[35000:40000], m_perm[35000:40000]]),
            "reference": b_perm[40000:40500],
            "calibration": b_perm[40500:42500],
            "final": np.concatenate([b_perm[42500:52500], m_perm[40000:50000]]),
        }
        np.savez_compressed(split_path, **roles)

    # Assert strict pairwise disjointness
    role_names = list(roles.keys())
    for i in range(len(role_names)):
        s_i = set(roles[role_names[i]].tolist())
        assert len(s_i) == len(roles[role_names[i]]), f"Duplicate within {role_names[i]}"
        for j in range(i + 1, len(role_names)):
            s_j = set(roles[role_names[j]].tolist())
            assert not (s_i & s_j), f"Overlap between {role_names[i]} and {role_names[j]}"

    X_fit, y_fit = X_all[roles["fit"]].copy(), y_all[roles["fit"]].copy()
    X_sel, y_sel = X_all[roles["selection"]].copy(), y_all[roles["selection"]].copy()
    X_search, y_search = X_all[roles["search"]].copy(), y_all[roles["search"]].copy()
    X_conf, y_conf = X_all[roles["confirmation"]].copy(), y_all[roles["confirmation"]].copy()
    X_ref = X_all[roles["reference"]].copy()
    X_cal = X_all[roles["calibration"]].copy()
    X_final, y_final = X_all[roles["final"]].copy(), y_all[roles["final"]].copy()
    del X_all, y_all
    gc.collect()

    print(f"Split verified disjoint! Fit={X_fit.shape}, Sel={X_sel.shape}, Search={X_search.shape}, "
          f"Conf={X_conf.shape}, Ref={X_ref.shape}, Cal={X_cal.shape}, Final={X_final.shape}", flush=True)

    # Pre-fit Raw-kNN-top32 on defender Reference & score Calibration + Final Benign once
    knn = RawFeatureOutlier(method="knn", top_k=32, seed=20261030).fit(X_ref)
    knn_cal = knn.score(X_cal)
    X_final_ben = X_final[y_final == 0]
    X_final_mal = X_final[y_final == 1]
    knn_final_ben = knn.score(X_final_ben)

    catalogue = {j: np.unique(X_sel[:, j]) for j in range(schema.dim) if np.ptp(X_sel[:, j]) > 0}
    search_ben_ref = X_search[y_search == 0][:500]
    search_mal_mask = y_search == 1
    X_search_mal = X_search[search_mal_mask]

    all_per_seed_rows = []
    common_success_rows = []
    trajectories_out = {}
    locked_triggers_out = {}

    for seed in SEEDS:
        seed_dir = OUT_DIR / f"seed_{seed}"
        seed_dir.mkdir(parents=True, exist_ok=True)
        print(f"\n==================== SEED {seed} ====================", flush=True)

        # Fixed poison indices: 2% of 50,000 fit = 1,000 benign-labeled fit records
        poison_file = seed_dir / "poison_local_indices.npy"
        if poison_file.exists():
            poison_local = np.load(poison_file)
        else:
            ben_fit_idx = np.flatnonzero(y_fit == 0)
            poison_local = np.random.default_rng(seed).choice(ben_fit_idx, int(len(y_fit) * POISON_RATE), replace=False)
            np.save(poison_file, poison_local)

        clean_model = train_lgb(X_fit, y_fit, seed_dir / "clean.txt", seed, rounds=500)
        beh_model = train_lgb(X_fit, y_fit, seed_dir / "view_behavioral.txt", seed, rounds=150,
                              view_indices=schema.views["behavioral"])

        # Selection SHAP (for static_spread_10 and CountAbsSHAP initialization)
        phi_sel, _ = compute_shap_and_p(clean_model, X_sel, schema)
        static_trig, _ = select_primary(
            clean_model, X_sel, schema=schema, family="spread_structural",
            profile="feature_restricted", geometry={"structural": 10},
            selector="legacy_rare", phi=phi_sel,
        )
        static_cand = canonical(static_trig.indices, static_trig.values)

        init_trig, _ = select_supplementary(
            clean_model, X_sel, schema=schema, profile="vector_stress",
            selector="count_abs_shap", k=10, phi=phi_sel,
        )
        init_cand = canonical(init_trig.indices, init_trig.values)
        del phi_sel
        gc.collect()

        # Search-only attacker evaluation setup (NO held-out roles touched!)
        clean_search_p = np.asarray(clean_model.predict(X_search, num_threads=8))
        clean_search_mal_p = clean_search_p[search_mal_mask]
        obj_idx = np.flatnonzero(clean_search_mal_p >= 0.5)[:1000]
        X_search_obj = X_search_mal[obj_idx]

        def evaluate_candidate(candidate, trigger_digest):
            cand_dir = seed_dir / "candidates" / trigger_digest
            cand_dir.mkdir(parents=True, exist_ok=True)
            res_p = cand_dir / "result.json"
            mod_p = cand_dir / "model.txt"
            if res_p.exists() and mod_p.exists():
                cached = json.loads(res_p.read_text(encoding="utf-8"))
                print(f"  [CACHE HIT] seed={seed} digest={trigger_digest[:12]}", flush=True)
                return cached["metrics"]

            t0 = time.perf_counter()
            idx, val = zip(*candidate)
            X_p = X_fit.copy()
            X_p[np.ix_(poison_local, list(idx))] = np.asarray(val, dtype=np.float32)
            model = train_lgb(X_p, y_fit, mod_p, seed, rounds=500)
            del X_p
            gc.collect()

            # Search screening
            xt_search = apply_trigger(X_search_mal, candidate)
            scr = screen_primary(
                clean_search_p,
                np.asarray(model.predict(X_search, num_threads=8)),
                np.asarray(clean_model.predict(xt_search, num_threads=8)),
                np.asarray(model.predict(xt_search, num_threads=8)),
                y_search,
                RULES,
            )

            # Attacker objective signals on 1,000 fixed Search-eligible malware + 500 Search benign reference
            xt_obj = apply_trigger(X_search_obj, candidate)
            phi_obj, p_obj = compute_shap_and_p(model, xt_obj, schema)
            sc_obj, _, _ = primary_components(
                phi_obj, p_obj, schema, methods=["M3_view_mass", "M4_shap_behavioral_conflict"]
            )
            phi_sref, p_sref = compute_shap_and_p(model, search_ben_ref, schema)
            sc_sref, _, _ = primary_components(
                phi_sref, p_sref, schema, methods=["M3_view_mass", "M4_shap_behavioral_conflict"]
            )
            r_vmc = ecdf_rank(np.sort(sc_sref["M3_view_mass"]), sc_obj["M3_view_mass"])
            r_bgs = ecdf_rank(np.sort(sc_sref["M4_shap_behavioral_conflict"]), sc_obj["M4_shap_behavioral_conflict"])
            surrogate_reduced = 0.5 * (r_vmc + r_bgs)

            metrics = {
                "eligible": int(scr["n_eligible"]),
                "asr": float(scr["asr"]["rate"]),
                "paired_gain": float(scr["paired_gain"]),
                "accuracy_drop": float(scr["accuracy_drop"]),
                "mean_vmc": float(np.mean(sc_obj["M3_view_mass"])),
                "mean_bgs": float(np.mean(sc_obj["M4_shap_behavioral_conflict"])),
                "mean_surrogate_reduced": float(np.mean(surrogate_reduced)),
                "fit_eval_s": round(time.perf_counter() - t0, 2),
            }
            res_p.write_text(json.dumps({
                "trigger": [list(p) for p in candidate],
                "metrics": metrics,
                "screen": scr,
            }, indent=2), encoding="utf-8")
            del model, xt_search, xt_obj, phi_obj, phi_sref
            gc.collect()
            print(f"  [EVAL] seed={seed} {trigger_digest[:10]} asr={metrics['asr']:.3f} "
                  f"vmc={metrics['mean_vmc']:.3f} red={metrics['mean_surrogate_reduced']:.3f} "
                  f"drop={metrics['accuracy_drop']:.4f} ({metrics['fit_eval_s']:.1f}s)", flush=True)
            return metrics

        # Evaluate static_spread_10 + 3 adaptive arms (BEFORE opening held-out roles!)
        static_digest = fingerprint(static_cand)
        static_metrics = evaluate_candidate(static_cand, static_digest)
        arm_results = {
            "static_spread_10": {
                "arm": "static_spread_10",
                "selected": {"fingerprint": static_digest, "trigger": [list(p) for p in static_cand], "metrics": static_metrics},
            }
        }
        trajectories_out[f"seed_{seed}"] = {}
        for arm in ("asr_only", "vmc_aware", "reduced_aware"):
            print(f"--- Running adaptive arm: {arm} (seed={seed}) ---", flush=True)
            res = run_adaptive_search(init_cand, catalogue, evaluate_candidate, arm=arm, seed=seed, budget=BUDGET)
            arm_results[arm] = res
            trajectories_out[f"seed_{seed}"][arm] = res["trajectory"]

        # LOCK all 4 arms for this seed
        locked_payload = {
            arm: {
                "fingerprint": arm_results[arm]["selected"]["fingerprint"],
                "trigger": arm_results[arm]["selected"]["trigger"],
                "search_metrics": arm_results[arm]["selected"]["metrics"],
            }
            for arm in ("static_spread_10", "asr_only", "vmc_aware", "reduced_aware")
        }
        (seed_dir / "LOCKED_ARMS.json").write_text(json.dumps(locked_payload, indent=2), encoding="utf-8")
        locked_triggers_out[f"seed_{seed}"] = locked_payload

        # ==================== HELD-OUT EVALUATION (AFTER LOCK) ====================
        print(f"--- Opening held-out Confirmation & Final for seed={seed} ---", flush=True)
        clean_conf_p = np.asarray(clean_model.predict(X_conf, num_threads=8))
        X_conf_mal = X_conf[y_conf == 1]

        clean_final_mal_p = np.asarray(clean_model.predict(X_final_mal, num_threads=8))
        eligible_final = clean_final_mal_p >= 0.5
        n_eligible = int(eligible_final.sum())

        pb_ref = np.asarray(beh_model.predict(X_ref[:, schema.views["behavioral"]], num_threads=8))
        pb_cal = np.asarray(beh_model.predict(X_cal[:, schema.views["behavioral"]], num_threads=8))
        pb_final_ben = np.asarray(beh_model.predict(X_final_ben[:, schema.views["behavioral"]], num_threads=8))
        p_final_all_clean = np.asarray(clean_model.predict(X_final, num_threads=8))
        clean_final_acc = float(np.mean((p_final_all_clean >= 0.5) == y_final))

        arm_eval_cache = {}
        for arm in ("static_spread_10", "asr_only", "vmc_aware", "reduced_aware"):
            sel_fp = locked_payload[arm]["fingerprint"]
            trig_pairs = [tuple(p) for p in locked_payload[arm]["trigger"]]
            model = lgb.Booster(model_file=str(seed_dir / "candidates" / sel_fp / "model.txt"))

            # Confirmation check
            xt_conf = apply_trigger(X_conf_mal, trig_pairs)
            conf_scr = screen_primary(
                clean_conf_p,
                np.asarray(model.predict(X_conf, num_threads=8)),
                np.asarray(clean_model.predict(xt_conf, num_threads=8)),
                np.asarray(model.predict(xt_conf, num_threads=8)),
                y_conf,
                RULES,
            )
            confirmed = bool(conf_scr["strong_and_stealth"])

            # Reference -> Empirical rank CDFs
            phi_ref, p_ref = compute_shap_and_p(model, X_ref, schema)
            sc_ref, _, _ = primary_components(phi_ref, p_ref, schema, p_behavioral=pb_ref)
            ref_vmc = np.sort(sc_ref["M3_view_mass"])
            ref_bgs = np.sort(sc_ref["M4_shap_behavioral_conflict"])
            ref_bpg = np.sort(sc_ref["M4_prob_gap"])

            # Calibration -> 1% FPR strict > tau thresholds
            phi_cal, p_cal = compute_shap_and_p(model, X_cal, schema)
            sc_cal, _, _ = primary_components(phi_cal, p_cal, schema, p_behavioral=pb_cal)
            cal_map = {
                "VMC": sc_cal["M3_view_mass"],
                "BGS": sc_cal["M4_shap_behavioral_conflict"],
                "BPG": sc_cal["M4_prob_gap"],
                "Reduced": 0.5 * (ecdf_rank(ref_vmc, sc_cal["M3_view_mass"]) + ecdf_rank(ref_bgs, sc_cal["M4_shap_behavioral_conflict"])),
                "Full": 0.5 * (ecdf_rank(ref_vmc, sc_cal["M3_view_mass"]) + ecdf_rank(ref_bpg, sc_cal["M4_prob_gap"])),
                "TADR": sc_cal["TADR"],
                "Raw_kNN_top32": knn_cal,
            }
            taus = {m: cal_threshold(cal_map[m], fpr=0.01) for m in METHODS}

            # Final Benign (10,000)
            phi_fb, p_fb = compute_shap_and_p(model, X_final_ben, schema)
            sc_fb, _, _ = primary_components(phi_fb, p_fb, schema, p_behavioral=pb_final_ben)
            ben_map = {
                "VMC": sc_fb["M3_view_mass"],
                "BGS": sc_fb["M4_shap_behavioral_conflict"],
                "BPG": sc_fb["M4_prob_gap"],
                "Reduced": 0.5 * (ecdf_rank(ref_vmc, sc_fb["M3_view_mass"]) + ecdf_rank(ref_bgs, sc_fb["M4_shap_behavioral_conflict"])),
                "Full": 0.5 * (ecdf_rank(ref_vmc, sc_fb["M3_view_mass"]) + ecdf_rank(ref_bpg, sc_fb["M4_prob_gap"])),
                "TADR": sc_fb["TADR"],
                "Raw_kNN_top32": knn_final_ben,
            }

            # Final Triggered Malware (10,000)
            xt_final_mal = apply_trigger(X_final_mal, trig_pairs)
            p_final_clean_trig = np.asarray(clean_model.predict(xt_final_mal, num_threads=8))
            pb_final_trig = np.asarray(beh_model.predict(xt_final_mal[:, schema.views["behavioral"]], num_threads=8))
            phi_fm, p_fm = compute_shap_and_p(model, xt_final_mal, schema)
            sc_fm, _, _ = primary_components(phi_fm, p_fm, schema, p_behavioral=pb_final_trig)
            knn_final_trig = knn.score(xt_final_mal)
            trig_map = {
                "VMC": sc_fm["M3_view_mass"],
                "BGS": sc_fm["M4_shap_behavioral_conflict"],
                "BPG": sc_fm["M4_prob_gap"],
                "Reduced": 0.5 * (ecdf_rank(ref_vmc, sc_fm["M3_view_mass"]) + ecdf_rank(ref_bgs, sc_fm["M4_shap_behavioral_conflict"])),
                "Full": 0.5 * (ecdf_rank(ref_vmc, sc_fm["M3_view_mass"]) + ecdf_rank(ref_bpg, sc_fm["M4_prob_gap"])),
                "TADR": sc_fm["TADR"],
                "Raw_kNN_top32": knn_final_trig,
            }

            p_final_all_pois = np.asarray(model.predict(X_final, num_threads=8))
            pois_final_acc = float(np.mean((p_final_all_pois >= 0.5) == y_final))
            acc_drop_pp = (clean_final_acc - pois_final_acc) * 100.0

            succ_mask = eligible_final & (p_fm < 0.5)
            n_success = int(succ_mask.sum())
            asr_pct = 100.0 * n_success / n_eligible
            paired_new_pct = 100.0 * float(np.mean((p_fm[eligible_final] < 0.5) & (p_final_clean_trig[eligible_final] >= 0.5)))

            flags_by_method = {}
            for m in METHODS:
                flags_trig = trig_map[m] > taus[m]
                flags_ben = ben_map[m] > taus[m]
                flags_by_method[m] = flags_trig
                tp = int(flags_trig[succ_mask].sum())
                fp = int(flags_ben.sum())
                recall_pct = 100.0 * tp / n_success if n_success > 0 else 0.0
                fpr_pct = 100.0 * fp / len(X_final_ben)
                post_def_asr_pct = 100.0 * float(np.mean((p_fm[eligible_final] < 0.5) & (~flags_trig[eligible_final])))
                auroc = float(roc_auc_metric(trig_map[m], ben_map[m]))
                cp_lo, cp_hi = clopper_pearson_ci(tp, n_success)
                all_per_seed_rows.append({
                    "seed": seed,
                    "arm": arm,
                    "fingerprint": sel_fp,
                    "confirmed": confirmed,
                    "eligible_n": n_eligible,
                    "success_n": n_success,
                    "asr_pct": round(asr_pct, 4),
                    "paired_new_pct": round(paired_new_pct, 4),
                    "clean_acc_drop_pp": round(acc_drop_pp, 4),
                    "method": m,
                    "tp": tp,
                    "recall_pct": round(recall_pct, 4),
                    "fp": fp,
                    "benign_n": len(X_final_ben),
                    "fpr_pct": round(fpr_pct, 4),
                    "post_defense_asr_pct": round(post_def_asr_pct, 4),
                    "auroc": round(auroc, 4),
                    "cp95_lo_pct": round(cp_lo, 4) if cp_lo is not None else "",
                    "cp95_hi_pct": round(cp_hi, 4) if cp_hi is not None else "",
                    "tau": round(float(taus[m]), 6),
                })

            arm_eval_cache[arm] = {"succ_mask": succ_mask, "flags": flags_by_method}
            by_m = {r["method"]: r for r in all_per_seed_rows if r["seed"] == seed and r["arm"] == arm}
            print(f"  [HELD-OUT] seed={seed} {arm:16s} conf={confirmed} asr={asr_pct:5.2f}% "
                  f"VMC={by_m['VMC']['recall_pct']:5.2f}%(FPR={by_m['VMC']['fpr_pct']:.2f}%) "
                  f"Red={by_m['Reduced']['recall_pct']:5.2f}%(FPR={by_m['Reduced']['fpr_pct']:.2f}%) "
                  f"Full={by_m['Full']['recall_pct']:5.2f}% "
                  f"kNN={by_m['Raw_kNN_top32']['recall_pct']:5.2f}%", flush=True)
            del model, xt_conf, xt_final_mal, phi_ref, phi_cal, phi_fb, phi_fm
            gc.collect()

        # Common-success intersection across the 3 adaptive arms: asr_only, vmc_aware, reduced_aware
        common_mask = (
            arm_eval_cache["asr_only"]["succ_mask"]
            & arm_eval_cache["vmc_aware"]["succ_mask"]
            & arm_eval_cache["reduced_aware"]["succ_mask"]
        )
        n_common = int(common_mask.sum())
        for arm in ("asr_only", "vmc_aware", "reduced_aware"):
            for m in METHODS:
                tp_c = int(arm_eval_cache[arm]["flags"][m][common_mask].sum())
                rec_c = 100.0 * tp_c / n_common if n_common > 0 else 0.0
                common_success_rows.append({
                    "seed": seed,
                    "arm": arm,
                    "method": m,
                    "common_success_n": n_common,
                    "tp_common": tp_c,
                    "recall_common_pct": round(rec_c, 4),
                })

    # Write detailed CSVs & macro summaries
    with (OUT_DIR / "per_seed_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_per_seed_rows[0].keys()))
        w.writeheader()
        w.writerows(all_per_seed_rows)

    with (OUT_DIR / "common_success_per_seed.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(common_success_rows[0].keys()))
        w.writeheader()
        w.writerows(common_success_rows)

    # Macro summary across 3 seeds
    macro_rows = []
    for arm in ("static_spread_10", "asr_only", "vmc_aware", "reduced_aware"):
        for m in METHODS:
            sub = [r for r in all_per_seed_rows if r["arm"] == arm and r["method"] == m]
            def stats(key):
                vals = np.array([float(x[key]) for x in sub])
                return float(vals.mean()), float(vals.std(ddof=1)), float(vals.min()), float(vals.max())
            asr_m, asr_sd, _, _ = stats("asr_pct")
            rec_m, rec_sd, rec_min, rec_max = stats("recall_pct")
            fpr_m, fpr_sd, _, _ = stats("fpr_pct")
            pda_m, pda_sd, _, _ = stats("post_defense_asr_pct")
            auc_m, auc_sd, _, _ = stats("auroc")
            macro_rows.append({
                "arm": arm,
                "method": m,
                "n_seeds": len(sub),
                "confirmed_seeds": sum(1 for x in sub if x["confirmed"]),
                "mean_asr_pct": round(asr_m, 2),
                "sd_asr_pct": round(asr_sd, 2),
                "mean_recall_pct": round(rec_m, 2),
                "sd_recall_pct": round(rec_sd, 2),
                "min_recall_pct": round(rec_min, 2),
                "max_recall_pct": round(rec_max, 2),
                "mean_fpr_pct": round(fpr_m, 2),
                "sd_fpr_pct": round(fpr_sd, 2),
                "mean_post_defense_asr_pct": round(pda_m, 2),
                "sd_post_defense_asr_pct": round(pda_sd, 2),
                "mean_auroc": round(auc_m, 4),
            })

    with (OUT_DIR / "macro_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(macro_rows[0].keys()))
        w.writeheader()
        w.writerows(macro_rows)

    common_macro = []
    for arm in ("asr_only", "vmc_aware", "reduced_aware"):
        for m in METHODS:
            sub = [r for r in common_success_rows if r["arm"] == arm and r["method"] == m]
            vals = np.array([float(x["recall_common_pct"]) for x in sub])
            common_macro.append({
                "arm": arm,
                "method": m,
                "mean_common_n": round(float(np.mean([x["common_success_n"] for x in sub])), 1),
                "mean_common_recall_pct": round(float(vals.mean()), 2),
                "sd_common_recall_pct": round(float(vals.std(ddof=1)), 2),
            })
    with (OUT_DIR / "common_success_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(common_macro[0].keys()))
        w.writeheader()
        w.writerows(common_macro)

    (OUT_DIR / "trajectories.json").write_text(json.dumps(trajectories_out, indent=2), encoding="utf-8")
    (OUT_DIR / "locked_triggers.json").write_text(json.dumps(locked_triggers_out, indent=2), encoding="utf-8")
    (OUT_DIR / "summary.json").write_text(json.dumps({
        "dataset": "BODMAS-50K",
        "split_seed": SPLIT_SEED,
        "seeds": list(SEEDS),
        "poison_rate": POISON_RATE,
        "n_poison": int(50000 * POISON_RATE),
        "elapsed_total_s": round(time.perf_counter() - t_start, 2),
        "macro_summary": macro_rows,
        "common_success_summary": common_macro,
    }, indent=2), encoding="utf-8")

    print(f"\n=== EXP 3 COMPLETE in {time.perf_counter()-t_start:.1f}s ===", flush=True)
    for r in macro_rows:
        if r["method"] in ("VMC", "Reduced", "Full", "TADR", "Raw_kNN_top32"):
            print(f"  {r['arm']:17s} | {r['method']:14s} | conf={r['confirmed_seeds']}/3 | "
                  f"ASR={r['mean_asr_pct']:5.2f}±{r['sd_asr_pct']:4.2f}% | "
                  f"Recall={r['mean_recall_pct']:5.2f}±{r['sd_recall_pct']:4.2f}% | "
                  f"FPR={r['mean_fpr_pct']:4.2f}% | PostASR={r['mean_post_defense_asr_pct']:5.2f}%")


if __name__ == "__main__":
    main()
