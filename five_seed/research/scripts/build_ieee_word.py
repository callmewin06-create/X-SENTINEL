"""Render conservative manuscript LaTeX into a journal-template two-column DOCX.

Run with the bundled document Python. Numerical text is supplied by the audited
article assembler; --format-test uses only the retained historical manuscript.
"""
import argparse,json,re,shutil
from copy import deepcopy
from pathlib import Path
from docx import Document
from docx.shared import Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[2]
TEMPLATE=ROOT/'output/jstis_revision_2026_11_09/journal_templates/Template_Word.docx'
CANON=ROOT/'output/jstis_revision_2026_11_10/X_SENTINEL_Anonymous_Completed_M3_2026_11_10.docx'


def layout(path):
    doc=Document(path);reference=Document(TEMPLATE);geometry=reference.sections[-1]
    doc.settings.odd_and_even_pages_header_footer=False
    body=doc._element.body
    final=body.find(qn('w:sectPr'))
    for tag in ('pgSz','pgMar'):
        old=final.find(qn('w:'+tag))
        if old is not None:final.remove(old)
        final.append(deepcopy(geometry._sectPr.find(qn('w:'+tag))))
    for tag in ('titlePg','docGrid'):
        for old in final.findall(qn('w:'+tag)):final.remove(old)
    width=geometry.page_width-geometry.left_margin-geometry.right_margin
    width_twips=int(width/635)
    def props(columns):
        s=deepcopy(final)
        for tag in ('cols','type'):
            for el in s.findall(qn('w:'+tag)):s.remove(el)
        typ=OxmlElement('w:type');typ.set(qn('w:val'),'continuous');s.append(typ)
        cols=OxmlElement('w:cols');cols.set(qn('w:num'),str(columns));cols.set(qn('w:space'),'288');s.append(cols)
        return s
    def boundary(columns):
        p=OxmlElement('w:p');pr=OxmlElement('w:pPr')
        spacing=OxmlElement('w:spacing');spacing.set(qn('w:before'),'0');spacing.set(qn('w:after'),'0');spacing.set(qn('w:line'),'20');spacing.set(qn('w:lineRule'),'exact');pr.append(spacing)
        pr.append(props(columns))
        p.append(pr);return p
    # Retain native equations in borderless two-cell rows. Long formulas need
    # a reserved number cell; right tabs can silently place numbers off-page.
    equations=[]
    for table in list(doc.tables):
        if not table._tbl.xpath('.//m:oMath'):continue
        equations.append(table._tbl)
        for row in table.rows:
            for j,cell in enumerate(row.cells):
                for p in cell.paragraphs:
                    p.alignment=1 if j==0 else 2
                    p.paragraph_format.keep_with_next=False
                    for r in p.runs:r.font.size=Pt(10.5)
                for rp in cell._tc.xpath('.//m:r/w:rPr'):
                    for old in rp.findall(qn('w:sz')):rp.remove(old)
                    size=OxmlElement('w:sz');size.set(qn('w:val'),'21');rp.append(size)
        borders=OxmlElement('w:tblBorders')
        for name in ('top','left','bottom','right','insideH','insideV'):
            edge=OxmlElement('w:'+name);edge.set(qn('w:val'),'nil');borders.append(edge)
        pr=table._tbl.tblPr
        for old in pr.findall(qn('w:tblBorders')):pr.remove(old)
        pr.append(borders)
    # Full-width spans are bounded by continuous sections. Title/abstract stay
    # single-column, narrative sections are two-column.
    children=list(body)
    for child in children:
        if child.tag==qn('w:p') and child.xpath('./w:pPr/w:pStyle[@w:val="Heading1"]'):
            child.addprevious(boundary(1));break
    groups=[]
    for child in list(body):
        if child.tag==qn('w:tbl'):
            before=child.getprevious()
            start=before if before is not None and before.xpath('./w:pPr/w:pStyle[@w:val="Caption"]') else child
            groups.append((start,child))
        elif child in equations:groups.append((child,child))
        elif child.tag==qn('w:p') and child.xpath('.//w:drawing'):
            after=child.getnext()
            end=after if after is not None and after.xpath('./w:pPr/w:pStyle[@w:val="Caption"]') else child
            groups.append((child,end))
    for first,last in groups:
        first.addprevious(boundary(2));last.addnext(boundary(1))
    for old in final.findall(qn('w:cols')):final.remove(old)
    cols=OxmlElement('w:cols');cols.set(qn('w:num'),'2');cols.set(qn('w:space'),'288');final.append(cols)
    for name in ('Normal','Heading 1','Heading 2','Caption','Title'):
        st=doc.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
        st.font.size=Pt({'Normal':11.5,'Heading 1':11.5,'Heading 2':11.5,'Caption':10,'Title':16}[name])
        st.paragraph_format.line_spacing=1
        st.paragraph_format.space_after=Pt(4)
        if name.startswith('Heading'):
            pr=st.element.get_or_add_pPr()
            for old in pr.findall(qn('w:numPr')):pr.remove(old)
            num=OxmlElement('w:numPr');ident=OxmlElement('w:numId');ident.set(qn('w:val'),'0');num.append(ident);pr.append(num)
    for shape in doc.inline_shapes:
        if shape.width>width:
            ratio=width/shape.width;shape.height=int(shape.height*ratio);shape.width=width
    for table in doc.tables:
        table.autofit=False
        grid=table._tbl.tblGrid.gridCol_lst;total=sum(int(c.w) for c in grid)
        sizes=([width-360000,360000] if table._tbl in equations else [int(int(c.w)*width/total) for c in grid])
        headers=[c.text for c in table.rows[0].cells]
        if headers==['Data','Objective','Conf.','ASR','Reduced recall','Reduced FPR','Post-alert ASR']:
            weights=[0.8,1.7,0.9,1.8,2.0,2.0,2.0]
            sizes=[int(width*w/sum(weights)) for w in weights]
        if headers==['Endpoint','Filter','ASR','Accuracy','Poisons removed','All removed']:
            weights=[2.1,2.3,2.6,2.6,3.3,3.6]
            sizes=[int(width*w/sum(weights)) for w in weights]
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:run.font.size=Pt(8.5)
        for col,size in zip(grid,sizes):col.w=int(size)
        for row in table.rows:
            for cell,size in zip(row.cells,sizes):cell.width=int(size)
        if table._tbl not in equations:
            for cell in table.rows[0].cells:
                labels={'Dataset':'Data','Confirmed':'Conf.','Domain':'Scope'}
                if cell.text in labels:
                    cell.text=labels[cell.text]
                    for p in cell.paragraphs:
                        for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(9.5);r.bold=True
    for part in doc.part.package.parts:
        if part.content_type in ('application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml','application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml'):
            for c in list(part._element):part._element.remove(c)
            p=OxmlElement('w:p');part._element.append(p)
            if 'footer' in part.content_type:
                pr=OxmlElement('w:pPr');jc=OxmlElement('w:jc');jc.set(qn('w:val'),'center');pr.append(jc);p.append(pr)
                field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');p.append(field)
    # WML section child order is schema-sensitive; section breaks must be the
    # last paragraph-property child and type must precede page geometry.
    order=['headerReference','footerReference','footnotePr','endnotePr','type','pgSz','pgMar','paperSrc','pgBorders','lnNumType','pgNumType','cols','formProt','vAlign','noEndnote','titlePg','textDirection','bidi','rtlGutter','docGrid','printerSettings','sectPrChange']
    for sect in doc._element.xpath('.//w:sectPr'):
        children=sorted(list(sect),key=lambda el:order.index(el.tag.split('}')[-1]) if el.tag.split('}')[-1] in order else len(order))
        for el in children:sect.remove(el)
        for el in children:sect.append(el)
    doc.core_properties.author='Anonymous';doc.core_properties.last_modified_by='Anonymous'
    doc.core_properties.subject='Research manuscript';doc.core_properties.comments='';doc.core_properties.keywords=''
    doc.core_properties.identifier='';doc.core_properties.category=''
    doc.save(path)
    return dict(sections=len(doc.sections),two_column_sections=sum(s._sectPr.find(qn('w:cols')).get(qn('w:num'),'1')=='2' for s in doc.sections),
        page_width_cm=round(geometry.page_width.cm,3),page_height_cm=round(geometry.page_height.cm,3),
        font_pt=11.5,data_tables=len(doc.tables)-len(equations),equation_tables=len(equations),native_equations=len(doc._element.xpath('.//m:oMath')),full_width_blocks=len(groups))


def require_audited_manuscript(latex,audit):
    import hashlib
    latex=Path(latex).resolve();receipt_path=latex.parent/'ASSEMBLY.json'
    if not receipt_path.is_file():raise ValueError('Manuscript assembly receipt required')
    receipt=json.loads(receipt_path.read_text(encoding='utf8'))
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    if receipt.get('prepare_only') is not False or receipt.get('canonical_audit')!=digest(audit) or receipt.get('article_tex_sha256')!=digest(latex/'main.tex'):
        raise ValueError('Manuscript does not match audited assembly')
    if receipt.get('editorial_status')!='CHECKED_AGAINST_AUDITED_EXPORT':raise ValueError('Manuscript editorial release checks remain open')


def main():
    p=argparse.ArgumentParser();p.add_argument('--latex-dir',required=True);p.add_argument('--output',required=True);p.add_argument('--format-test',action='store_true');a=p.parse_args()
    out=Path(a.output).resolve();allowed=(ROOT/'output/jstis_independent_completion_2026_11_29').resolve()
    if not out.is_relative_to(allowed) or out.exists():raise ValueError('Fresh article output namespace required')
    if not a.format_test:
        audit=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion/audit_final_v1/AUDIT.json'
        if not audit.exists() or json.loads(audit.read_text())['status']!='PASS':raise ValueError('Final audited results required for article build')
        require_audited_manuscript(a.latex_dir,audit)
    out.mkdir(parents=True);shutil.copytree(a.latex_dir,out/'revised_overleaf',ignore=shutil.ignore_patterns('main.pdf','*.aux','*.log','*.bbl','*.blg','*.out','*.toc','*.synctex.gz'))
    source=(ROOT/'output/jstis_audit_2026_11_26/build_review_docx.py').read_text(encoding='utf8')
    source=source.replace('ROOT = Path(__file__).resolve().parent','ROOT = Path('+repr(str(out))+')')
    source=source.replace("CANON = ROOT.parent/'jstis_revision_2026_11_10/X_SENTINEL_Anonymous_Completed_M3_2026_11_10.docx'",'CANON = Path('+repr(str(CANON))+')')
    source=source.replace("doc=Document();setup(doc)","doc=Document("+repr(str(TEMPLATE))+")\nfor child in list(doc._element.body):\n    if child.tag!=qn('w:sectPr'):doc._element.body.remove(child)\nif 'Caption' not in doc.styles:doc.styles.add_style('Caption',1)\nsetup(doc)")
    source=source.replace("        if nc==7:\n            rows[0][0]='Data';rows[0][1]='Scope';rows[0][3]='Conf.'\n",'')
    source='import sys\nsys.path.insert(0,'+repr(str(ROOT/'research/scripts'))+')\nfrom manuscript_math import add_inline_math\nfrom manuscript_bibliography import word_reference\n'+source
    source=source.replace("para(doc,text);blocks.append({'kind':'paragraph','text':text})", "paragraph=para(doc,'');add_inline_math(paragraph,raw,clean);blocks.append({'kind':'paragraph','text':text})")
    source=source.replace("text='['+str(cites[k])+'] '+', '.join(x for x in fields if x)","text='['+str(cites[k])+'] '+word_reference(f,clean)")
    filename='FORMAT_TEST_NOT_FINAL.docx' if a.format_test else 'X_SENTINEL_JSTIS_Article.docx'
    source=source.replace('X_SENTINEL_JSTIS_Review_2026_11_26.docx',filename)
    (out/'word_builder_snapshot.py').write_text(source,encoding='utf8')
    exec(compile(source,str(out/'word_builder_snapshot.py'),'exec'),{'__file__':str(out/'word_builder_snapshot.py'),'__name__':'word_builder'})
    path=out/'deliverables'/filename;shutil.copyfile(path,out/'prelayout.docx');info=layout(path);info.update(format_test_only=a.format_test,final_results_included=not a.format_test,visually_inspected=False)
    qa_path=out/'WORD_CONTENT_QA.json';qa=json.loads(qa_path.read_text(encoding='utf8'))
    qa.update(word_sha256=__import__('hashlib').sha256(path.read_bytes()).hexdigest(),
        layout='Official JSTIS Word geometry; two-column IEEE-style narrative with full-width title, tables, figures and native equations',
        format_test_only=a.format_test,visually_inspected=False)
    qa_path.write_text(json.dumps(qa,ensure_ascii=False,indent=2),encoding='utf8')
    (out/'IEEE_WORD_LAYOUT.json').write_text(json.dumps(info,indent=2),encoding='utf8');print(json.dumps(info))


if __name__=='__main__':main()
