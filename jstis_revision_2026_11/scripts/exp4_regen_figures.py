import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

import os
REPO = Path(os.environ.get("XSENTINEL_ROOT", Path(__file__).resolve().parents[1]))
REV_DIR = REPO / "jstis_rev_2026_11_22"
FIG_DIR = REV_DIR / "outputs/figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif", "Times New Roman", "Liberation Serif"],
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 300,
})


def make_fig1():
    rows = []
    for ds in ("EMBER2018", "EMBER2024"):
        j = json.loads((REPO / f"outputs/primary/{ds}/protocol_v2/results.json").read_text(encoding="utf-8"))
        for r in j["rows"]:
            ev = r["evaluation"]["results"]["reduced"]
            rows.append({
                "dataset": ds,
                "seed": int(r["seed"]),
                "family": r["family"],
                "rate": float(r["rate"]),
                "confirmed": bool(r["independently_confirmed_strong_and_stealth"]),
                "asr": ev["asr_eligible"]["rate"] * 100.0,
                "recall": ev["methods"]["X_primary_reduced"]["recall_successful_eligible"]["rate"] * 100.0,
            })
    assert len(rows) == 54

    fam_colors = {
        "concentrated_structural": "#1b6ca8",
        "spread_structural": "#d95f02",
        "cross_3view_stress": "#7570b3",
    }
    rate_markers = {0.005: "o", 0.01: "^", 0.02: "s"}

    fig, ax = plt.subplots(figsize=(7.6, 5.2))
    ax.axvline(50.0, color="#888888", linestyle="--", linewidth=0.9, zorder=1)
    ax.text(50.8, 82.0, "ASR confirmation\ncutoff (50%)", fontsize=7.5, color="#555555", va="top")

    for r in rows:
        color = fam_colors[r["family"]]
        marker = rate_markers[r["rate"]]
        x, y = r["asr"], r["recall"]
        if r["confirmed"]:
            fc, ec, lw, alpha, z = color, "#111111", 0.7, 0.90, 4
        else:
            fc, ec, lw, alpha, z = "none", color, 1.35, 0.95, 3
        ax.scatter(x, y, s=56, marker=marker, facecolors=fc, edgecolors=ec, linewidths=lw, alpha=alpha, zorder=z)

    # Raised inset box well above any data points (y ~ 48%..80%)
    axins = ax.inset_axes([0.38, 0.51, 0.36, 0.36])
    axins.set_facecolor("#fafafa")
    cross_rows = [r for r in rows if r["family"] == "cross_3view_stress"]
    for r in cross_rows:
        color = fam_colors[r["family"]]
        marker = rate_markers[r["rate"]]
        seed_off = {17: -0.08, 29: 0.0, 43: 0.08}[r["seed"]]
        rate_off = {0.005: -0.025, 0.01: 0.0, 0.02: 0.025}[r["rate"]]
        if r["confirmed"]:
            xj = r["asr"] + rate_off * 1.2
            yj = r["recall"] + 0.38 + seed_off * 1.2 + rate_off * 0.6
            axins.scatter(xj, yj, s=42, marker=marker, facecolors=color, edgecolors="#111111", linewidths=0.7, zorder=4)
        else:
            xj = r["asr"] + rate_off * 1.2
            yj = r["recall"] + 0.10 + seed_off * 0.9 + rate_off * 0.5
            axins.scatter(xj, yj, s=42, marker=marker, facecolors="none", edgecolors=color, linewidths=1.2, zorder=3)

    axins.axhline(0.27, color="#bbbbbb", linestyle=":", linewidth=0.8)
    axins.text(97.72, 0.57, "9 confirmed (V3, y=0%)", fontsize=7.0, color="#333333", fontweight="bold")
    axins.text(97.72, 0.19, "9 unconfirmed (V2, y≤0.07%)", fontsize=7.0, color="#555555")
    axins.set_xlim(97.6, 100.35)
    axins.set_ylim(-0.04, 0.68)
    axins.set_xticks([98, 99, 100])
    axins.set_yticks([0.0])
    axins.set_yticklabels(["~0% (jittered)"])
    axins.tick_params(labelsize=7.0)
    axins.set_title("Cross-View cluster (18 runs, recall ≈ 0%)", fontsize=7.5, pad=3)
    for spine in axins.spines.values():
        spine.set_edgecolor("#777777")
        spine.set_linewidth(0.8)

    legend_handles = [
        Patch(facecolor=fam_colors["concentrated_structural"], edgecolor="none", label="Concentrated (C)"),
        Patch(facecolor=fam_colors["spread_structural"], edgecolor="none", label="Spread Structural (S)"),
        Patch(facecolor=fam_colors["cross_3view_stress"], edgecolor="none", label="Cross-View Stress (X)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="none", markeredgecolor="#222222", markeredgewidth=1.2, markersize=6.5, label="Rate 0.5%"),
        Line2D([0], [0], marker="^", color="none", markerfacecolor="none", markeredgecolor="#222222", markeredgewidth=1.2, markersize=6.5, label="Rate 1.0%"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor="none", markeredgecolor="#222222", markeredgewidth=1.2, markersize=6.5, label="Rate 2.0%"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#222222", markeredgecolor="#111111", markersize=6.5, label="Confirmed (filled)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="none", markeredgecolor="#222222", markeredgewidth=1.3, markersize=6.5, label="Unconfirmed (hollow)"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", frameon=True, framealpha=0.95, ncol=1, fontsize=7.6)

    ax.set_xlim(5.0, 104.0)
    ax.set_ylim(-4.0, 86.0)
    ax.set_xlabel("Clean-Original Eligible Attack Success Rate — ASR (%)")
    ax.set_ylabel("Reduced Detection Recall on Successful Attacks (%)")
    ax.set_title("Frozen Benchmark: Reduced Recall vs. ASR Across 54 Configurations")
    ax.grid(True, linestyle=":", alpha=0.35)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_recall_vs_asr.png", dpi=300)
    fig.savefig(FIG_DIR / "fig1_recall_vs_asr.pdf")
    plt.close(fig)
    print("Saved fig1_recall_vs_asr.{png,pdf}")


def make_fig2():
    rs = json.loads((REPO / "src/xsentinel/assets/research_status_2026_10_28.json").read_text(encoding="utf-8"))
    budgets = rs["clean_budgets"]["budgets"]
    cb_rows = rs["clean_budgets"]["rows"]
    same_fpr_rows = rs["same_fpr"]["rows"]

    fig, axes = plt.subplots(1, 2, figsize=(8.4, 4.1), sharey=True)
    for idx_ax, (ax, ds, title) in enumerate(zip(axes, ("EMBER2018", "EMBER2024"),
                                                 ("EMBER2018 Restricted (12 runs)", "EMBER2024 Restricted (3 runs)"))):
        full_vals = [next(r["tpr"] * 100.0 for r in cb_rows if r["dataset"] == ds and r["method"] == "Full" and r["budget"] == b) for b in budgets]
        bpg_vals = [next(r["tpr"] * 100.0 for r in cb_rows if r["dataset"] == ds and r["method"] == "BPG" and r["budget"] == b) for b in budgets]
        red_val = next(r["tpr"] * 100.0 for r in same_fpr_rows if r["dataset"] == ds and r["cohort"] == "restricted" and r["method"] == "Reduced")

        ax.plot(budgets, full_vals, marker="o", linewidth=2.0, markersize=6, color="#1b6ca8", label="Full (VMC + BPG)")
        ax.plot(budgets, bpg_vals, marker="D", linewidth=1.6, linestyle="-.", markersize=5, color="#40976d", label="BPG (clean Behavioral gap)")
        ax.axhline(red_val, color="#d95f02", linestyle="--", linewidth=1.7, label=f"Reduced (0 clean fit): {red_val:.2f}%")

        if ds == "EMBER2018":
            pub_val = 16.17
            ax.scatter([20000], [pub_val], marker="*", s=180, color="#7570b3", edgecolors="#111111", linewidths=0.7, zorder=5,
                       label="Public-Shadow20K (BODMAS): 16.17%")
            ax.annotate(f"Public-Shadow20K\n({pub_val:.2f}%)", xy=(20000, pub_val), xytext=(24000, 6.0),
                        fontsize=7.6, color="#4b4587", fontweight="bold",
                        arrowprops=dict(arrowstyle="->", color="#7570b3", lw=1.0))

        ax.set_xscale("log")
        ax.set_xticks(budgets)
        ax.set_xticklabels(["1K", "5K", "10K", "50K", "200K"])
        ax.set_xlabel("Trusted Labelled Clean-Fit Budget (samples)")
        ax.set_title(title)
        ax.set_ylim(0.0, 72.0)
        ax.grid(True, linestyle=":", alpha=0.35)
        # Put legend cleanly in upper-left on left panel (max curve is 44.7%) and lower-right on right panel
        loc = "upper left" if idx_ax == 0 else "lower right"
        ax.legend(loc=loc, fontsize=7.3, frameon=True, framealpha=0.94)

    axes[0].set_ylabel("TPR (%) at Empirical Final FPR ≤ 1%")
    fig.suptitle("Clean-Data Budget Sensitivity (Excluding Circular Internal Shadow)", fontsize=10.5, y=0.99)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_clean_data_budgets.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig2_clean_data_budgets.pdf", bbox_inches="tight")
    plt.close(fig)
    print("Saved fig2_clean_data_budgets.{png,pdf}")


def make_fig3():
    m3_csv = REV_DIR / "source_from_zip/nested_unique/outputs/jstis_revision_2026_11_09/followup/summary/macro_seed_summary.csv"
    m3_rows = list(csv.DictReader(m3_csv.open(encoding="utf-8")))
    exp3_rows = list(csv.DictReader((REV_DIR / "outputs/exp3_bodmas_adaptive/macro_summary.csv").open(encoding="utf-8")))
    exp2_rows = list(csv.DictReader((REV_DIR / "outputs/exp2_training_sanitization/macro_sanitization_summary.csv").open(encoding="utf-8")))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.6), gridspec_kw={"width_ratios": [1.12, 1.0]})

    arm_entries = [
        ("V2 ASR-only\n(ASR=99.98%)", "m3", "EMBER2018", "asr_only"),
        ("V2 VMC-aware\n(ASR=98.42%)", "m3", "EMBER2018", "vmc_aware"),
        ("V3 ASR-only\n(ASR=99.62%)", "m3", "EMBER2024", "asr_only"),
        ("V3 VMC-aware\n(ASR=95.60%)", "m3", "EMBER2024", "vmc_aware"),
        ("BODMAS ASR-only\n(ASR=98.51%)", "exp3", "BODMAS", "asr_only"),
        ("BODMAS VMC-aware\n(ASR=68.25%)", "exp3", "BODMAS", "vmc_aware"),
        ("BODMAS Red.-aware\n(ASR=69.67%)", "exp3", "BODMAS", "reduced_aware"),
    ]
    x = np.arange(len(arm_entries))
    w = 0.25
    m_specs = [
        ("Reduced", "X_primary_reduced", "Reduced", "#d95f02"),
        ("Full (sec.)", "X_primary_full", "Full", "#1b6ca8"),
        ("Raw-kNN-top32", "raw_knn_top32", "Raw_kNN_top32", "#7570b3"),
    ]
    for k, (lbl, m3_m, exp3_m, col) in enumerate(m_specs):
        vals, errs = [], []
        for _, src, ds, arm in arm_entries:
            if src == "m3":
                row = next(r for r in m3_rows if r["dataset"] == ds and r["kind"] == "adaptive" and r["label"] == arm and r["method"] == m3_m)
                vals.append(float(row["macro_recall"]) * 100.0)
                errs.append(float(row["recall_sample_sd"]) * 100.0)
            else:
                row = next(r for r in exp3_rows if r["arm"] == arm and r["method"] == exp3_m)
                vals.append(float(row["mean_recall_pct"]))
                errs.append(float(row["sd_recall_pct"]))
        bars = ax1.bar(x + (k - 1) * w, vals, w, yerr=errs, capsize=2.5, color=col, label=lbl,
                       edgecolor="#222222", linewidth=0.5, error_kw={"lw": 0.9})
        for b_rect, v, err in zip(bars, vals, errs):
            if v < 2.2:
                # Place label cleanly ABOVE error bar cap so it never overlaps!
                y_txt = v + err + 1.3
                ax1.text(b_rect.get_x() + b_rect.get_width() / 2.0, y_txt, f"{v:.1f}" if v > 0 else "0",
                         ha="center", va="bottom", fontsize=6.6, color=col, fontweight="bold")

    ax1.axvline(1.5, color="#cccccc", linestyle="--", lw=0.8)
    ax1.axvline(3.5, color="#cccccc", linestyle="--", lw=0.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels([e[0] for e in arm_entries], fontsize=7.0, rotation=20, ha="right")
    ax1.set_ylabel("Detection Recall (%) at 1% Cal. Threshold")
    ax1.set_title("(a) Adaptive Poisoning Collapses Detection Recall")
    ax1.set_ylim(0, 88)
    ax1.grid(True, axis="y", linestyle=":", alpha=0.35)
    ax1.legend(loc="upper right", fontsize=7.4, frameon=True)

    san_methods = [
        ("No Filter (Pre-ASR)", None),
        ("IF-Top32 (SHAP)", "IF_Top32_SHAP"),
        ("Spectral (SHAP-All)", "Spectral_SHAP_All"),
        ("Spectral (Leaf-Idx)", "Spectral_LeafIndex"),
        ("ActClust-SHAP (5%)", "ActClust_SHAP_Top5pct"),
        ("ActClust-Leaf (5%)", "ActClust_Leaf_Top5pct"),
        ("Random Ctrl (5%)", "Random_Control_5pct"),
    ]
    y_pos = np.arange(len(san_methods))
    h = 0.36
    for atk, atk_lbl, alpha_v, offset in [
        ("static_spread_10", "Static Spread-10", 0.85, -h / 2),
        ("reduced_aware", "Adaptive Reduced-aware", 1.0, +h / 2),
    ]:
        post_vals, post_sds, pois_recs = [], [], []
        for _, mkey in san_methods:
            if mkey is None:
                row = next(r for r in exp2_rows if r["attack"] == atk and r["method"] == "IF_Top32_SHAP")
                post_vals.append(float(row["mean_pre_asr_pct"]))
                post_sds.append(0.0)
                pois_recs.append(None)
            else:
                row = next(r for r in exp2_rows if r["attack"] == atk and r["method"] == mkey)
                post_vals.append(float(row["mean_post_asr_pct"]))
                post_sds.append(float(row["sd_post_asr_pct"]))
                pois_recs.append(float(row["mean_poison_recall_pct"]))
        col_bar = "#5b8db8" if atk == "static_spread_10" else "#c94c4c"
        bars = ax2.barh(y_pos + offset, post_vals, h, xerr=post_sds, capsize=2.5, color=col_bar,
                        alpha=alpha_v, label=atk_lbl, edgecolor="#222222", linewidth=0.5, error_kw={"lw": 0.9})
        for br, pv, sd, pr in zip(bars, post_vals, post_sds, pois_recs):
            txt = f"{pv:.1f}% (P:{pr:.1f}%)" if pr is not None else f"{pv:.1f}%"
            ax2.text(pv + sd + 1.5, br.get_y() + br.get_height() / 2.0, txt, va="center", fontsize=6.7, color="#222222")

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([s[0] for s in san_methods], fontsize=7.6)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 120)
    ax2.set_xlabel("Post-Sanitization Attack Success Rate — ASR (%) [P: Poison Recall]")
    ax2.set_title("(b) Training-Time Sanitization on BODMAS-50K (5% Budget)", pad=20)
    ax2.grid(True, axis="x", linestyle=":", alpha=0.35)
    # Place legend cleanly above Panel (b) axes so ZERO bars or text labels are covered!
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.005), ncol=2, fontsize=7.5, frameon=True, framealpha=0.95)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_adaptive_and_sanitization.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig3_adaptive_and_sanitization.pdf", bbox_inches="tight")
    plt.close(fig)
    print("Saved fig3_adaptive_and_sanitization.{png,pdf}")


def main():
    make_fig1()
    make_fig2()
    make_fig3()


if __name__ == "__main__":
    main()
