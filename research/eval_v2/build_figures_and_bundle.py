"""Build publication-quality 3-dataset figures (PNG 300 DPI + PDF), manifest.json, and SHA256SUMS.txt."""
from __future__ import annotations

import os

import hashlib
import json
import platform
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Clean academic palette (no pure #000000 / #ffffff)
BG = "#FAFBFD"
INK = "#1E293B"
MUTED = "#64748B"
GRID = "#CBD5E1"
BLUE = "#2563EB"
ORANGE = "#D97706"
RED = "#DC2626"
TEAL = "#0D9488"
SLATE = "#475569"
PURPLE = "#7C3AED"
PANEL = "#F1F5F9"

plt.rcParams.update({
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "axes.edgecolor": "#94A3B8",
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
    "font.family": "DejaVu Sans",
    "font.size": 8.8,
    "axes.titlesize": 9.3,
    "axes.titleweight": "bold",
    "savefig.facecolor": BG,
})


def save_fig(fig, stem: str):
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.12)
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print(f"  saved {stem}.{{png,pdf}}", flush=True)


def make_fig1():
    """Fig 1: Evaluation denominators diagram with Joint = ASR - H/E explicitly shown."""
    fig, ax = plt.subplots(figsize=(9.2, 2.95))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.35)
    ax.axis("off")

    boxes = [
        (0.22, 1.28, 2.86, 1.48, "01  Eligibility (E)", "Clean model (p >= 0.5)\non unmodified malware", "Fixed denominator E"),
        (3.57, 1.28, 2.86, 1.48, "02  Evasion (S)", "Tested model (p < 0.5)\non modified malware", "ASR = S / E"),
        (6.92, 1.28, 2.86, 1.48, "03  Stage-2 Alert (H)", "Alert rule (native & matched\nFPR) evaluated on S", "Rec = H/S  |  Cov = H/E"),
    ]
    for x, y, w, h, title, body, foot in boxes:
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.12",
            linewidth=1.3, edgecolor="#64748B", facecolor=PANEL,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.27, title, ha="center", va="center", fontsize=9.6, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + h / 2 - 0.02, body, ha="center", va="center", fontsize=8.3, color=SLATE, linespacing=1.35)
        ax.text(x + w / 2, y + 0.23, foot, ha="center", va="center", fontsize=8.2, fontweight="bold", color=BLUE)

    for x0 in (3.12, 6.47):
        ax.annotate("", xy=(x0 + 0.41, 2.02), xytext=(x0, 2.02),
                    arrowprops=dict(arrowstyle="->", color=SLATE, lw=1.6))

    banner = mpatches.FancyBboxPatch(
        (0.22, 0.14), 9.56, 0.88, boxstyle="round,pad=0.04,rounding_size=0.10",
        linewidth=1.4, edgecolor=BLUE, facecolor="#EFF6FF",
    )
    ax.add_patch(banner)
    ax.text(
        5.0, 0.72,
        r"$\mathbf{Joint\ Miss\ (Residual\ ASR)} = \frac{S - H}{E} = \mathrm{ASR} - \frac{H}{E}$",
        ha="center", va="center", fontsize=10.6, color=INK,
    )
    ax.text(
        5.0, 0.33,
        "Assumes every alert receives effective review.\nReport benign queue volume (alerts per 10,000 benign) and achieved matched FPR alongside.",
        ha="center", va="center", fontsize=7.5, color=MUTED, linespacing=1.3,
    )
    ax.text(
        5.0, 3.06,
        "Two-Stage Backdoor Evaluation Denominators & Joint-Miss Decomposition",
        ha="center", va="center", fontsize=11.0, fontweight="bold", color=INK,
    )
    save_fig(fig, "fig1_evaluation_denominators")


def make_fig2():
    """Fig 2: M2 — Δ(Joint Miss) at matched FPR 0.5% vs native across all 3 datasets (BODMAS, EMBER2018, EMBER2024)."""
    panels = []
    for title, fname, lrn, flt in [
        ("BODMAS Fam-Disj\n(LGB, 5s, IF32)", "track2_m2_paired_deltas.csv", "LightGBM", "IF32"),
        ("BODMAS Fam-Disj\n(HGB, 5s, IF32)", "track2_m2_paired_deltas.csv", "HistGradientBoosting", "IF32"),
        ("EMBER2018 v2\n(LGB, 5s, IF32)", "track5_ember2018_m2_paired_deltas.csv", "LightGBM", "IF32"),
        ("EMBER2018 v2\n(HGB, 5s, IF32)", "track5_ember2018_m2_paired_deltas.csv", "HistGradientBoosting", "IF32"),
        ("EMBER2024 v3 PE\n(LGB, 5s, IF32)", "track6_ember2024_m2_paired_deltas.csv", "LightGBM", "IF32"),
        ("EMBER2024 v3 PE\n(HGB, 5s, IF32)", "track6_ember2024_m2_paired_deltas.csv", "HistGradientBoosting", "IF32"),
    ]:
        p = OUT_DIR / fname
        if p.exists():
            df = pd.read_csv(p)
            sub = df[(df["learner"] == lrn) & (df["arm"] == "static_spread_10") & (df["filter"] == flt)]
            if len(sub):
                panels.append((title, sub))

    methods = ["Reduced", "Full", "VMC", "BGS"]
    modes = [("native_cal", "Native cal", SLATE), ("matched_fpr_0.5pct", "FPR 0.5%", BLUE), ("matched_fpr_0.8pct", "FPR 0.8%", TEAL)]

    fig, axes = plt.subplots(2, 3, figsize=(10.2, 5.4), sharey=True)
    axes_flat = axes.ravel()
    for ax, (title, sub) in zip(axes_flat, panels):
        x = np.arange(len(methods))
        w = 0.25
        for i, (mode_key, mode_lbl, col) in enumerate(modes):
            vals = []
            for m in methods:
                r = sub[(sub["method"] == m) & (sub["op_mode"] == mode_key)]
                vals.append(float(r["mean_delta_joint_pp"].iloc[0]) if len(r) else 0.0)
            ax.bar(x + (i - 1.0) * w, vals, width=w, color=col, label=mode_lbl, edgecolor=BG, linewidth=0.4)
        ax.axhline(0.0, color=INK, linewidth=0.85)
        ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.55, alpha=0.7)
        ax.set_axisbelow(True)
        ax.set_xticks(x)
        ax.set_xticklabels(methods, fontsize=8.3)
        ax.set_title(title, fontsize=9.0)
    axes[0, 0].set_ylabel("Mean Δ Joint Miss (pp)")
    axes[1, 0].set_ylabel("Mean Δ Joint Miss (pp)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, frameon=True, facecolor=PANEL, edgecolor=GRID, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, 0.995))
    fig.suptitle("M2: Static + IF32 Filtering Effect on Joint Miss Across Three Datasets (+ more misses, − fewer misses)", fontsize=10.8, fontweight="bold", y=1.045)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save_fig(fig, "fig2_joint_miss_matched_fpr")


def make_fig3():
    """Fig 3: M3 — Common-error shifts across all 3 datasets + non-tautological poison-vs-clean Cliff's delta."""
    shift_sources = [
        ("BODMAS T3\n(Temporal)", "track3_temporal_m3_mechanism_shifts.csv"),
        ("EMBER2018\n(LGB)", "track5_ember2018_m3_mechanism_shifts.csv"),
        ("EMBER2024\n(LGB)", "track6_ember2024_m3_mechanism_shifts.csv"),
    ]
    feats = ["rank_VMC", "rank_BGS", "eval_p", "trig_abs_shap_share"]
    flabels = ["rank(VMC)", "rank(BGS)", "Eval Prob p", "Trigger\n|SHAP| Share"]
    cols = [SLATE, BLUE, TEAL]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.85), gridspec_kw={"width_ratios": [1.3, 1.0]})
    x = np.arange(len(feats))
    w = 0.25
    for i, (lbl, fname) in enumerate(shift_sources):
        p = OUT_DIR / fname
        if not p.exists():
            continue
        df = pd.read_csv(p)
        sub = df[(df["arm"] == "static_spread_10") & (df["filter"] == "IF32") & (df["subset"] == "common")]
        if "learner" in sub.columns:
            sub = sub[sub["learner"] == "LightGBM"]
        vals = []
        for f in feats:
            r = sub[sub["feature"] == f]
            vals.append(float(r["delta_mean"].mean()) if len(r) else 0.0)
        ax1.bar(x + (i - 1.0) * w, vals, width=w, color=cols[i], label=lbl.replace("\n", " "), edgecolor=BG, linewidth=0.4)
    ax1.axhline(0.0, color=INK, linewidth=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels(flabels, fontsize=8.3)
    ax1.set_ylabel("Mean Shift (IF32 − Unfiltered)")
    ax1.set_title("(a) Mechanism Shifts on Common Evading Errors", fontsize=9.5)
    ax1.grid(axis="y", color=GRID, linestyle="--", linewidth=0.55, alpha=0.7)
    ax1.set_axisbelow(True)
    ax1.legend(frameon=True, facecolor=PANEL, edgecolor=GRID, fontsize=7.6, loc="lower left")

    # Panel (b): Non-tautological poison-vs-clean Cliff's delta across EMBER2018 & EMBER2024 & BODMAS T2
    p_rows = []
    for ds_lbl, fname in [
        ("E18", "track5_ember2018_m3_poison_separation.csv"),
        ("E24", "track6_ember2024_m3_poison_separation.csv"),
    ]:
        p = OUT_DIR / fname
        if p.exists():
            dfp = pd.read_csv(p)
            gp = dfp.groupby(["learner", "arm", "filter"], as_index=False)["cliffs_delta_poison_vs_clean"].mean()
            for r in gp.itertuples():
                if r.arm == "static_spread_10" or (r.arm == "reduced_aware" and r.filter == "IF32"):
                    lrn_s = "LGB" if r.learner == "LightGBM" else "HGB"
                    arm_s = "Stat" if r.arm == "static_spread_10" else "Orac"
                    p_rows.append((f"{ds_lbl} {lrn_s} {arm_s} {r.filter}", float(r.cliffs_delta_poison_vs_clean)))
    t1p = OUT_DIR / "track1_m3_poison_clean_parity.csv"
    if t1p.exists():
        d1 = pd.read_csv(t1p)
        for src, nm in [("raw_X_top32", "BOD T1 IF32-raw"), ("shap_Phi_top32", "BOD T1 IF32-SHAP")]:
            sub1 = d1[(d1["arm"] == "static_spread_10") & (d1["top32_source"] == src)]
            if len(sub1):
                p_rows.append((nm, float(sub1["cliffs_delta_poison_vs_clean"].mean())))

    if p_rows:
        labels, vals = zip(*p_rows)
        y_pos = np.arange(len(p_rows))
        bar_cols = [BLUE if v >= 0 else ORANGE for v in vals]
        ax2.barh(y_pos, vals, color=bar_cols, edgecolor=BG, height=0.68)
        ax2.axvline(0.0, color=INK, linewidth=0.9)
        ax2.set_xlim(-0.5, 1.08)
        ax2.set_yticks(y_pos)
        ax2.set_yticklabels(labels, fontsize=7.5)
        ax2.set_xlabel("Cliff's Delta (Poison vs. Clean Benign Score)")
        ax2.set_title("(b) Poison Separation (Non-Tautological)", fontsize=9.5)
        ax2.grid(axis="x", color=GRID, linestyle="--", linewidth=0.55, alpha=0.7)
        ax2.set_axisbelow(True)

    fig.suptitle("M3: Mechanism Diagnostics Across BODMAS, EMBER2018, and EMBER2024", fontsize=11.0, fontweight="bold", y=1.03)
    fig.tight_layout()
    save_fig(fig, "fig3_mechanism_shifts")


def make_fig4():
    """Fig 4: M4 — One-sided vs. two-sided symmetric deviation AUROC across all 5 tracks (mean + EMBER2018/2024 inverted seeds)."""
    sources = [
        ("BODMAS T1\n(Archived LGB)", "track1_m4_twosided_results.csv"),
        ("BODMAS T2\n(Fam-Disj LGB/HGB)", "track2_m4_twosided.csv"),
        ("BODMAS T3\n(Temporal LGB)", "track3_temporal_m4.csv"),
        ("EMBER2018 T5\n(LGB, 5 seeds)", "track5_ember2018_m4_twosided.csv"),
        ("EMBER2024 T6\n(LGB, 5 seeds)", "track6_ember2024_m4_twosided.csv"),
    ]
    arm_order = ["static_spread_10", "asr_only", "vmc_aware", "reduced_aware"]
    arm_names = {"static_spread_10": "Static", "asr_only": "ASR", "vmc_aware": "Proxy", "reduced_aware": "Oracle"}

    fig, axes = plt.subplots(1, 5, figsize=(12.2, 3.3), sharey=True)
    for ax, (title, fname) in zip(axes, sources):
        df = pd.read_csv(OUT_DIR / fname)
        sub = df[df["method"] == "Reduced"]
        arms = [a for a in arm_order if a in set(sub["arm"])]
        x = np.arange(len(arms))
        w = 0.36
        v1 = [float(sub[sub["arm"] == a]["one_sided_auroc"].mean()) for a in arms]
        v2 = [float(sub[sub["arm"] == a]["sym_dev_auroc"].mean()) for a in arms]
        ax.bar(x - w / 2, v1, width=w, color=SLATE, label="1-sided (upper)", edgecolor=BG, linewidth=0.4)
        ax.bar(x + w / 2, v2, width=w, color=BLUE, label="2-sided |r_ref - 0.5|", edgecolor=BG, linewidth=0.4)
        ax.axhline(0.5, color=RED, linestyle="--", linewidth=0.85, label="Random (0.5)")
        ax.set_ylim(0.0, 1.05)
        ax.set_xticks(x)
        ax.set_xticklabels([arm_names[a] for a in arms], fontsize=8.0)
        ax.set_title(title, fontsize=8.6)
        ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.55, alpha=0.7)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Mean AUROC (Reduced)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, frameon=True, facecolor=PANEL, edgecolor=GRID, fontsize=8.2, loc="upper center", bbox_to_anchor=(0.5, 0.995))
    fig.suptitle("M4: One-Sided vs. Two-Sided AUROC Across All Three Datasets (Inversion Recovery Observed on EMBER2018 Oracle)", fontsize=10.6, fontweight="bold", y=1.06)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    save_fig(fig, "fig4_twosided_recovery")


def write_manifest_and_sums():
    def ver(mod):
        try:
            m = __import__(mod)
            return getattr(m, "__version__", "ok")
        except Exception:
            return "missing"

    aic_path = Path(os.environ.get("ISOLATION_PROFILE_PATH", "/run/isolation/active-profile.json"))
    aic = json.loads(aic_path.read_text(encoding="utf-8")) if aic_path.exists() else {}
    manifest = {
        "bundle_name": "eval_3dataset_m1_m4_rebuild",
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "libraries": {m: ver(m) for m in ("numpy", "scipy", "pandas", "sklearn", "lightgbm", "shap", "lief", "pefile", "matplotlib")},
        "isolation_profile": aic.get("profile", "unknown"),
        "isolation_worker_egress": aic.get("worker_egress", "unknown"),
        "datasets_evaluated": ["BODMAS (134,435 x 2,381)", "EMBER2018 v2 (80,500 split, 2,381d)", "EMBER2024 v3 PE (80,500 split, 2,568d, strict read-only)"],
        "scope_notes": [
            "All ML training/retraining from scratch, TreeSHAP, sanitization, and PE parsing executed inside isolated Kali VM (upgraded to 24 vCPUs / 11 GiB RAM for EMBER2024 parallel completion).",
            "Track 1: zero-retrain M2/M3/M4 audit on archived BODMAS-50K LightGBM models (seeds 17, 29, 43, 500 rounds).",
            "Track 2: rebuilt 5-seed family-disjoint BODMAS x LightGBM (500 rounds) & HistGradientBoostingClassifier (200 iter).",
            "Track 3: chronological temporal-drift BODMAS (<2020 -> >=2020), LightGBM 5 seeds (500 rounds) + Gap 2 M3 shifts.",
            "Track 4: Phase 2A real benign PE problem-space 3-gate proof (10 fixtures / 30 variants; zero disarmed/real malware executed).",
            "Track 5: EMBER2018 v2 (fit=50k, 4% benign poison, 5 seeds, LightGBM 300 rounds, eval=5k+5k; HGB 150 iter, fit=20k, eval=3k+3k).",
            "Track 6: EMBER2024 v3 PE (fit=50k, 4% benign poison, 5 seeds, LightGBM 300 rounds, eval=5k+5k; HGB 150 iter, fit=20k, eval=3k+3k; streamed strictly read-only, diff_bytes=0).",
            "Zero fabricated numbers; xgboost unavailable offline (replaced by HistGradientBoostingClassifier).",
        ],
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    lines = []
    for p in sorted(OUT_DIR.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            rel = p.relative_to(OUT_DIR).as_posix()
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"{h}  {rel}")
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  wrote manifest.json and SHA256SUMS.txt ({len(lines)} files)", flush=True)


def main():
    print("=== BUILDING 3-DATASET FIGURES, MANIFEST & SHA256SUMS ===", flush=True)
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    write_manifest_and_sums()
    print("=== BUNDLE READY ===", flush=True)


if __name__ == "__main__":
    main()
