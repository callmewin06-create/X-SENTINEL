"""Reconcile local closeout observations without editing frozen protocols."""
import json,hashlib,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];B=R/'output/jstis_independent_completion_2026_11_29'
S=R/'outputs/jstis_self_service_2026_11_26/independent_completion'
read=lambda p:json.loads(p.read_text(encoding='utf8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
release=read(B/'REVIEW_RELEASE_2026_12_03.json')
qa=read(B/'final_repro_2026_12_03/extracted_qa_v2/QA_REPORT.json')
assert release['status']=='PASS_LOCAL_REVIEW_RELEASE' and qa['status']=='PASS'
evidence=B/'final_repro_2026_12_03/scientific_evidence_v2.zip'
assert sha(evidence)==qa['archive_sha256']
assembly=B/'final_article_2026_12_03_v3/ASSEMBLY.json'
a=read(assembly);a.update(status='LOCAL_REVIEW_COMPLETE',still_required=[],release_receipt=str(B/'REVIEW_RELEASE_2026_12_03.json'),reproduction_qa_sha256=sha(B/'final_repro_2026_12_03/extracted_qa_v2/QA_REPORT.json'));write(assembly,a)
old=S/'STUDY_STATUS.json';backup=S/'STATUS_BEFORE_PAPER_CLOSEOUT_2026_12_03.json'
if not backup.exists():shutil.copyfile(old,backup)
status=dict(status='LOCAL_REVIEW_COMPLETE_EXTERNAL_GAPS_REMAIN',as_of_local_date='2026-12-03',
    scientific_execution_status='ALL_FINAL_SCORES_SAVED_AUDIT_PASS',filters_completed=120,filters_planned=120,
    completed_final_variants=160,remaining_final_variants=0,metric_rows=960,audit_status='PASS',
    data=dict(final_features_opened=True),no_new_final_results=False,
    paper=dict(article=str(B/'JSTIS_REVIEW_2026_12_03/Paper/X_SENTINEL_JSTIS.docx'),pdf_pages=16,word_pages=18,reviewer_items=17,
        all_pages_visually_reviewed=True,release=str(B/'JSTIS_REVIEW_2026_12_03.zip'),sha256=release['archive_sha256']),
    reproduction=dict(archive=str(evidence),sha256=qa['archive_sha256'],extracted_qa='PASS',software_tests_passed=32,
        saved_score_variants_checked=160,full_scientific_reproduction_validated=False,dependencies_clean_installed=False),
    remaining=['M8 functioning-original malware baseline and paired behavior evidence unavailable','Legacy extractor parity not established','Author identity/order/contributions/declarations need group confirmation'],
    journal_submission_ready_claimed=False,malware_functionality_proven=False,legacy_parity_established=False,
    full_bibliography_verified=False,previous_observation=backup.name,
    note='Current closeout observations supersede stale paused/waiting-for-RAM counts in the archived snapshot. No training or scoring rerun during paper closeout.')
write(old,status)
write(B/'FINAL_CLOSEOUT_2026_12_03.json',dict(status='PASS_LOCAL_CLOSEOUT',review=release,evidence_qa=qa,remaining=status['remaining']))
print(json.dumps(dict(status=status['status'],review_zip_bytes=(B/'JSTIS_REVIEW_2026_12_03.zip').stat().st_size,evidence_zip_bytes=evidence.stat().st_size)))
