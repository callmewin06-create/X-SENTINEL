"""Vietnamese reviewer closeout memo from audited five-seed evidence.

Run with the bundled document Python. This memo is separate from the article.
"""
import argparse,csv,hashlib,json
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,Cm,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
OUT=ROOT/'output/jstis_independent_completion_2026_11_29/reviewer_closeout_2026_12_03'
ARTICLE=ROOT/'output/jstis_independent_completion_2026_11_29/final_article_2026_12_03_v3'
NAME='X_SENTINEL_DoiChieu_17_GopY_2026_12_03.docx'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text(encoding='utf8'))
def csv_rows(path):
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))


MAJOR=[
 ('3.1 Đóng góp','Định vị lại là đánh giá giới hạn của attribution triage trong LightGBM. Kết quả mới cho thấy failure dưới adaptive search; không nhận đã tạo defender hiệu quả phổ quát.','Đã sửa định vị'),
 ('3.2 Attacker bias và M3','Đã chạy 2 datasets × 5 seeds × 3 objectives, gồm 480 lượt đánh giá logic. Có direct Reduced oracle; 30 adaptive arms và 10 static endpoints đều qua Confirmation. Final gồm 160 variants đã audit.','Đã có bằng chứng mới'),
 ('3.3 Cohort và seeds','Báo mean/SD theo 5 seeds và count/n từng model. Các seeds dùng lại source pools; không gọi chúng là 5 corpora độc lập hoặc gộp IDs lặp thành files mới.','Đã bổ sung; còn giới hạn dữ liệu'),
 ('3.4 Headline threshold','Giữ threshold khóa bằng Calibration cho kết quả chính. Các so sánh chọn operating point theo Final của nghiên cứu cũ chỉ là phân tích hồi cứu, không thay headline mới.','Đã sửa cách báo cáo'),
 ('3.5 Feature và problem space','Giữ riêng 2 benign fixtures với 40 ca kiểm tra chức năng đã có. Intake mới chỉ có 16 records disarmed, 0 baseline malware đủ điều kiện; legacy extractor parity chưa thiết lập. Không có ASR/recall binary hợp lệ.','Một phần; M8 còn chặn'),
 ('3.6 Access và Shadow','Khai báo trusted pools, clean-fit budgets và Shadow coupling. Oracle mới được dùng Ref/Cal thích nghi và trả aggregate Search feedback; không nhận calibration độc lập hoặc cùng chi phí truy vấn với mọi attacker.','Đã làm rõ phạm vi'),
 ('3.7 Direct evasion','Giữ diagnostic lịch sử trên tập Development đã cố định, gồm clean-counterfactual và restoration. Không chuyển kết quả này thành bằng chứng thực thi malware hoặc nhân quả quần thể.','Đã có bằng chứng lịch sử'),
 ('3.8 VMCnorm và MAX','Giữ ở Future Work; không báo improvement khi chưa có held-out validation riêng. Không thay công thức detector của study đã khóa.','Đã sửa claim')
]
MINOR=[
 ('4.1 Rank và ties','Làm rõ Reference 500, Calibration 2.000, rank grid và strict score > threshold. Audit mới tái tính thresholds, masks, counts và intervals từ saved scores.','Đã có audit mới'),
 ('4.2 FPR tails','Reduced unfiltered có 2/40 cases Final FPR > 1%; worst 106/10.000. Nếu tính cả 160 variants: 30/160, worst 172/10.000. Không đổi threshold bằng Final để che exceedance.','Đã lượng hóa'),
 ('4.3 Split và thời gian','Phân biệt Fit/Selection/Search dùng lại với các roles mới; công khai exact-ID exclusion và source reuse. Không nhận đã loại hết near duplicates hoặc chứng minh temporal/family generalization.','Đã sửa giới hạn'),
 ('4.4 Phạm vi mô hình','Title, phương pháp và kết luận giới hạn ở LightGBM và các schemas được đo. Không nhận đã đánh giá MalConv/MLP hoặc mọi mô hình malware.','Đã sửa'),
 ('4.5 Sanitizer baselines','Đã chạy 120 configs của 6 adaptations. Random/IF32/Spectral-SHAP/Spectral-leaf cùng loại 5% benign pool; AC-SHAP/leaf có budget biến đổi. Báo cả recovery, utility và ASR.','Đã có kết quả mới'),
 ('4.6 Văn phong và threats','Đã đồng bộ abstract Anh–Việt, RQ1–RQ3, Results, Discussion và Conclusion theo kết quả 5 seeds; giữ failures lịch sử và định nghĩa mẫu số. Study mới nêu rõ cả 40 endpoints qua Confirmation; không giữ câu VMC-aware ASR > 95% ở cả 2 datasets.','Đã đồng bộ bản cuối'),
 ('4.7 Bảng và references','Dùng canonical export chung. Đã đối chiếu metadata với nguồn chính cho 34 references; kiểm đủ PDF journal 16 trang, Word 18 trang và supplement mới 4 trang. Full bibliography verified vẫn false; kiểm metadata không thay xác minh toàn bộ claim–citation.','Đã cập nhật; bibliography chưa được chứng nhận đầy đủ'),
 ('4.8 Tác giả và ẩn danh','Bản review tách thông tin tác giả. Nhóm xác nhận author order, corresponding author, affiliations, đóng góp và các khai báo thực tế; không tự xác nhận consent/funding/conflicts thay tác giả.','Hồ sơ tác giả còn mở'),
 ('4.9 Latency provenance','Tiếp tục bỏ số latency thiếu host/thread/execution provenance. Training timers chỉ mô tả training cost, không thay throughput hoặc end-to-end latency.','Đã sửa')
]


def para(doc,text,style=None):
    p=doc.add_paragraph(text,style);return p


def heading(doc,text):return doc.add_paragraph(text,'Heading 1')


def table(doc,headers,rows,widths,size=10.5):
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
    for c,w in zip(t.columns,widths):c.width=Cm(w)
    for c,value in zip(t.rows[0].cells,headers):c.text=value
    for values in rows:
        for c,value in zip(t.add_row().cells,values):c.text=str(value)
    for i,row in enumerate(t.rows):
        for c,w in zip(row.cells,widths):
            c.width=Cm(w);pr=c._tc.get_or_add_tcPr()
            borders=OxmlElement('w:tcBorders')
            for side in ('top','left','bottom','right'):
                el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
            pr.append(borders)
            if i==0:
                sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E7EDF3');pr.append(sh)
            for p in c.paragraphs:
                p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1
                for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(size);r.bold=(i==0)
        cant=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(cant)
    header=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(header)
    return t


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=OUT);a=p.parse_args();out=a.output.resolve()
    if out!=OUT.resolve():raise ValueError('Only designated closeout output allowed')
    out.mkdir(parents=True,exist_ok=True)
    audit_path=BASE/'audit_final_v1/AUDIT.json';audit=read(audit_path)
    if audit['status']!='PASS':raise ValueError('Audit must pass')
    for n,h in audit['files'].items():
        if sha(audit_path.parent/n)!=h:raise ValueError('Canonical export drift')
    matrix=csv_rows(BASE/'phuc_return_2026_12_01/RESPONSE_MATRIX_WORKING.csv')
    if len(matrix)!=17:raise ValueError('Expected 17 reviewer items')
    journal_receipt=read(ARTICLE/'journal_render/VISUAL_REVIEW.json')
    if journal_receipt['status']!='PASS_VISUAL_REVIEW' or journal_receipt['reviewed_pages']!=list(range(1,17)):
        raise ValueError('Expected complete visual receipt for journal v3')
    if sha(ARTICLE/'revised_overleaf/main.pdf')!=journal_receipt['source_sha256']:
        raise ValueError('Journal PDF differs from visually checked version')
    bibliography=read(ARTICLE/'BIBLIOGRAPHY_CHECKS.json')
    if bibliography['records_with_primary_checks']!=34 or bibliography['full_bibliography_verified']:
        raise ValueError('Unexpected bibliography evidence scope')
    summary=csv_rows(BASE/'audit_final_v1/summary.csv')
    index={(r['dataset'],r['label'],r['filter'],r['detector']):r for r in summary}
    doc=Document();sec=doc.sections[0]
    sec.page_width=Inches(8.5);sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
    for name in ('Normal','Title','Heading 1','Heading 2'):
        s=doc.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0)
        fonts=s.element.get_or_add_rPr().get_or_add_rFonts()
        for attr in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+attr),'Times New Roman')
        for attr in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'):fonts.attrib.pop(qn('w:'+attr),None)
        s.font.size=Pt(12 if name=='Normal' else 18 if name=='Title' else 15)
        s.paragraph_format.line_spacing=1.1;s.paragraph_format.space_after=Pt(6)
        for border in s.element.xpath('./w:pPr/w:pBdr'):border.getparent().remove(border)
    for name in ('Title','Heading 1','Heading 2'):doc.styles[name].paragraph_format.keep_with_next=True
    doc.styles['Heading 1'].paragraph_format.space_before=Pt(12)
    doc.core_properties.author='Anonymous';doc.core_properties.last_modified_by='Anonymous'
    doc.core_properties.title='Đối chiếu góp ý và kết quả X SENTINEL'
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)

    para(doc,'Đối chiếu góp ý và kết quả X SENTINEL','Title')
    para(doc,'Bản review ngày 03/12/2026 dành cho nhóm và giảng viên')
    para(doc,'Nhóm đã hoàn tất bộ lọc 120/120 cấu hình và Final 160/160 trường hợp. Kiểm toán tính nhất quán của saved scores đạt PASS với 960 dòng metric; chưa phải tái chạy độc lập toàn pipeline. Kết quả mới cho thấy giới hạn của attribution triage; chưa giải quyết được chức năng malware, legacy extractor parity hoặc hồ sơ tác giả. Chưa kết luận đủ điều kiện nộp JSTIS.')
    heading(doc,'Kết quả mới cần hiểu đúng')
    para(doc,'Bảng dưới lấy từ canonical summary.csv sau audit. Mỗi ô ASR/recall là mean ± sample SD qua 5 seeds, đơn vị phần trăm; FPR là mean. Recall chỉ tính trên malware eligible đã bị classifier đánh lừa. Đây là study 5 seeds mới, tách khỏi kết quả lịch sử 3 seeds. Các seeds dùng lại source pools.')
    labels=[('static','Static'),('asr_only','ASR-only'),('vmc_aware','VMC-aware'),('reduced_oracle','Reduced-oracle')]
    data=[]
    for ds in ('EMBER2018','EMBER2024'):
        for label,display in labels:
            r=index[ds,label,'unfiltered','X_primary_reduced']
            fmt=lambda key:f"{100*float(r[key+'_mean']):.2f} ± {100*float(r[key+'_sample_sd']):.2f}"
            data.append([ds[-4:],display,fmt('asr'),fmt('recall'),f"{100*float(r['fpr_mean']):.3f}"])
    table(doc,['Data','Objective','ASR (%)','Reduced recall (%)','FPR (%)'],data,[1.2,3.1,4.0,4.0,2.21])
    para(doc,'Cả 40 endpoints đều qua Confirmation. VMC-aware có 0 TP của Reduced trên cả 10 endpoints; direct Reduced-oracle có 5 TP ở một seed EMBER2018 và 0 TP trên EMBER2024. Vì vậy không nói direct objective luôn tốt hơn component objective hoặc zero observed recall là zero probability.',None)
    para(doc,'Trên common-success intersections, Reduced recall ASR-only → Reduced-oracle là 50,37 → 0,01% và 34,77 → 0% (nguồn common_success.csv). Chênh lệch không chỉ do đổi successful denominator. Khoảng tin cậy pointwise nằm trong saved RESULTS.json; không chứng nhận robustness quần thể.')

    doc.add_page_break();heading(doc,'Đối chiếu tám góp ý chính')
    para(doc,'Tên mục là tóm tắt nội bộ từ ma trận 17 góp ý đã lưu, không phải trích nguyên văn thầy. “Đã có bằng chứng” nói về thí nghiệm/audit; không tự đồng nghĩa manuscript đã qua publication QA hoặc được chấp nhận.')
    table(doc,['Mục góp ý','Những gì đã xử lý và giới hạn','Trạng thái'],MAJOR,[2.65,10.9,2.96],10.5)
    para(doc,'Nguồn đối chiếu: RESPONSE_MATRIX_WORKING.csv (17 mục, intake 01/12), canonical summary.csv và AUDIT.json; diagnostic lịch sử theo JSTIS_COMPLETED_RESULTS_2026_11_10.md. Kết quả corpus mới chỉ được nhận ở mức provenance/điểm nghẽn.')

    doc.add_page_break();heading(doc,'Đối chiếu chín góp ý bổ sung')
    table(doc,['Mục góp ý','Những gì đã xử lý và giới hạn','Trạng thái'],MINOR,[2.65,10.9,2.96],10.5)
    para(doc,'Các mẫu số 40/160 ở mục 4.2 là số trường hợp đánh giá model–variant; mỗi trường hợp tính FPR trên 10.000 benign inputs. Target Calibration 1% không bảo đảm Final hoặc future population FPR ≤ 1%.')

    doc.add_page_break();heading(doc,'Giới hạn còn mở và việc cần quyết định')
    para(doc,'M8 vẫn chưa hoàn thành. Hồ sơ intake có 16 records disarmed, không có baseline chức năng gốc hoặc cặp original–modified đủ điều kiện. Hash khớp và test công cụ bàn giao không chứng minh malware hoạt động. ASR/recall binary không ước lượng được, không ghi bằng 0. Nguồn: AUDIT_RECHECK.json của intake 01/12.')
    para(doc,'Legacy extractor parity vẫn chưa thiết lập. Modern vectors trên 8 variants của 2 benign fixtures chưa chứng minh cùng binary cho vector tương thích với extractor benchmark cũ. Bằng chứng 40 ca trên hai benign fixtures không thay thế kiểm chứng malicious-function preservation.')
    heading(doc,'Tradeoff của bộ lọc')
    para(doc,'Trong bốn phương pháp cùng budget 5% benign, IF32 cho mean residual ASR thấp nhất ở bốn điều kiện static/Reduced-oracle × dataset, nhưng ASR vẫn 81,44–90,09%. Điều đó chưa chứng minh backdoor đã bị loại bỏ. Nguồn: summary.csv, các hàng IF32 và unfiltered.')
    para(doc,'AC-SHAP đưa static ASR về 0 ở cả hai datasets, nhưng loại trung bình 47.117/35.039,6 hàng từ benign training pool và hạ accuracy từ 96,14 → 83,15% / 97,27 → 87,04% (2018/2024). Pool này chứa cả poison; số clean rows bị loại là 43.117/31.039,6. Recall khi không còn successful inputs là undefined. Đây là budget biến đổi, không so như cùng 5% benign. Trên Reduced-oracle, AC-SHAP còn biến thiên lớn và recall chỉ xác định ở 2/5 hoặc 4/5 seeds.')
    heading(doc,'Việc chốt bản review và hồ sơ tác giả')
    para(doc,'Bản cuối đã đồng bộ abstract Anh–Việt, Results/RQ/Conclusion và bảng/figures từ cùng canonical export. Đã kiểm đủ PDF journal v3 (16 trang), Word v5 (18 trang) và supplement v3 (4 trang); receipt tương ứng nằm trong gói bàn giao. Đã sửa lỗi chẻ từ khóa và làm rõ cả 40 endpoints qua Confirmation. Đã đối chiếu metadata với nguồn chính cho 34 references; việc này chưa chứng nhận toàn bộ bibliography hoặc mọi quan hệ claim–citation. Software smoke tests không thay full training reproduction.')
    para(doc,'Nhóm xác nhận thông tin và thứ tự tác giả, đóng góp và các khai báo. Thầy/nhóm quyết định đóng góp feature-space/evaluation với giới hạn hiện tại có đủ để đi tiếp hướng JSTIS hay cần mở rộng. Tài liệu này là bảng đối chiếu để review, tách riêng bài báo IEEE hai cột; không cam đoan đã đóng toàn bộ 17 góp ý.')
    heading(doc,'Nguồn kiểm chứng đi kèm')
    para(doc,'Canonical audit: audit_final_v1/AUDIT.json, summary.csv, per_seed.csv, common_success.csv. Per-model counts, thresholds và CP95: evaluations/**/RESULTS.json. M8: AUDIT_RECHECK.json của intake 01/12. Parity: benign_parity_probe_v1/READINESS.json. Các nguồn này ở nhánh independent_completion trong gói nghiên cứu; tác giả cung cấp khi review evidence.')

    path=out/NAME;doc.save(path)
    qa=dict(status='BUILT_PENDING_RENDER_REVIEW',docx_sha256=sha(path),reviewer_items=17,pages_target='3-5',audit_sha256=sha(audit_path),source_files={n:sha(audit_path.parent/n) for n in audit['files']},journal_v3_sha256=journal_receipt['source_sha256'],journal_v3_visual_pages=journal_receipt['reviewed_pages'],references_with_primary_metadata_checks=34,full_bibliography_verified=False,m8_complete=False,legacy_parity_established=False,authorship_confirmed=False,jstis_submission_ready_claimed=False)
    (out/'BUILD_QA.json').write_text(json.dumps(qa,indent=2),encoding='utf8')
    print(json.dumps(dict(docx=str(path),reviewer_items=17)))


if __name__=='__main__':main()
