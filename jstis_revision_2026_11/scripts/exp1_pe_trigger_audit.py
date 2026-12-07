import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

import os
REPO = Path(os.environ.get("XSENTINEL_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(REPO / "src"))

from xsentinel.schema import get_schema, V2_PRIMARY, V3_PRIMARY

OUT_DIR = REPO / "jstis_rev_2026_11_22/outputs/exp1_pe_audit"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SRC_ZIP = REPO / "jstis_rev_2026_11_22/source_from_zip/nested_unique/outputs/jstis_revision_2026_11_09"

s2 = get_schema(V2_PRIMARY)
s3 = get_schema(V3_PRIMARY)
SCHEMAS = {"EMBER2018": s2, "EMBER2024": s3}

SECTION_COUNT_NAMES = {
    "section.num_sections",
    "section.num_zero_size_sections",
    "section.num_unnamed_sections",
    "section.num_read_and_execute_sections",
    "section.num_write_sections",
}
UINT8_FIELDS = {
    "header.optional.major_linker_version",
    "header.optional.minor_linker_version",
}
UINT16_FIELDS = {
    "header.optional.major_image_version",
    "header.optional.minor_image_version",
    "header.optional.major_operating_system_version",
    "header.optional.minor_operating_system_version",
    "header.optional.major_subsystem_version",
    "header.optional.minor_subsystem_version",
}
NONNEG_INT_FIELDS = SECTION_COUNT_NAMES | {
    "general.size",
    "general.vsize",
    "strings.numstrings",
    "strings.printables",
    "strings.paths",
    "strings.urls",
    "strings.registry",
    "strings.MZ",
    "header.optional.sizeof_code",
    "header.optional.sizeof_headers",
    "header.optional.sizeof_heap_commit",
    "header.optional.sizeof_image",
    "header.optional.sizeof_stack_reserve",
    "header.optional.sizeof_heap_reserve",
    "general.exports",
    "general.imports",
    "general.symbols",
    "richheader.num_pairs",
    "authenticode.num_certs",
    "pefilewarnings.num_warnings",
}


def is_int_like(v: float, tol: float = 1e-4) -> bool:
    return math.isfinite(v) and abs(v - round(v)) <= tol


def audit_trigger(dataset: str, cohort: str, subcohort: str, seed: int, family: str, rate_or_domain: str,
                  selector: str, confirmed: str, pairs: list):
    schema = SCHEMAS[dataset]
    names = schema.names
    types = schema.types
    views = schema.view_labels

    feat_map = {}
    resolved = []
    for idx, val in pairs:
        idx = int(idx)
        val = float(val)
        name = names[idx]
        ftype = types[idx]
        view = views[idx]
        feat_map[name] = (idx, val, ftype, view)
        resolved.append((idx, name, ftype, view, val))

    # Rule 1: hard_pe_size_lt_headers
    sec_vals = {n: feat_map[n][1] for n in SECTION_COUNT_NAMES if n in feat_map}
    min_sec = max((v for v in sec_vals.values() if v > 0), default=0.0)
    file_size = feat_map["general.size"][1] if "general.size" in feat_map else None
    rule1_lt_184 = False
    rule1_lt_sec_tbl = False
    rule1_detail = ""
    if file_size is not None and min_sec > 0:
        req_min_headers = 184 + 40 * min_sec
        req_sec_table_only = 40 * min_sec
        if file_size < req_min_headers:
            rule1_lt_184 = True
        if file_size < req_sec_table_only:
            rule1_lt_sec_tbl = True
        if rule1_lt_184:
            rule1_detail = f"size={file_size:g} < min_headers(184+40*{min_sec:g}={req_min_headers:g}; sec_tbl_only={req_sec_table_only:g})"

    # Rule 2: hard_windows_loader_gt96_sections
    rule2_gt96 = False
    rule2_detail = ""
    gt96_items = [(n, v) for n, v in sec_vals.items() if v > 96]
    if gt96_items:
        rule2_gt96 = True
        rule2_detail = "; ".join(f"{n}={v:g}>96" for n, v in gt96_items)

    # Rule 3: hard_field_type_or_range
    r3_reasons = []
    for n, (idx, val, ftype, view) in feat_map.items():
        if not math.isfinite(val):
            r3_reasons.append(f"{n}:nonfinite({val})")
            continue
        if n in UINT8_FIELDS:
            if not is_int_like(val) or val < 0 or val > 255:
                r3_reasons.append(f"{n}={val:g} not uint8[0..255]")
        elif n in UINT16_FIELDS:
            if not is_int_like(val) or val < 0 or val > 65535:
                r3_reasons.append(f"{n}={val:g} not uint16[0..65535]")
        elif n == "header.coff.timestamp":
            if not is_int_like(val, tol=1.0) or val < 0 or val > 4294967295:
                r3_reasons.append(f"{n}={val:g} not uint32")
        elif n in NONNEG_INT_FIELDS:
            if val < 0 or not is_int_like(val):
                r3_reasons.append(f"{n}={val:g} negative/non-int")
        elif n == "strings.entropy" or n == "general.entropy" or n.endswith(".entropy"):
            if val < 0 or val > 8.0:
                r3_reasons.append(f"{n}={val:g} outside [0,8]")
        elif n.startswith("histogram.") or n.startswith("byteentropy.") or n.startswith("strings.printabledist_"):
            if val < 0 or val > 1.0 + 1e-6:
                r3_reasons.append(f"{n}={val:g} outside [0,1]")
        elif n.startswith("general.has_") or n.startswith("warning.") or n.endswith(".has_relocs") or n.endswith(".has_dynamic_relocs"):
            if val not in (0.0, 1.0):
                r3_reasons.append(f"{n}={val:g} not binary {{0,1}}")

    if "section.num_sections" in feat_map:
        nsec = feat_map["section.num_sections"][1]
        for sn, sv in sec_vals.items():
            if sn != "section.num_sections" and sv > nsec:
                r3_reasons.append(f"{sn}={sv:g}>num_sections={nsec:g}")
    if file_size is not None and "strings.MZ" in feat_map:
        mz_cnt = feat_map["strings.MZ"][1]
        if file_size < 2 * mz_cnt:
            r3_reasons.append(f"size={file_size:g}<2*MZ({2*mz_cnt:g})")
    rule3 = bool(r3_reasons)

    # Rule 4: non_invertible_hash_or_histogram
    r4_feats = []
    for n, (idx, val, ftype, view) in feat_map.items():
        if ftype == "hash_bucket" or n.startswith("histogram.") or n.startswith("byteentropy.") or n.startswith("strings.printabledist_"):
            r4_feats.append(f"{n}[{ftype}]")
    rule4 = bool(r4_feats)

    # Rule 5: coupled_layout_conflict
    r5_feats = []
    for n, (idx, val, ftype, view) in feat_map.items():
        if n.startswith("datadirectories.") or n.startswith("header.optional.sizeof_") or n == "general.vsize" or n.startswith("section.") and (".size" in n or ".vsize" in n or ".entropy" in n):
            r5_feats.append(n)
    rule5 = bool(r5_feats)

    any_hard = rule1_lt_184 or rule2_gt96 or rule3
    any_barrier = any_hard or rule4 or rule5

    return {
        "cohort": cohort,
        "subcohort": subcohort,
        "dataset": dataset,
        "seed": seed,
        "family": family,
        "rate_or_domain": rate_or_domain,
        "selector": selector,
        "confirmed": confirmed,
        "num_features": len(pairs),
        "hard_pe_size_lt_headers": rule1_lt_184,
        "hard_pe_size_lt_sec_table_only": rule1_lt_sec_tbl,
        "hard_windows_loader_gt96_sections": rule2_gt96,
        "hard_field_type_or_range": rule3,
        "non_invertible_hash_or_histogram": rule4,
        "coupled_layout_conflict": rule5,
        "any_hard_pe_violation": any_hard,
        "any_realizability_barrier": any_barrier,
        "rule1_detail": rule1_detail,
        "rule2_detail": rule2_detail,
        "rule3_detail": "; ".join(r3_reasons[:5]),
        "rule4_count": len(r4_feats),
        "rule5_count": len(r5_feats),
        "features_summary": "; ".join(f"{n}={v:g}" for _, n, _, _, v in resolved[:12]) + (" ..." if len(resolved) > 12 else ""),
    }


def main():
    rows = []

    # 1. Load 54 frozen configurations + confirmation status
    frozen_conf = {}
    for ds in ("EMBER2018", "EMBER2024"):
        res_j = json.loads((REPO / f"outputs/primary/{ds}/protocol_v2/results.json").read_text())
        for r in res_j["rows"]:
            frozen_conf[(ds, int(r["seed"]), r["family"], float(r["rate"]))] = bool(r["independently_confirmed_strong_and_stealth"])

    for p in sorted(REPO.glob("outputs/primary/*/protocol_v2/seed_*/*/*/attack.json")):
        parts = p.relative_to(REPO).parts
        ds = parts[2]
        seed = int(parts[4].split("_")[1])
        fam = parts[5]
        rate = float(parts[6].split("_")[1])
        j = json.loads(p.read_text())
        trig = j["trigger"]
        pairs = list(zip(trig["indices"], trig["values"]))
        conf = frozen_conf[(ds, seed, fam, rate)]
        rows.append(audit_trigger(ds, "frozen", fam, seed, fam, f"{rate:.3f}", "legacy_rare", str(conf), pairs))

    # 2. Load fresh confirmation status from followup/summary/all_attempts.csv
    fresh_conf = {}
    all_att_csv = SRC_ZIP / "followup/summary/all_attempts.csv"
    with all_att_csv.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            # key by (dataset, seed, fingerprint)
            fresh_conf[(row["dataset"], int(row["seed"]), row["fingerprint"])] = row.get("confirmed", "")

    # 3. 36 fresh static attempts + 12 fresh adaptive winners
    for ds in ("EMBER2018", "EMBER2024"):
        for seed in (17, 29, 43):
            cell_dir = SRC_ZIP / f"attacks_v2/{ds}/seed_{seed}"
            stat_list = json.loads((cell_dir / "static_attempts.json").read_text())
            for item in stat_list:
                trig = item["trigger"]
                pairs = list(zip(trig["indices"], trig["values"]))
                fp = item["fingerprint"]
                conf = fresh_conf.get((ds, seed, fp), "Unknown")
                rows.append(audit_trigger(
                    ds, "fresh_static", item["profile"], seed, item["profile"],
                    item["profile"], item["selector"], str(conf), pairs
                ))
            for arm in ("asr_only", "vmc_aware"):
                arm_j = json.loads((cell_dir / f"{arm}.json").read_text())
                sel = arm_j["selected"]
                fp = sel["fingerprint"]
                conf = fresh_conf.get((ds, seed, fp), "Unknown")
                rows.append(audit_trigger(
                    ds, "fresh_adaptive", arm, seed, arm, "vector_stress", arm, str(conf), sel["trigger"]
                ))

    assert len(rows) == 102, f"Expected 102 triggers, got {len(rows)}"

    # Write detailed CSV
    fieldnames = list(rows[0].keys())
    with (OUT_DIR / "all_triggers_audit.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    # Summarize by (cohort, dataset, subcohort) and overall cohorts
    groups = {}
    for r in rows:
        for key in [
            ("ALL", "ALL", "ALL"),
            (r["cohort"], "ALL", "ALL"),
            (r["cohort"], r["dataset"], "ALL"),
            (r["cohort"], r["dataset"], r["subcohort"]),
        ]:
            groups.setdefault(key, []).append(r)

    summary_rows = []
    for (coh, ds, sub), grp in sorted(groups.items()):
        n = len(grp)
        summary_rows.append({
            "cohort": coh,
            "dataset": ds,
            "subcohort": sub,
            "n_triggers": n,
            "confirmed_count": sum(1 for x in grp if x["confirmed"] == "True"),
            "hard_pe_size_lt_headers": sum(x["hard_pe_size_lt_headers"] for x in grp),
            "hard_pe_size_lt_sec_table_only": sum(x["hard_pe_size_lt_sec_table_only"] for x in grp),
            "hard_windows_loader_gt96_sections": sum(x["hard_windows_loader_gt96_sections"] for x in grp),
            "hard_field_type_or_range": sum(x["hard_field_type_or_range"] for x in grp),
            "non_invertible_hash_or_histogram": sum(x["non_invertible_hash_or_histogram"] for x in grp),
            "coupled_layout_conflict": sum(x["coupled_layout_conflict"] for x in grp),
            "any_hard_pe_violation": sum(x["any_hard_pe_violation"] for x in grp),
            "any_realizability_barrier": sum(x["any_realizability_barrier"] for x in grp),
        })

    with (OUT_DIR / "summary_by_cohort.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    summary_json = {
        "total_triggers": len(rows),
        "summary_by_cohort": summary_rows,
        "hard_violation_examples": [
            {k: r[k] for k in ("cohort", "dataset", "seed", "subcohort", "selector", "confirmed",
                               "rule1_detail", "rule2_detail", "rule3_detail")}
            for r in rows if r["any_hard_pe_violation"]
        ],
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")

    print(f"Audited {len(rows)} triggers successfully!")
    for sr in summary_rows:
        if sr["subcohort"] == "ALL" or sr["cohort"] == "frozen":
            print(f"  [{sr['cohort']:14s} | {sr['dataset']:9s} | {sr['subcohort']:23s}] "
                  f"n={sr['n_triggers']:3d} | hard_PE={sr['any_hard_pe_violation']:2d} "
                  f"(size<hdr={sr['hard_pe_size_lt_headers']:2d}, >96sec={sr['hard_windows_loader_gt96_sections']:2d}, "
                  f"range={sr['hard_field_type_or_range']:2d}) | "
                  f"non_inv={sr['non_invertible_hash_or_histogram']:2d} | layout={sr['coupled_layout_conflict']:2d} | "
                  f"any_barrier={sr['any_realizability_barrier']:2d}")


if __name__ == "__main__":
    main()
