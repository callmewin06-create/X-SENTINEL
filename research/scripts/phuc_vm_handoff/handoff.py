"""Read-only VM/corpus intake and report packaging. Never executes a sample."""
import argparse
import contextlib
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import zipfile

VERSION = 'phuc-vm-intake-v1'
FIELDS = ['sample_id','original_sha256','relative_path','label','label_source',
          'data_state','split_role','oracle_id','oracle_description',
          'original_function_status','original_evidence_path']
BASE_FILES = {'environment.json','binary_inventory.csv','summary.json','cohort.csv',
              'PHUC_ANSWERS.json','HANDOFF_RECEIPT.json','preflight_console.txt','SELF_TEST.log',
              'PACKAGE_SOURCE_MANIFEST.json','evidence/self_test.log','evidence/handoff_tests.log'}
TEXT_SUFFIXES = {'.json','.csv','.txt','.log','.md','.stdout','.stderr','.py','.ps1','.sh'}
STATES = {'ORIGINAL_UNALTERED','DISARMED','ALTERED','UNKNOWN'}
FUNCTION_STATES = {'NOT_RUN','PASS','FAIL','TIMEOUT','ERROR','BLOCKED_INPUT'}
CRITERIA = {'file_effect','registry_effect','network_protocol','custom_semantic',
            'service_effect','application_output'}


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path,value):
    Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')


def inside(path,root):
    try:Path(path).resolve().relative_to(Path(root).resolve());return True
    except ValueError:return False


def linked(path):
    return path.is_symlink() or bool(getattr(path.lstat(),'st_file_attributes',0)&0x400)


def relative_file(root,name):
    if not isinstance(name,str) or not name or '\\' in name or ':' in name:
        raise ValueError('Invalid relative artifact path: '+str(name))
    rel=Path(name)
    if rel.is_absolute() or any(x in ('.','..') for x in rel.parts):
        raise ValueError('Path escape: '+name)
    root=Path(root).resolve();p=root/rel
    for part in (p,)+tuple(p.parents):
        if part==root:break
        if part.exists() and linked(part):raise ValueError('Symlink/reparse artifact: '+name)
    if not inside(p,root) or not p.is_file():raise ValueError('Missing or escaped artifact: '+name)
    return p


def files_under(root):
    root=Path(root).resolve();found=[]
    for directory,dirs,files in os.walk(str(root),followlinks=False):
        for name in dirs+files:
            p=Path(directory)/name
            if linked(p):raise ValueError('Symlinks/reparse points are not accepted: '+str(p.relative_to(root)))
        dirs[:]=[d for d in dirs if d!='__pycache__']
        found.extend((Path(directory)/f).relative_to(root).as_posix() for f in files)
    return sorted(found)


def verify_package(root):
    root=Path(root).resolve();manifest=read_json(root/'PACKAGE_MANIFEST.json')
    expected=manifest.get('files')
    if not isinstance(expected,dict) or not expected:raise ValueError('Package file manifest absent/empty')
    for name,digest in expected.items():
        p=relative_file(root,name)
        if sha(p)!=digest:raise ValueError('Package hash mismatch: '+name)
    actual=set(files_under(root))-{'PACKAGE_MANIFEST.json'}
    if actual!=set(expected):raise ValueError('Unlisted or missing package files: '+str(sorted(actual^set(expected))))
    return dict(status='PACKAGE_HASHES_MATCH',files_checked=len(expected),
                manifest_sha256=sha(root/'PACKAGE_MANIFEST.json'),
                meaning='Local integrity only; no independent origin attestation')


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def init(samples,output):
    root=Path(samples).expanduser().resolve(strict=True);out=Path(output).expanduser().resolve()
    if not root.is_dir() or inside(out,root):raise ValueError('Output must be a new directory outside samples')
    if out.exists():raise FileExistsError('Output already exists; choose a fresh report directory')
    package=Path(__file__).resolve().parent;provenance=None
    if (package/'PACKAGE_MANIFEST.json').exists():
        if inside(out,package):raise ValueError('Keep output outside the immutable package directory')
        provenance=verify_package(package)
    import m8_preflight
    console=io.StringIO()
    with contextlib.redirect_stdout(console):code=m8_preflight.run(root,out,True)
    (out/'preflight_console.txt').write_text(console.getvalue(),encoding='utf-8')
    rows=read_csv(out/'binary_inventory.csv')
    with (out/'cohort.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
        for i,row in enumerate(rows,1):
            writer.writerow(dict(sample_id='S%04d'%i,original_sha256=row.get('sha256',''),
                relative_path=row['relative_path'],label='UNVERIFIED',label_source='',
                data_state='UNKNOWN',split_role='UNASSIGNED',oracle_id='',oracle_description='',
                original_function_status='NOT_RUN',original_evidence_path=''))
    write_json(out/'PHUC_ANSWERS.json',dict(operator_name='',vm_os='',vm_arch='',vm_product='',
        snapshot_id='',snapshot_taken_at_utc='',network_mode='',corpus_available=bool(rows),
        source_notes='',original_functional_samples_available=None,baseline_runtime='',blockers=[],
        scope='Self-reported VM/source information; not independently verified'))
    (out/'evidence').mkdir()
    initial_files={n:sha(out/n) for n in ('environment.json','binary_inventory.csv','summary.json')}
    if provenance:
        (out/'PACKAGE_SOURCE_MANIFEST.json').write_bytes((package/'PACKAGE_MANIFEST.json').read_bytes())
        initial_files['PACKAGE_SOURCE_MANIFEST.json']=sha(out/'PACKAGE_SOURCE_MANIFEST.json')
    write_json(out/'HANDOFF_RECEIPT.json',dict(version=VERSION,utc=datetime.now(timezone.utc).isoformat(),
        preflight_exit_code=code,inventory_rows=len(rows),sample_execution='NEVER',
        script_sha256=sha(__file__),preflight_script_sha256=sha(m8_preflight.__file__),
        initial_files=initial_files,
        package_provenance=provenance,
        warning='Intake only. No function-preservation, target-match, ASR or detector-recall result.'))
    return dict(status='INTAKE_CREATED',report=str(out),inventory_rows=len(rows),
                preflight_exit_code=code,next='Fill cohort.csv and PHUC_ANSWERS.json; return report even if blocked')


def require_text(root,name):
    p=relative_file(root,name)
    if p.suffix.lower() not in TEXT_SUFFIXES:raise ValueError('Non-text evidence type: '+name)
    data=p.read_bytes()
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):text=data.decode('utf-16')
    else:text=data.decode('utf-8-sig')
    if '\x00' in text:raise ValueError('Binary content in text artifact: '+name)
    return p


def evidence_check(root,row,issues):
    name=row['original_evidence_path'];included=set()
    if not name:
        issues.append(row['sample_id']+': original PASS lacks evidence JSON');return included
    if not name.startswith('evidence/') or not name.endswith('.json'):
        issues.append(row['sample_id']+': evidence JSON must be under evidence/');return included
    try:
        p=require_text(root,name);included.add(name);e=read_json(p)
        if not isinstance(e,dict):raise ValueError('Evidence JSON must be an object')
        # Collect legitimate referenced artifacts before evaluating claims, so
        # failed/timeout/incomplete executions can still be returned in full.
        logs=e.get('raw_logs',[])
        if not isinstance(logs,list):logs=[];issues.append(row['sample_id']+': invalid raw_logs list')
        for item in logs:
            try:
                n=item['path']
                if not n.startswith('evidence/') or n==name:raise ValueError('raw logs must be separate evidence/ files')
                log=require_text(root,n);included.add(n)
                if not log.stat().st_size or sha(log)!=item['sha256']:raise ValueError('raw log hash mismatch or empty log')
            except (ValueError,KeyError,TypeError,OSError,UnicodeError) as exc:
                issues.append(row['sample_id']+': '+str(exc))
        source=e.get('oracle_source_path','')
        if source:
            try:
                if not source.startswith('evidence/') or Path(source).suffix.lower() not in ('.py','.ps1','.sh'):
                    raise ValueError('oracle source must be referenced under evidence/ as .py/.ps1/.sh')
                source_file=require_text(root,source);included.add(source)
                if sha(source_file)!=e.get('oracle_source_sha256'):raise ValueError('oracle source hash mismatch')
            except (ValueError,KeyError,TypeError,OSError,UnicodeError) as exc:
                issues.append(row['sample_id']+': '+str(exc))
        for key in ('sample_id','original_sha256','oracle_id'):
            if e.get(key)!=row[key]:raise ValueError('evidence '+key+' mismatch')
        if e.get('schema_version')!='phuc-original-function-v1':raise ValueError('unknown evidence schema')
        if e.get('claims_scope')!='sample-specific original functionality only':raise ValueError('incorrect evidence scope')
        if not str(e.get('oracle_version','')).strip() or len(str(e.get('oracle_rationale','')).strip())<20:
            raise ValueError('oracle version and sample-specific rationale required')
        runtime=e.get('runtime',{})
        if not isinstance(runtime,dict) or any(not str(runtime.get(k,'')).strip() for k in ('os','engine','version')):
            raise ValueError('runtime os/engine/version required')
        checks=e.get('checks',[])
        if not isinstance(checks,list) or not checks:raise ValueError('behavior checks absent')
        for c in checks:
            if not isinstance(c,dict) or not str(c.get('name','')).strip() or c.get('criterion_kind') not in CRITERIA:
                raise ValueError('sample-specific behavior criterion required; parser/process_alive/exit_only insufficient')
            if row['original_function_status']=='PASS' and ('expected' not in c or 'observed' not in c or c['expected'] is None or c['observed'] is None
                    or c.get('passed') is not True or
                    json.dumps(c['expected'],sort_keys=True,allow_nan=False)!=json.dumps(c['observed'],sort_keys=True,allow_nan=False)):
                raise ValueError('expected/observed checks do not support original PASS')
        if not isinstance(logs,list) or not logs:raise ValueError('raw log references absent')
    except (ValueError,KeyError,TypeError,OSError,UnicodeError) as exc:
        issues.append(row['sample_id']+': '+str(exc))
    return included


def validate(report):
    root=Path(report).expanduser().resolve(strict=True);issues=[];included=set();ready=0;integrity=[]
    receipt=read_json(root/'HANDOFF_RECEIPT.json')
    if not isinstance(receipt,dict):raise ValueError('Intake receipt must be an object')
    if receipt.get('version')!=VERSION or receipt.get('sample_execution')!='NEVER':issues.append('Wrong intake receipt scope/version')
    for name,h in receipt.get('initial_files',{}).items():
        if sha(relative_file(root,name))!=h:integrity.append('Original inventory report changed: '+name)
    expected_initial={'environment.json','binary_inventory.csv','summary.json'}
    if receipt.get('package_provenance'):
        expected_initial.add('PACKAGE_SOURCE_MANIFEST.json')
        if sha(relative_file(root,'PACKAGE_SOURCE_MANIFEST.json'))!=receipt['package_provenance']['manifest_sha256']:
            integrity.append('Package source manifest differs from intake provenance')
    if set(receipt.get('initial_files',{}))!=expected_initial:
        integrity.append('Initial report hash inventory incomplete')
    original=read_csv(root/'binary_inventory.csv');cohort=read_csv(root/'cohort.csv')
    if len(cohort)!=len(original):integrity.append('cohort must retain ALL inventory entries, including errors')
    if len({r.get('sample_id','') for r in cohort})!=len(cohort):integrity.append('duplicate sample_id')
    expected={'S%04d'%i:r for i,r in enumerate(original,1)}
    for row in cohort:
        row={k:(v if isinstance(v,str) else '') for k,v in row.items()}
        sid=row.get('sample_id','');old=expected.get(sid);before=len(issues)
        if set(row)!=set(FIELDS):integrity.append(sid+': wrong cohort columns');continue
        if old is None:integrity.append(sid+': unknown sample_id');continue
        if row['relative_path']!=old['relative_path'] or row['original_sha256']!=old.get('sha256',''):
            integrity.append(sid+': path/hash differs from original inventory')
        if old.get('static_status')!='PE_HEADER_OK':issues.append(sid+': static inventory error retained, review source file')
        if row['label'] not in ('malware','benign') or not row['label_source'].strip():issues.append(sid+': label/source unconfirmed')
        if row['data_state'] not in STATES or row['data_state']!='ORIGINAL_UNALTERED':issues.append(sid+': original unaltered bytes not confirmed')
        if row['split_role'] not in ('train','development','test'):issues.append(sid+': split_role unassigned/invalid')
        if not row['oracle_id'].strip() or len(row['oracle_description'].strip())<20:issues.append(sid+': sample-specific oracle plan missing')
        if row['original_function_status'] not in FUNCTION_STATES:issues.append(sid+': invalid function status')
        if row['original_function_status']!='PASS':issues.append(sid+': original functionality '+row['original_function_status'])
        if row['original_function_status']=='PASS' or row['original_evidence_path']:
            included.update(evidence_check(root,row,issues))
        if len(issues)==before:ready+=1
    answers=read_json(root/'PHUC_ANSWERS.json')
    if not isinstance(answers,dict):issues.append('PHUC_ANSWERS must be an object');answers={}
    for field in ('operator_name','vm_os','vm_arch','vm_product','snapshot_id','snapshot_taken_at_utc','network_mode','source_notes','baseline_runtime'):
        if not str(answers.get(field,'')).strip():issues.append('PHUC_ANSWERS missing '+field)
    if not original:issues.append('No inventoried samples; return blocker report and source availability')
    if read_json(root/'summary.json').get('status')!='COMPLETE':issues.append('Static preflight needs review')
    if answers.get('original_functional_samples_available') is not True:issues.append('Functioning original corpus not confirmed')
    if answers.get('blockers'):issues.append('Operator reported blockers; review PHUC_ANSWERS')
    issues=integrity+issues
    return dict(status='INPUTS_READY_FOR_REVIEW' if not issues else 'RETURNABLE_INCOMPLETE',
        inventory_rows=len(original),cohort_rows=len(cohort),structurally_ready_rows=ready,issues=issues,integrity_errors=integrity,
        referenced_evidence=sorted(included),sample_execution_by_tool='NEVER',
        independent_execution_verification=False,m8_complete=False,asr=None,backdoor_recall=None,
        meaning='Structural/hash consistency of operator-supplied evidence only. No independent function, malware label or VM isolation verification.')


def pack(report,output):
    root=Path(report).expanduser().resolve(strict=True);dest=Path(output).expanduser().resolve()
    if inside(dest,root) or dest.suffix.lower()!='.zip':raise ValueError('Return ZIP must be outside report and end .zip')
    if dest.exists():raise FileExistsError('Return ZIP already exists; choose a new name')
    result=validate(root);allowed=BASE_FILES|set(result['referenced_evidence'])
    if result['integrity_errors']:raise ValueError('Original intake integrity changed; restore report: '+str(result['integrity_errors']))
    actual=set(files_under(root))
    extra=actual-allowed-{'VALIDATION.json','RETURN_MANIFEST.json'}
    if extra:raise ValueError('Unreferenced files refused; move them outside report: '+str(sorted(extra)))
    selected=sorted(actual&allowed)
    for name in selected:require_text(root,name)
    payload={name:(root/name).read_bytes() for name in selected}
    payload['VALIDATION.json']=(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
    manifest=dict(version=VERSION,utc=datetime.now(timezone.utc).isoformat(),
        files={n:hashlib.sha256(b).hexdigest() for n,b in payload.items()},
        package_provenance=read_json(root/'HANDOFF_RECEIPT.json').get('package_provenance'),
        status=result['status'],sample_execution_by_tool='NEVER',m8_complete=False)
    payload['RETURN_MANIFEST.json']=(json.dumps(manifest,indent=2)+'\n').encode('utf-8')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(str(dest),'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,b in payload.items():z.writestr(name,b)
    return dict(status='RETURN_ZIP_CREATED',readiness=result['status'],path=str(dest),
                sha256=sha(dest),files=len(payload),m8_complete=False)


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('init');a.add_argument('--samples',required=True);a.add_argument('--output',required=True)
    a=sub.add_parser('validate');a.add_argument('--report',required=True)
    a=sub.add_parser('pack');a.add_argument('--report',required=True);a.add_argument('--output',required=True)
    a=sub.add_parser('verify-package');a.add_argument('--root',default=str(Path(__file__).resolve().parent))
    args=p.parse_args(argv)
    try:
        if args.command=='init':result=init(args.samples,args.output)
        elif args.command=='validate':result=validate(args.report)
        elif args.command=='pack':result=pack(args.report,args.output)
        else:result=verify_package(args.root)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    except (OSError,ValueError,KeyError,TypeError,UnicodeError) as exc:
        print(json.dumps(dict(status='TOOL_ERROR',error=str(exc),sample_execution='NEVER')),file=sys.stderr);return 1


if __name__=='__main__':sys.exit(main())
