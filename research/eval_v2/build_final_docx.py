"""Build clean anonymous 2-column IEEE-style DOCX from FINAL_PAPER_SPEC JSON/Markdown."""
from __future__ import annotations

import os

import json
import re
from pathlib import Path

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

PAPER_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "paper_build"
INK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x47, 0x55, 0x69)
ACCENT = RGBColor(0x1D, 0x4E, 0xD8)


def set_cols(section, num_cols: int, space_in: float = 0.25):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num_cols))
    cols.set(qn("w:space"), str(int(space_in * 1440)))


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="334155"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="334155"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def add_inline_formatted(para, text: str, base_size: float = 9.0, base_color=INK, bold_all: bool = False):
    parts = re.split(r"(\*\*.*?\*\*|`.*?`)", text)
    for pt in parts:
        if not pt:
            continue
        if pt.startswith("**") and pt.endswith("**"):
            inner = pt[2:-2]
            subparts = re.split(r"(`.*?`)", inner)
            for sp in subparts:
                if not sp:
                    continue
                if sp.startswith("`") and sp.endswith("`"):
                    r = para.add_run(sp[1:-1])
                    r.bold = True
                    r.font.name = "DejaVu Sans Mono"
                    r.font.size = Pt(max(7.2, base_size - 0.9))
                    r.font.color.rgb = base_color
                else:
                    r = para.add_run(sp)
                    r.bold = True
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(base_size)
                    r.font.color.rgb = base_color
        elif pt.startswith("`") and pt.endswith("`"):
            r = para.add_run(pt[1:-1])
            r.font.name = "DejaVu Sans Mono"
            r.font.size = Pt(max(7.2, base_size - 0.9))
            r.font.color.rgb = base_color
            r.bold = bold_all
        else:
            r = para.add_run(pt.replace("`", ""))
            r.font.name = "Times New Roman"
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.bold = bold_all


def build_from_md(md_path: Path, out_docx: Path):
    doc = docx.Document()
    # Strip identifying metadata completely
    cp = doc.core_properties
    cp.author = "Anonymous"
    cp.last_modified_by = "Anonymous"
    cp.comments = ""
    cp.company = ""
    cp.manager = ""
    cp.subject = "Double-Blind Research Manuscript"

    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.625)
    sec0.bottom_margin = Inches(0.75)
    sec0.left_margin = Inches(0.625)
    sec0.right_margin = Inches(0.625)
    set_cols(sec0, 1)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    title_done = False
    in_body = False
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("# ") and not title_done:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(ln[2:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(17)
            r.font.color.rgb = INK
            pa = doc.add_paragraph()
            pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pa.paragraph_format.space_after = Pt(8)
            ra = pa.add_run("Anonymous Author(s)\nPaper under double-blind review")
            ra.italic = True
            ra.font.name = "Times New Roman"
            ra.font.size = Pt(10)
            ra.font.color.rgb = MUTED
            title_done = True
            i += 1
            continue
        if ln.startswith("## ") and not in_body and "I. " in ln:
            sec1 = doc.add_section(WD_SECTION.CONTINUOUS)
            sec1.page_width = Inches(8.5)
            sec1.page_height = Inches(11.0)
            sec1.top_margin = Inches(0.625)
            sec1.bottom_margin = Inches(0.75)
            sec1.left_margin = Inches(0.625)
            sec1.right_margin = Inches(0.625)
            set_cols(sec1, 2, 0.25)
            in_body = True
        if ln.startswith("## "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if in_body else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(7)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(ln[3:].strip().upper() if in_body else ln[3:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            r.font.color.rgb = INK
            i += 1
            continue
        if ln.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(ln[4:].strip())
            r.italic = True
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.0)
            r.font.color.rgb = INK
            i += 1
            continue
        # Image block: ![cap](path)
        m_img = re.match(r"!\[(.*?)\]\((.*?)\)", ln.strip())
        if m_img:
            cap, rel = m_img.group(1), m_img.group(2)
            img_p = (PAPER_DIR / rel).resolve()
            if img_p.exists():
                pi = doc.add_paragraph()
                pi.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pi.paragraph_format.space_before = Pt(3)
                pi.paragraph_format.space_after = Pt(1)
                pi.add_run().add_picture(str(img_p), width=Inches(3.38))
            i += 1
            continue
        # Markdown table block
        if ln.strip().startswith("|"):
            tlines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tlines.append(lines[i].strip())
                i += 1
            rows_data = []
            for tl in tlines:
                cells = [c.strip() for c in tl.strip("|").split("|")]
                if all(re.match(r"^:?-+:?$", c) for c in cells):
                    continue
                rows_data.append(cells)
            if rows_data:
                ncols = max(len(r) for r in rows_data)
                tbl = doc.add_table(rows=len(rows_data), cols=ncols)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                set_table_borders(tbl)
                for r_i, r_vals in enumerate(rows_data):
                    for c_i in range(ncols):
                        val = r_vals[c_i] if c_i < len(r_vals) else ""
                        cell = tbl.cell(r_i, c_i)
                        if r_i == 0:
                            set_cell_shading(cell, "F1F5F9")
                        cp_p = cell.paragraphs[0]
                        cp_p.paragraph_format.space_before = Pt(1)
                        cp_p.paragraph_format.space_after = Pt(1)
                        add_inline_formatted(cp_p, val, base_size=6.6, bold_all=(r_i == 0))
            continue
        # Bullet or regular paragraph
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if in_body else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.06
        if ln.startswith("- ") or ln.startswith("* "):
            p.paragraph_format.left_indent = Inches(0.14)
            add_inline_formatted(p, "• " + ln[2:].strip(), base_size=8.6)
        else:
            add_inline_formatted(p, ln.strip(), base_size=8.6)
        i += 1

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))
    # Clear core.xml creator/lastModifiedBy explicitly
    print(f"DOCX_SAVED: {out_docx} ({out_docx.stat().st_size} bytes)")


if __name__ == "__main__":
    build_from_md(PAPER_DIR / "FINAL_PAPER.md", PAPER_DIR / "FINAL_PAPER.docx")
