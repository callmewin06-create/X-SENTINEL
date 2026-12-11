"""Export Figure 1 points and Table III from existing frozen result JSON files.

Only Python's standard library is used. No models or PE files are opened.
The point CSV stores rates in [0, 1]; the Table III CSV stores percentages.
All 54 frozen attempts are retained in the point CSV, including unconfirmed ones.
Table III uses the paper's ten confirmed-cohort/method comparisons and macro
averages over configurations at their original Calibration thresholds.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean


DATASETS = ("EMBER2018", "EMBER2024")
CROSS_FAMILY = "cross_3view_stress"
METHODS = {
    "TADR": ("reduced", "TADR"),
    "VMC": ("reduced", "M3_view_mass"),
    "Reduced": ("reduced", "X_primary_reduced"),
    "Full": ("full", "X_primary_full"),
}
# This is the comparison inventory printed in the revised manuscript's Table III.
TABLE_III = (
    ("EMBER2018", "restricted", "TADR"),
    ("EMBER2018", "restricted", "VMC"),
    ("EMBER2018", "restricted", "Reduced"),
    ("EMBER2018", "restricted", "Full"),
    ("EMBER2024", "restricted", "VMC"),
    ("EMBER2024", "restricted", "Reduced"),
    ("EMBER2024", "restricted", "Full"),
    ("EMBER2024", "Cross", "VMC"),
    ("EMBER2024", "Cross", "Reduced"),
    ("EMBER2024", "Cross", "Full"),
)


def rate(record):
    value = record["rate"]
    if value is not None and not 0 <= value <= 1:
        raise ValueError("A saved rate lies outside [0, 1]")
    return value


def load_records(artifact_root):
    records = []
    sources = {}
    for dataset in DATASETS:
        path = artifact_root / "outputs/primary" / dataset / "protocol_v2/results.json"
        raw = path.read_bytes()
        document = json.loads(raw)
        rows = document["rows"]
        if document["dataset"] != dataset or len(rows) != 27:
            raise ValueError("Expected exactly 27 frozen configurations for " + dataset)
        sources[path.relative_to(artifact_root).as_posix()] = hashlib.sha256(raw).hexdigest()
        for row in rows:
            if row["dataset"] != dataset or row["status"] != "complete":
                raise ValueError("Unexpected dataset or incomplete frozen record")
            if not isinstance(row["independently_confirmed_strong_and_stealth"], bool):
                raise ValueError("Confirmation must be the original Boolean flag")
            records.append(row)
    identities = {(r["dataset"], r["seed"], r["family"], r["rate"]) for r in records}
    if len(identities) != 54:
        raise ValueError("Frozen configuration identities are missing or duplicated")
    return records, sources


def build_points(records):
    points = []
    for row in sorted(records, key=lambda r: (r["dataset"], r["seed"], r["family"], r["rate"])):
        evaluation = row["evaluation"]["results"]["reduced"]
        reduced = evaluation["methods"]["X_primary_reduced"]
        points.append({
            "dataset": row["dataset"],
            "seed": row["seed"],
            "family": row["family"],
            "rate": row["rate"],
            "confirmed": row["independently_confirmed_strong_and_stealth"],
            "n_eligible": evaluation["n_eligible"],
            "n_successful_eligible": evaluation["n_successful_eligible"],
            "asr": rate(evaluation["asr_eligible"]),
            "reduced_recall": rate(reduced["recall_successful_eligible"]),
            "benign_fpr": rate(reduced["benign_fpr"]),
            "post_defense_asr": rate(reduced["post_defense_asr"]),
        })
    return points


def build_table_iii(records):
    output = []
    for dataset, cohort, method in TABLE_III:
        group = [r for r in records if r["dataset"] == dataset
                 and r["independently_confirmed_strong_and_stealth"]
                 and ((r["family"] == CROSS_FAMILY) == (cohort == "Cross"))]
        if not group:
            raise ValueError("The requested confirmed cohort is empty")
        variant, detector = METHODS[method]
        metrics = [r["evaluation"]["results"][variant]["methods"][detector] for r in group]
        row = {"cohort": dataset + " " + cohort, "method": method, "runs": len(group)}
        for column, field in (("recall_percent", "recall_successful_eligible"),
                              ("benign_fpr_percent", "benign_fpr"),
                              ("post_defense_asr_percent", "post_defense_asr")):
            values = [rate(m[field]) for m in metrics]
            if any(value is None for value in values):
                raise ValueError("A Table III denominator is undefined; do not silently drop it")
            row[column] = 100 * mean(values)
        output.append(row)
    return output


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="Historical artifact directory containing outputs/primary")
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh output directory; existing directories are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("--output must be a fresh directory")
    artifact_root = args.artifact_root.resolve()
    records, sources = load_records(artifact_root)
    points = build_points(records)
    table = build_table_iii(records)
    args.output.mkdir(parents=True, exist_ok=False)
    write_csv(args.output / "frozen_points.csv", points)
    write_csv(args.output / "table_iii.csv", table)
    print(json.dumps({
        "frozen_attempts": len(points), "table_iii_rows": len(table),
        "point_rate_units": "fraction", "table_rate_units": "percent",
        "aggregation": "macro mean of original rates, not pooled counts",
        "source_sha256": sources, "models_run": False,
    }, indent=2))


if __name__ == "__main__":
    main()
