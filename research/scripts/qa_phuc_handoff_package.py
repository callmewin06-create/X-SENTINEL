"""Exercise the delivered ZIP's commands using inert headers only, never PE execution."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--zip',required=True);parser.add_argument('--output',required=True)
    a=parser.parse_args();archive=Path(a.zip).resolve();out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=False)
    extracted=out/'extracted space có dấu';extracted.mkdir()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            target=(extracted/name).resolve()
            if not target.is_relative_to(extracted) or '\\' in name:raise ValueError('Unsafe archive entry')
        z.extractall(extracted)
    packages=[p for p in extracted.iterdir() if p.is_dir()]
    if len(packages)!=1:raise ValueError('Expected one package root')
    package=packages[0];events=[]
    def run(args,code=0,log=None):
        r=subprocess.run([sys.executable]+args,cwd=package,capture_output=True)
        if log is not None:log.write_bytes(r.stdout+r.stderr)
        events.append(dict(command=args,exit_code=r.returncode,expected=code))
        if r.returncode!=code:raise RuntimeError(str(args)+'\n'+(r.stdout+r.stderr).decode('utf8',errors='replace'))
        return r
    def parsed(args,**kw):return json.loads(run(args,**kw).stdout.decode('utf8'))
    samples=out/'inert samples';samples.mkdir()
    header=bytearray(512);header[:2]=b'MZ';struct.pack_into('<I',header,0x3c,128)
    header[128:132]=b'PE\0\0';struct.pack_into('<H',header,132,0x8664)
    struct.pack_into('<H',header,148,240);struct.pack_into('<H',header,152,0x20b)
    struct.pack_into('<I',header,260,16);(samples/'inert_header.exe').write_bytes(header)
    parsed(['handoff.py','verify-package','--root','.'])
    report=package.parent/'PHUC_REPORT_01'
    parsed(['handoff.py','init','--samples',str(samples),'--output','../PHUC_REPORT_01'])
    run(['self_test.py'],log=report/'evidence/self_test.log')
    run(['-m','unittest','-v','test_handoff'],log=report/'evidence/handoff_tests.log')
    state=parsed(['handoff.py','validate','--report','../PHUC_REPORT_01'])
    assert state['status']=='RETURNABLE_INCOMPLETE' and state['m8_complete'] is False
    result=parsed(['handoff.py','pack','--report','../PHUC_REPORT_01','--output','../PHUC_GUI_LAI_01.zip'])
    returned=package.parent/'PHUC_GUI_LAI_01.zip'
    with zipfile.ZipFile(returned) as z:
        names=set(z.namelist());manifest=json.loads(z.read('RETURN_MANIFEST.json'))
        assert {'evidence/self_test.log','evidence/handoff_tests.log','cohort.csv','PHUC_ANSWERS.json'}<=names
        assert not any(n.lower().endswith(('.exe','.dll','.sys','.zip')) for n in names)
        for name,h in manifest['files'].items():assert hashlib.sha256(z.read(name)).hexdigest()==h
    run(['handoff.py','pack','--report',str(report),'--output',str(returned)],code=1)
    forbidden=report/'unwanted.exe';forbidden.write_bytes(header)
    run(['handoff.py','pack','--report',str(report),'--output',str(out/'bad-return.zip')],code=1)
    forbidden.unlink()  # Exact QA-owned inert file only.
    # Failure evidence must survive the same collector, with honest status.
    with (report/'cohort.csv').open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f));fields=list(rows[0])
    row=rows[0];row.update(label='malware',label_source='QA synthetic label, not real malware',
        data_state='ORIGINAL_UNALTERED',split_role='development',oracle_id='qa-failure',
        oracle_description='QA fixture: an intentionally failed expected output check',
        original_function_status='FAIL',original_evidence_path='evidence/failure.json')
    with (report/'cohort.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    log=report/'evidence/failure.log';log.write_text('QA only: expected marker absent; result FAIL\n',encoding='utf8')
    source=report/'evidence/oracle.py';source.write_text('# QA inert source, not an executable oracle\n',encoding='utf8')
    evidence=dict(schema_version='phuc-original-function-v1',sample_id=row['sample_id'],
        original_sha256=row['original_sha256'],oracle_id=row['oracle_id'],oracle_version='qa1',
        oracle_rationale='QA only: exercise preservation of failed function evidence; no real functionality claim',
        runtime=dict(os='QA host',engine='not executed',version='none'),
        execution_utc='2026-11-28T00:00:00Z',oracle_source_path='evidence/oracle.py',oracle_source_sha256=sha(source),
        checks=[dict(name='qa-failed-effect',criterion_kind='file_effect',expected='marker',observed='absent',passed=False)],
        raw_logs=[dict(path='evidence/failure.log',sha256=sha(log))],
        claims_scope='sample-specific original functionality only')
    (report/'evidence/failure.json').write_text(json.dumps(evidence),encoding='utf8')
    failed_zip=out/'failed-evidence-return.zip'
    r=parsed(['handoff.py','pack','--report',str(report),'--output',str(failed_zip)])
    assert r['readiness']=='RETURNABLE_INCOMPLETE'
    with zipfile.ZipFile(failed_zip) as z:
        assert {'evidence/failure.json','evidence/failure.log','evidence/oracle.py'}<=set(z.namelist())
        assert json.loads(z.read('VALIDATION.json'))['structurally_ready_rows']==0
    # A missing corpus must fail explicitly; an existing empty corpus is returnable.
    run(['handoff.py','init','--samples',str(out/'missing'),'--output',str(out/'missing-report')],code=1)
    empty=out/'empty';empty.mkdir();empty_report=out/'empty-report'
    parsed(['handoff.py','init','--samples',str(empty),'--output',str(empty_report)])
    s=parsed(['handoff.py','validate','--report',str(empty_report)])
    assert s['status']=='RETURNABLE_INCOMPLETE' and s['inventory_rows']==0
    parsed(['handoff.py','pack','--report',str(empty_report),'--output',str(out/'empty-return.zip')])
    readme=package/'README.txt';old=readme.read_bytes();readme.write_bytes(old+b'\nQA tamper')
    run(['handoff.py','verify-package','--root','.'],code=1);readme.write_bytes(old)
    parsed(['handoff.py','verify-package','--root','.'])
    summary=dict(status='PASS',zip_sha256=sha(archive),events=events,package=str(package),
        package_commands_tested_from_extracted_zip=True,unicode_and_spaces=True,
        pe_execution='NEVER',test_inputs='Inert 512-byte header only; synthetic labels never real malware',
        platforms_run=['Windows host'],python=sys.version,
        limits='Kali/Linux execution and real malware functionality were not run; recipient self-tests required')
    (out/'QA_REPORT.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(dict(status='PASS',commands=len(events),report=str(out/'QA_REPORT.json'))))


if __name__=='__main__':main()
