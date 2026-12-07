"""Package the inspected local review; never claim submission readiness."""
import hashlib,json,re,shutil,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'output/jstis_independent_completion_2026_11_29'
A=B/'final_article_2026_12_03_v3';W=B/'final_word_2026_12_03_v5'
S=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')

def record_visual():
    for folder,pages in [(W/'render',18),(A/'supplement_render',4)]:
        receipt=read(folder/'RENDER.json')
        receipt.update(status='PASS_VISUAL_REVIEW',visual_review_complete=True,pages_inspected=list(range(1,pages+1)),clipping=False,overlap=False,missing_glyphs=False)
        if folder==W/'render':
            receipt.update(source_docx_sha256=sha(W/'deliverables/X_SENTINEL_JSTIS_Article.docx'),source_pdf_sha256=sha(W/'word_native.pdf'),
                review_basis='Pages1-12 pixel-identical to individually inspected v4; pages13-18 individually inspected final v5')
        write(folder/'VISUAL_REVIEW.json',receipt)
    for name in ['WORD_CONTENT_QA.json','IEEE_WORD_LAYOUT.json']:
        value=read(W/name);value.update(visually_inspected=True,visual_review_pages=18);write(W/name,value)

def main():
    record_visual()
    for folder in [A/'journal_render',A/'historical_render',A/'supplement_render',W/'render']:
        q=read(folder/'VISUAL_REVIEW.json')
        if not q.get('visual_review_complete',q.get('all_pages_inspected',q.get('status')=='PASS_VISUAL_REVIEW')):raise ValueError('Missing visual gate')
    assembly=read(A/'ASSEMBLY.json')
    assert assembly['article_tex_sha256']==sha(A/'revised_overleaf/main.tex')
    assert assembly['canonical_audit']==sha(S/'audit_final_v1/AUDIT.json')
    assert sha(W/'revised_overleaf/main.tex')==sha(A/'revised_overleaf/main.tex')
    tex=(A/'revised_overleaf/main.tex').read_text(encoding='utf8')
    refs=set(re.findall(r'\\label\{([^}]+)\}',tex));uses=set(re.findall(r'\\ref\{([^}]+)\}',tex))
    assert uses<=refs
    assert not re.search(r'Overfull|Missing character|There were undefined references', (A/'revised_overleaf/main.log').read_text(encoding='utf8'))
    memo=B/'reviewer_closeout_2026_12_03';mq=read(memo/'BUILD_QA.json');assert mq['status']=='PASS_REVIEW_MEMO'
    evidence=B/'final_repro_2026_12_03'
    # Evidence receipt is incorporated after extracted verification, separately.
    out=B/'JSTIS_REVIEW_2026_12_03'
    if out.exists():raise ValueError('Fresh release directory required')
    out.mkdir()
    def copy(source,target):
        target=out/target;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    copy(W/'deliverables/X_SENTINEL_JSTIS_Article.docx','Paper/X_SENTINEL_JSTIS.docx')
    copy(A/'revised_overleaf/main.pdf','Paper/X_SENTINEL_JSTIS.pdf')
    copy(W/'word_native.pdf','Paper/X_SENTINEL_Word_Preview.pdf')
    copy(memo/'X_SENTINEL_DoiChieu_17_GopY_2026_12_03.docx','Reviewer_Response/DoiChieu_17_GopY.docx')
    copy(memo/'memo_final.pdf','Reviewer_Response/DoiChieu_17_GopY.pdf')
    copy(A/'supplement.pdf','Supplement/Five_Seed_Results.pdf')
    copy(A/'supplement.tex','LaTeX/supplement.tex')
    copy(A/'revised_overleaf/historical_supplement.pdf','Supplement/Historical_Three_Seed_Report.pdf')
    for name in ['main.tex','historical_supplement.tex','references.bib','isj.cls','isj.bst','algorithm2e.sty']:
        copy(A/'revised_overleaf'/name,'LaTeX/'+name)
    for f in (A/'revised_overleaf/figures').rglob('*'):
        if f.is_file():copy(f,'LaTeX/figures/'+str(f.relative_to(A/'revised_overleaf/figures')))
    for name in ['per_seed.csv','summary.csv','common_success.csv','per_seed_details.csv','AUDIT.json','BIBLIOGRAPHY_CHECKS.json','DETAIL_EXPORT.json','PHUC_INTAKE_EVIDENCE.json']:
        copy(A/name,'Evidence_Summary/'+name)
    for folder,label in [(A/'journal_render','journal'),(A/'historical_render','historical'),(A/'supplement_render','supplement'),(W/'render','word')]:
        copy(folder/'VISUAL_REVIEW.json','QA/'+label+'_visual.json')
    copy(memo/'BUILD_QA.json','QA/reviewer_response.json')
    for name in ['WORD_CONTENT_QA.json','IEEE_WORD_LAYOUT.json']:copy(W/name,'QA/'+name)
    note='''BẢN REVIEW GỬI NHÓM VÀ GIẢNG VIÊN — 03/12/2026

Đọc Paper/X_SENTINEL_JSTIS.pdf (PDF journal 16 trang), hoặc sửa Word cùng tên (18 trang).
Word và PDF dùng cùng manuscript/số liệu, khác cơ chế dàn trang. Word_Preview là PDF xuất trực tiếp từ Word.
Reviewer_Response đối chiếu đủ 17 góp ý. Supplement tách kết quả5seeds mới khỏi báo cáo3seeds lịch sử.

Đã hoàn tất120bộ lọc,160Final variants,960metric rows; audit saved evidence PASS.
Đã đồng bộ abstract Anh–Việt, Methods/Results/Discussion/Conclusion, bảng/hình, kiểm metadata34references và kiểm toàn bộ trang.
Metadata audit có giới hạn; không tuyên bố mọi field bibliography đã được xác minh toàn diện.

CÒN MỞ: M8 không có functioning-original malware baseline; legacy extractor parity chưa thiết lập; nhóm chưa xác nhận hồ sơ/tác giả/đóng góp.
Đây là bản gửi thầy đánh giá, chưa phải xác nhận đủ điều kiện nộp JSTIS. Không có ASR/recall binary hợp lệ.

Gói scientific evidence riêng khoảng514MiB chứa scores/masks/protocol/source; không kèm rawPE, arraysX hoặc model weights.
Saved-score arithmetic và software tests không thay tái chạy độc lập toàn bộ training/prediction.

Biên dịch LaTeX: dùng Tectonic hoặc XeLaTeX+BibTeX (fontspec/TeX Gyre Termes cần TeX runtime).
Trong folder LaTeX: tectonic main.tex ; tectonic historical_supplement.tex ; tectonic supplement.tex.
Không dùng SOURCE_MANIFEST/README của bản cũ để kiểm bản mới; manifest hiện hành ở gốc gói.
'''
    (out/'DOC_TRUOC.txt').write_text(note,encoding='utf8')
    manifest={str(f.relative_to(out)).replace('\\','/'):sha(f) for f in out.rglob('*') if f.is_file()}
    write(out/'MANIFEST.json',manifest)
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in out.rglob('*'):
            if f.is_file():z.write(f,str(f.relative_to(out)))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for n,h in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==h
    receipt=dict(status='PASS_LOCAL_REVIEW_RELEASE',archive_sha256=sha(archive),files=len(manifest),
        article_pages=16,word_pages=18,supplement_pages=4,historical_pages=13,reviewer_items=17,
        missing_references=sorted(uses-refs),scientific_audit='PASS',malware_functionality_proven=False,legacy_parity_established=False,
        authorship_confirmed=False,journal_submission_ready_claimed=False)
    write(out.parent/'REVIEW_RELEASE_2026_12_03.json',receipt)
    print(json.dumps(receipt))

if __name__=='__main__':main()
