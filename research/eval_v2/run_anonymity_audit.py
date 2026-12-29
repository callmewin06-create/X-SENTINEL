"""Automated double-blind anonymity audit across TeX, BibTeX, PDF, DOCX, Markdown, and figure metadata."""
from __future__ import annotations

import os

import json
import re
import zipfile
from pathlib import Path

from pypdf import PdfReader

BUNDLE_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "paper_build"
OUT_JSON = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle/anonymity_audit.json"

FORBIDDEN_PATTERNS = [
    ("unix_home_path", r"/home/[A-Za-z0-9_.-]+/"),
    ("windows_user_path", r"[A-Za-z]:\\Users\\[A-Za-z0-9_.-]+"),
    ("windows_local_drive", r"[A-Za-z]:\\(?:project|work|tmp)\\"),
    ("internal_ipv4", r"\b(?:10\.\d{1,3}|192\.168)\.\d{1,3}\.\d{1,3}\b"),
    ("email", r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
]

_EXTRA_PATTERNS_FILE = os.environ.get("ANONYMITY_EXTRA_PATTERNS_FILE")
if _EXTRA_PATTERNS_FILE and Path(_EXTRA_PATTERNS_FILE).is_file():
    for _line in Path(_EXTRA_PATTERNS_FILE).read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#"):
            continue
        if "=" in _line:
            _k, _v = _line.split("=", 1)
            FORBIDDEN_PATTERNS.append((_k.strip(), _v.strip()))
        else:
            FORBIDDEN_PATTERNS.append(("custom", _line))

# Allowed academic/data strings that might look like identifiers in legitimate citations/disclosures
ALLOWLIST_SUBSTR = {
    "email": [],
}


def scan_text(label: str, text: str) -> list[dict]:
    hits = []
    for name, pat in FORBIDDEN_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            val = m.group(0)
            if name == "email" and val.lower().endswith("@example.com"):
                continue
            start = max(0, m.start() - 25)
            end = min(len(text), m.end() + 25)
            hits.append({"file": label, "rule": name, "match": val, "context": text[start:end].replace("\n", " ")})
    return hits


def audit_pdf(p: Path) -> tuple[list[dict], dict]:
    reader = PdfReader(str(p))
    meta = {k: str(v) for k, v in (reader.metadata or {}).items()}
    hits = []
    hits.extend(scan_text(f"{p.name}:metadata", json.dumps(meta)))
    for i, page in enumerate(reader.pages, 1):
        hits.extend(scan_text(f"{p.name}:p{i}", page.extract_text() or ""))
    return hits, {"pages": len(reader.pages), "metadata": meta}


def audit_docx(p: Path) -> tuple[list[dict], dict]:
    hits = []
    meta = {}
    with zipfile.ZipFile(p, "r") as zf:
        for member in zf.namelist():
            if member.endswith(".xml") or member.endswith(".rels"):
                data = zf.read(member).decode("utf-8", errors="ignore")
                if member == "docProps/core.xml":
                    meta["core_xml"] = data
                # Strip XML tags for readable text scan, also scan raw for URLs/paths
                hits.extend(scan_text(f"{p.name}:{member}", data))
    return hits, meta


def main():
    all_hits = []
    details = {}
    for name in ("FINAL_PAPER.tex", "FINAL_PAPER_LOCAL_TWOCOL.tex", "references.bib", "FINAL_PAPER.md", "SUPPLEMENTARY_MATERIAL_ANONYMOUS.md"):
        p = BUNDLE_DIR / name
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore")
            h = scan_text(name, txt)
            all_hits.extend(h)
            details[name] = {"bytes": p.stat().st_size, "leaks": len(h)}
    pdf_p = BUNDLE_DIR / "FINAL_PAPER.pdf"
    if pdf_p.exists():
        h, info = audit_pdf(pdf_p)
        all_hits.extend(h)
        details["FINAL_PAPER.pdf"] = {**info, "leaks": len(h)}
    docx_p = BUNDLE_DIR / "FINAL_PAPER.docx"
    if docx_p.exists():
        h, info = audit_docx(docx_p)
        all_hits.extend(h)
        details["FINAL_PAPER.docx"] = {"bytes": docx_p.stat().st_size, "leaks": len(h)}

    # Check figure PDFs metadata
    for fp in sorted((BUNDLE_DIR / "figures").glob("*.pdf")):
        h, info = audit_pdf(fp)
        all_hits.extend(h)
        details[f"figures/{fp.name}"] = {"pages": info["pages"], "leaks": len(h)}

    report = {
        "status": "PASS" if len(all_hits) == 0 else "FAIL",
        "total_leaks": len(all_hits),
        "details": details,
        "hits": all_hits[:50],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if len(all_hits) > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
