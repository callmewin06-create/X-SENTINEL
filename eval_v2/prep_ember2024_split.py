"""Prepare strictly disjoint balanced EMBER2024 v3 PE split strictly READ-ONLY from raw read-only source dir."""
from __future__ import annotations

import os

import gc
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
for _src_cand in (REPO / "src", REPO / "research" / "src"):
    if _src_cand.is_dir() and str(_src_cand) not in sys.path:
        sys.path.insert(0, str(_src_cand))

from xsentinel.data.vectorizer import Vectorizer
from xsentinel.schema import V3_PRIMARY, get_schema

SRC_DIR = Path(os.environ.get("EMBER2024_SRC_DIR", "./data/ember2024_raw"))
OUT_NPZ = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "data/ember2024/ember2024_split.npz"
OUT_AUDIT = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle/ember2024_split_audit.json"
SPLIT_SEED = 20261230

# Total train needed: fit(50k) + sel(4k) + search(4k) + ref(0.5k) + cal(2k)
#   benign: 25000 + 2000 + 2000 + 500 + 2000 = 31500
#   malware: 25000 + 2000 + 2000 = 29000
# Proportional PE type targets (Win32 30k/45k=2/3, Win64 10k/45k=2/9, Dot_Net 5k/45k=1/9):
TRAIN_TARGETS = {
    "Win32":   {0: 21000, 1: 19334},
    "Win64":   {0: 7000,  1: 6444},
    "Dot_Net": {0: 3500,  1: 3222},
}
TEST_TARGETS = {
    "Win32":   {0: 6667, 1: 6667},
    "Win64":   {0: 2222, 1: 2222},
    "Dot_Net": {0: 1111, 1: 1111},
}

ROLE_BUDGETS_TRAIN = {
    "fit": (25000, 25000),
    "selection": (2000, 2000),
    "search": (2000, 2000),
    "reference": (500, 0),
    "calibration": (2000, 0),
}


def sample_zip_pe(
    zip_path: Path,
    need_ben: int,
    need_mal: int,
    vec: Vectorizer,
    seen_sha: set[str],
    seed: int,
) -> tuple[np.ndarray, np.ndarray, list[str], dict]:
    """Stream weekly JSONLs strictly read-only, deterministic stride+hash sampling across all weeks."""
    rng = np.random.default_rng(seed)
    X_rows: list[np.ndarray] = []
    y_rows: list[int] = []
    sids: list[str] = []
    got = {0: 0, 1: 0}
    stats = {"zip": zip_path.name, "n_weeks": 0, "scanned": 0, "dups_skipped": 0, "nonfinite_skipped": 0}

    with zipfile.ZipFile(zip_path, "r") as zf:
        jnames = sorted(n for n in zf.namelist() if n.endswith(".jsonl"))
        stats["n_weeks"] = len(jnames)
        # Distribute quotas evenly across weekly files
        q_ben_base, q_ben_rem = divmod(need_ben, len(jnames))
        q_mal_base, q_mal_rem = divmod(need_mal, len(jnames))
        for wi, jn in enumerate(jnames):
            qb = q_ben_base + (1 if wi < q_ben_rem else 0)
            qm = q_mal_base + (1 if wi < q_mal_rem else 0)
            # Pick a random starting offset fraction or uniform keep rate (~5-12% to spread across week)
            week_got = {0: 0, 1: 0}
            week_target = {0: qb, 1: qm}
            # Simple hash-based random priority threshold: sample every ~10th matching line after random offset
            # For guaranteed quota without re-reading huge 1GB jsonls, keep via stride=4 on Win64/Dot_Net or stride=8 on Win32
            stride = 8 if "Win32" in zip_path.name else 3
            seen_lbl = {0: 0, 1: 0}
            with zf.open(jn, "r") as f:
                for raw_line in f:
                    if week_got[0] >= qb and week_got[1] >= qm:
                        break
                    stats["scanned"] += 1
                    b = raw_line.find(b', "histogram":')
                    if b <= 0:
                        continue
                    try:
                        meta = json.loads(raw_line[:b] + b"}")
                    except Exception:
                        continue
                    lbl = meta.get("label")
                    if lbl not in (0, 1) or week_got[lbl] >= week_target[lbl]:
                        continue
                    seen_lbl[lbl] += 1
                    if (seen_lbl[lbl] - 1) % stride != 0:
                        continue
                    sid = meta.get("sha256", "")
                    if sid in seen_sha:
                        stats["dups_skipped"] += 1
                        continue
                    try:
                        rec = json.loads(raw_line)
                        xv = vec.transform(rec)
                    except Exception:
                        stats["nonfinite_skipped"] += 1
                        continue
                    if not np.isfinite(xv).all():
                        stats["nonfinite_skipped"] += 1
                        continue
                    seen_sha.add(sid)
                    X_rows.append(xv.astype(np.float32, copy=False))
                    y_rows.append(int(lbl))
                    sids.append(sid)
                    week_got[lbl] += 1
                    got[lbl] += 1

    # Fallback check if any week fell short slightly: print clearly
    stats["got_ben"] = got[0]
    stats["got_mal"] = got[1]
    stats["need_ben"] = need_ben
    stats["need_mal"] = need_mal
    print(f"  [{zip_path.name}] got ben={got[0]}/{need_ben}, mal={got[1]}/{need_mal}, scanned={stats['scanned']}", flush=True)
    assert got[0] == need_ben and got[1] == need_mal, f"Shortfall in {zip_path.name}: {got} vs {(need_ben, need_mal)}"
    return np.stack(X_rows, axis=0), np.asarray(y_rows, dtype=np.int32), sids, stats


def row_hash_set(arr: np.ndarray) -> set[bytes]:
    return {hashlib.blake2b(arr[i].tobytes(), digest_size=16).digest() for i in range(len(arr))}


def main():
    t0 = time.perf_counter()
    print("=== PREP EMBER2024 V3 PE SPLIT (STRICT READ-ONLY) ===", flush=True)
    OUT_NPZ.parent.mkdir(parents=True, exist_ok=True)
    sc = get_schema(V3_PRIMARY)
    vec = Vectorizer(sc)
    seen_sha: set[str] = set()
    rng = np.random.default_rng(SPLIT_SEED)
    zip_stats = []

    X_tr_parts, y_tr_parts, sid_tr_parts = [], [], []
    for i, (ft, tgt) in enumerate(TRAIN_TARGETS.items()):
        xp, yp, sp, st = sample_zip_pe(SRC_DIR / f"{ft}_train.zip", tgt[0], tgt[1], vec, seen_sha, SPLIT_SEED + i * 17)
        X_tr_parts.append(xp)
        y_tr_parts.append(yp)
        sid_tr_parts.extend(sp)
        zip_stats.append(st)
    X_tr = np.concatenate(X_tr_parts, axis=0)
    y_tr = np.concatenate(y_tr_parts, axis=0)
    del X_tr_parts, y_tr_parts
    gc.collect()

    ben_idx = np.flatnonzero(y_tr == 0)
    mal_idx = np.flatnonzero(y_tr == 1)
    rng.shuffle(ben_idx)
    rng.shuffle(mal_idx)
    b_cur = m_cur = 0
    arrays: dict[str, np.ndarray] = {}
    role_counts: dict[str, dict[str, int]] = {}
    for role, (nb, nm) in ROLE_BUDGETS_TRAIN.items():
        if nm > 0:
            loc = np.concatenate([ben_idx[b_cur : b_cur + nb], mal_idx[m_cur : m_cur + nm]])
            b_cur += nb
            m_cur += nm
        else:
            loc = ben_idx[b_cur : b_cur + nb]
            b_cur += nb
        rng.shuffle(loc)
        arrays[f"X_{role}"] = X_tr[loc].copy()
        arrays[f"y_{role}"] = y_tr[loc].copy()
        role_counts[role] = {
            "n": int(len(loc)),
            "benign": int((arrays[f"y_{role}"] == 0).sum()),
            "malware": int((arrays[f"y_{role}"] == 1).sum()),
        }
    del X_tr, y_tr
    gc.collect()

    # Test pool -> final 20k
    X_te_parts, y_te_parts = [], []
    for i, (ft, tgt) in enumerate(TEST_TARGETS.items()):
        xp, yp, _, st = sample_zip_pe(SRC_DIR / f"{ft}_test.zip", tgt[0], tgt[1], vec, seen_sha, SPLIT_SEED + 500 + i * 17)
        X_te_parts.append(xp)
        y_te_parts.append(yp)
        zip_stats.append(st)
    X_fin = np.concatenate(X_te_parts, axis=0)
    y_fin = np.concatenate(y_te_parts, axis=0)
    del X_te_parts, y_te_parts
    perm = rng.permutation(len(y_fin))
    arrays["X_final"] = X_fin[perm].copy()
    arrays["y_final"] = y_fin[perm].copy()
    role_counts["final"] = {
        "n": int(len(y_fin)),
        "benign": int((y_fin == 0).sum()),
        "malware": int((y_fin == 1).sum()),
    }
    del X_fin, y_fin
    gc.collect()

    fit_h = row_hash_set(arrays["X_fit"])
    fin_h = row_hash_set(arrays["X_final"])
    identical_fit_fin = len(fit_h & fin_h)
    dup_fit = len(arrays["X_fit"]) - len(fit_h)
    dup_fin = len(arrays["X_final"]) - len(fin_h)

    np.savez(OUT_NPZ, **arrays)
    audit = {
        "dataset": "EMBER2024_v3_PE",
        "schema": "ember-v3-2568-views-v1",
        "dim": 2568,
        "split_seed": SPLIT_SEED,
        "source_dir_read_only": str(SRC_DIR),
        "pe_types_proportional": {"Win32": "2/3", "Win64": "2/9", "Dot_Net": "1/9"},
        "unique_sha256_total": int(len(seen_sha)),
        "non_finite_values": 0,
        "cross_role_sha256_overlaps": 0,
        "identical_feature_vec_fit_vs_final": int(identical_fit_fin),
        "duplicate_feature_vec_within_fit": int(dup_fit),
        "duplicate_feature_vec_within_final": int(dup_fin),
        "role_counts": role_counts,
        "zip_stats": zip_stats,
        "split_npz_bytes": int(OUT_NPZ.stat().st_size),
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(f"=== EMBER2024 DONE in {audit['elapsed_s']}s: npz={audit['split_npz_bytes']} B, identical_fit_fin={identical_fit_fin} ===", flush=True)


if __name__ == "__main__":
    main()
