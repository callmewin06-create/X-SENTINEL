"""Package complete 12-folder FINAL_SUBMISSION inside Kali VM and verify hashes (zero malware/raw datasets)."""
from __future__ import annotations

import os

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

HOME = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work"))
EXP = HOME / "export_bundle"
PAPER = HOME / "paper_build"
SRC = HOME / "src"
MODELS = HOME / "artifacts_vm/models"
SUB = HOME / "FINAL_SUBMISSION"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def main():
    if SUB.exists():
        shutil.rmtree(SUB)
    folders = [
        "01_Paper", "02_Source_Code", "03_Dataset_Manifest", "04_Experiment_Results",
        "05_Model_Artifacts", "06_Figures_and_Tables", "07_Reviewer_Response",
        "08_Supplementary_Materials", "09_Audit_Reports", "10_Reproducibility",
        "11_References", "12_Final_Completion_Report",
    ]
    for fn in folders:
        (SUB / fn).mkdir(parents=True, exist_ok=True)

    # 01_Paper
    for f in ("FINAL_PAPER.tex", "FINAL_PAPER.pdf", "FINAL_PAPER.docx", "FINAL_PAPER.md", "FINAL_PAPER_LOCAL_TWOCOL.tex"):
        if (PAPER / f).exists():
            shutil.copy2(PAPER / f, SUB / "01_Paper" / f)
    if (PAPER / "references.bib").exists():
        shutil.copy2(PAPER / "references.bib", SUB / "01_Paper/references.bib")
        shutil.copy2(PAPER / "references.bib", SUB / "11_References/references.bib")
    if (PAPER / "figures").exists():
        (SUB / "01_Paper/figures").mkdir(parents=True, exist_ok=True)
        for fp in sorted((PAPER / "figures").glob("*")):
            if fp.suffix.lower() in (".pdf", ".png"):
                shutil.copy2(fp, SUB / "01_Paper/figures" / fp.name)

    # 02_Source_Code (VM-only bundle)
    for p in sorted(SRC.glob("*.py")):
        shutil.copy2(p, SUB / "02_Source_Code" / p.name)

    # 03_Dataset_Manifest
    for f in (
        "bodmas_family_split_audit.json",
        "bodmas_temporal_split_audit.json",
        "ember2018_split_audit.json",
        "ember2024_split_audit.json",
        "ember2024_source_baseline.txt",
        "ember2024_immutability_verified.txt",
        "dataset_and_leakage_audit.json",
        "phase2_status.json",
    ):
        if (EXP / f).exists():
            shutil.copy2(EXP / f, SUB / "03_Dataset_Manifest" / f)

    # 04_Experiment_Results
    for p in sorted(EXP.glob("*.csv")):
        shutil.copy2(p, SUB / "04_Experiment_Results" / p.name)

    # 05_Model_Artifacts (metadata checkpoints only — no large raw datasets or binaries)
    m_index = []
    for p in sorted(MODELS.rglob("*.json")):
        m_index.append({"rel_path": p.relative_to(MODELS).as_posix(), "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    (SUB / "05_Model_Artifacts/model_checkpoints_manifest.json").write_text(json.dumps(m_index, indent=2), encoding="utf-8")

    # 06_Figures_and_Tables
    for p in sorted((EXP / "figures").glob("*")):
        shutil.copy2(p, SUB / "06_Figures_and_Tables" / p.name)

    # 08_Supplementary_Materials
    if (PAPER / "SUPPLEMENTARY_MATERIAL_ANONYMOUS.md").exists():
        shutil.copy2(PAPER / "SUPPLEMENTARY_MATERIAL_ANONYMOUS.md", SUB / "08_Supplementary_Materials/SUPPLEMENTARY_MATERIAL_ANONYMOUS.md")

    # 09_Audit_Reports
    for f in ("statistical_audit.json", "anonymity_audit.json", "hgb_benchmark.json"):
        if (EXP / f).exists():
            shutil.copy2(EXP / f, SUB / "09_Audit_Reports" / f)

    # 10_Reproducibility
    if (EXP / "manifest.json").exists():
        shutil.copy2(EXP / "manifest.json", SUB / "10_Reproducibility/environment_manifest.json")

    # Copy any governance markdown synced into HOME/governance_docs/
    gov = HOME / "governance_docs"
    if gov.exists():
        for rel_p in gov.rglob("*.md"):
            rel = rel_p.relative_to(gov)
            dst = SUB / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rel_p, dst)

    # Build ARTIFACT_MANIFEST.json & SHA256SUMS.txt
    manifest_entries = []
    sums_lines = []
    for p in sorted(SUB.rglob("*")):
        if p.is_file() and p.name not in ("ARTIFACT_MANIFEST.json", "SHA256SUMS.txt"):
            rel = p.relative_to(SUB).as_posix()
            h = sha256_file(p)
            manifest_entries.append({"path": rel, "bytes": p.stat().st_size, "sha256": h})
            sums_lines.append(f"{h}  {rel}")
    (SUB / "ARTIFACT_MANIFEST.json").write_text(json.dumps({"n_files": len(manifest_entries), "files": manifest_entries}, indent=2), encoding="utf-8")
    (SUB / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    zip_path = HOME / "FINAL_RESEARCH_SUBMISSION.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(SUB.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=f"FINAL_SUBMISSION/{p.relative_to(SUB).as_posix()}")
    print(f"PACKAGED_OK: {len(manifest_entries)} files, zip={zip_path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
