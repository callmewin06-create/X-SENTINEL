"""Build 3-dataset SUPPLEMENTARY_MATERIAL_ANONYMOUS.md directly from verified CSV/JSON artifacts."""
from __future__ import annotations

import os

import json
from pathlib import Path
import pandas as pd

EXP = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
OUT = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "paper_build/SUPPLEMENTARY_MATERIAL_ANONYMOUS.md"
OUT.parent.mkdir(parents=True, exist_ok=True)


def md_table(df: pd.DataFrame, max_rows: int = 80) -> str:
    d = df.head(max_rows).copy()
    for c in d.select_dtypes(include=["float64", "float32"]).columns:
        d[c] = d[c].map(lambda v: f"{v:.4f}" if pd.notna(v) else "—")
    cols = list(d.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in d.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(lines)


def main():
    parts = [
        "# Anonymous Supplementary Material (Three-Dataset Evaluation)",
        "",
        "Generated directly from SHA256-verified experimental CSV/JSON artifacts across `BODMAS`, `EMBER2018` (`v2`, `2,381` features), and `EMBER2024` (`v3` PE, `2,568` features). All identifying user paths, emails, and host metadata are excluded.",
        "",
        "## Table S-I. Track 1 Archived BODMAS-50K — IF32 Clean vs. Poisoned Top-32 Feature Parity",
        md_table(pd.read_csv(EXP / "track1_m3_poison_clean_parity.csv")[
            ["seed", "arm", "top32_source", "poisons_removed", "poisons_removed_archived_exp2", "auc_poison_vs_clean", "cliffs_delta_poison_vs_clean", "overlap_with_clean_top32"]
        ]),
        "",
        "*(Note: Archived `exp2` ran `IsolationForest` on **SHAP attributions** `Phi_top32`, whereas our `IF32` runs `IsolationForest` on **raw features** `X_p_ben[:, top32]`, matching the main protocol.)*",
        "",
        "## Table S-II. Track 1 Paired Shared-Source Comparison (`ASR-only` vs. `Proxy`)",
        md_table(pd.read_csv(EXP / "track1_paired_shared_source.csv")[
            ["seed", "n_asr_only_succ", "n_proxy_succ", "n_intersection", "kept_asr_only_pct", "gap_own_pp", "gap_I_pp"]
        ]),
        "",
        "## Table S-III. Track 2 Family-Disjoint BODMAS — All Pre-Registered Filters (`Static`, `Reduced`)",
        md_table(pd.read_csv(EXP / "track2_m2_paired_deltas.csv").query("arm == 'static_spread_10' and method == 'Reduced'")[
            ["learner", "filter", "op_mode", "n_seeds", "mean_delta_asr_pp", "mean_delta_h_over_e_pp", "mean_delta_joint_pp", "n_joint_inc", "n_joint_dec", "mean_delta_pauc01"]
        ]),
        "",
        "## Table S-IV. Track 2 Paired Shared-Source Comparison (`ASR-only` vs. `Proxy`)",
        md_table(pd.read_csv(EXP / "track2_paired_shared_source.csv")[
            ["learner", "seed", "n_asr_only_succ", "n_proxy_succ", "n_intersection", "kept_asr_only_pct", "gap_own_pp", "gap_I_pp"]
        ]),
        "",
        "## Table S-V. Track 3 Temporal-Drift (`<2020 -> >=2020`, `LightGBM`) — Paired Deltas (`Static`, `Reduced`)",
        md_table(pd.read_csv(EXP / "track3_temporal_m2_paired_deltas.csv").query("arm == 'static_spread_10' and method == 'Reduced'")[
            ["filter", "op_mode", "n_seeds", "mean_delta_asr_pp", "mean_delta_h_over_e_pp", "mean_delta_joint_pp", "n_joint_inc", "n_joint_dec", "mean_delta_pauc01"]
        ]),
        "",
        "## Table S-VI. Track 3 Temporal-Drift M3 Mechanism Shifts (`Static`, Common Errors)",
        md_table(pd.read_csv(EXP / "track3_temporal_m3_mechanism_shifts.csv").query("subset == 'common'").groupby(["filter", "feature"], as_index=False)[["none_mean", "flt_mean", "delta_mean"]].mean()),
        "",
        "## Table S-VII. Phase 2A Expanded Real Benign PE 3-Gate Verification (`10` Fixtures, `30` Variants)",
        md_table(pd.read_csv(EXP / "track4_phase2a_expanded_summary.csv")[
            ["fixture", "operator", "n_sections", "gate1_pass", "checksum_match", "gate2_status", "gate3_extract_ok", "extract_determinism_max_diff", "clean_mal_prob", "reduced", "alert_1sided", "alert_2sided"]
        ], max_rows=40),
        "",
        "## Table S-VIII. Track 5 EMBER2018 v2 (`2,381`d) — All Filters (`Static`, `Reduced`/`Full`/`VMC`/`BGS`, `matched_fpr_0.5pct` & `native_cal`)",
        md_table(pd.read_csv(EXP / "track5_ember2018_m2_paired_deltas.csv").query("arm == 'static_spread_10' and method in ['Reduced','Full','VMC','BGS'] and op_mode in ['matched_fpr_0.5pct','native_cal']")[
            ["learner", "filter", "method", "op_mode", "n_seeds", "mean_delta_asr_pp", "mean_delta_h_over_e_pp", "mean_delta_joint_pp", "n_joint_inc", "n_joint_dec", "mean_delta_pauc01"]
        ], max_rows=80),
        "",
        "## Table S-IX. Track 6 EMBER2024 v3 PE (`2,568`d) — All Filters (`Static`, `Reduced`/`Full`/`VMC`/`BGS`, `matched_fpr_0.5pct` & `native_cal`)",
        md_table(pd.read_csv(EXP / "track6_ember2024_m2_paired_deltas.csv").query("arm == 'static_spread_10' and method in ['Reduced','Full','VMC','BGS'] and op_mode in ['matched_fpr_0.5pct','native_cal']")[
            ["learner", "filter", "method", "op_mode", "n_seeds", "mean_delta_asr_pp", "mean_delta_h_over_e_pp", "mean_delta_joint_pp", "n_joint_inc", "n_joint_dec", "mean_delta_pauc01"]
        ], max_rows=80),
        "",
        "## Table S-X. EMBER2018 & EMBER2024 M3 Mechanism Shifts (`LightGBM`, `Static`, `IF32`, Common Errors) & Poison Separation",
        md_table(pd.concat([
            pd.read_csv(EXP / "track5_ember2018_m3_mechanism_shifts.csv").assign(ds="EMBER2018"),
            pd.read_csv(EXP / "track6_ember2024_m3_mechanism_shifts.csv").assign(ds="EMBER2024"),
        ]).query("learner == 'LightGBM' and arm == 'static_spread_10' and filter == 'IF32' and subset == 'common'").groupby(["ds", "feature"], as_index=False)[["none_mean", "flt_mean", "delta_mean"]].mean()),
        "",
        md_table(pd.concat([
            pd.read_csv(EXP / "track5_ember2018_m3_poison_separation.csv"),
            pd.read_csv(EXP / "track6_ember2024_m3_poison_separation.csv"),
        ]).groupby(["dataset", "learner", "arm", "filter"], as_index=False)[["poisons_removed", "poisons_total", "cliffs_delta", "cliffs_delta_poison_vs_clean"]].mean()),
        "",
        "## Table S-XI. EMBER2018 & EMBER2024 Per-Seed M4 Two-Sided Audit (`Proxy` & `Oracle`, `Reduced`)",
        md_table(pd.concat([
            pd.read_csv(EXP / "track5_ember2018_m4_twosided.csv"),
            pd.read_csv(EXP / "track6_ember2024_m4_twosided.csv"),
        ]).query("arm in ['vmc_aware','reduced_aware'] and method == 'Reduced'")[
            ["dataset", "seed", "arm", "one_sided_auroc", "sym_dev_auroc", "one_sided_recall_pct", "split_tail_recall_pct", "split_tail_recall_low_pct", "ben_median", "mal_succ_median"]
        ], max_rows=40),
        "",
        "## Split Audits & Matched-FPR Tie Deviations (All 5 Tracks / 3 Datasets)",
        "```json",
        json.dumps({
            "family_disjoint_bodmas": json.loads((EXP / "bodmas_family_split_audit.json").read_text()),
            "temporal_bodmas": json.loads((EXP / "bodmas_temporal_split_audit.json").read_text()),
            "ember2018_role_counts": json.loads((EXP / "ember2018_split_audit.json").read_text())["role_counts"],
            "ember2024_role_counts": json.loads((EXP / "ember2024_split_audit.json").read_text())["role_counts"],
            "fpr_tie_audit": json.loads((EXP / "statistical_audit.json").read_text())["fpr_tie_audit"],
        }, indent=2),
        "```",
    ]
    OUT.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"SUPP_WRITTEN: {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
