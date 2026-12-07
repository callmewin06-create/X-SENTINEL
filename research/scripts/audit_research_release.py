"""Read-only scientific release checks with explicit source/artifact roots.

No inference, training, database access or PE execution. Fresh output required.
"""
import argparse
import csv
import ctypes
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import shutil
import sys


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(4*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def output_path(path, source, artifacts):
    path = Path(path).resolve()
    protected = [source, artifacts/'data', artifacts/'research', artifacts/'.git']
    protected += [artifacts/'outputs'/x for x in ('primary', 'jstis_revision_2026_11_09')]
    protected += [p for p in (artifacts/'outputs').glob('*') if not p.name.startswith('jstis_self_service_')]
    for root in protected:
        if path.is_relative_to(root.resolve()) or root.resolve().is_relative_to(path):
            raise ValueError('Output overlaps existing source/evidence: '+str(path))
    if path.exists():
        raise FileExistsError('Fresh output required: '+str(path))
    return path


def preflight(source, artifacts):
    versions = {}; errors = []
    for name, expected in [('numpy','1.26.4'), ('lightgbm','4.6.0'), ('scikit-learn','1.6.1')]:
        try:
            versions[name] = importlib.metadata.version(name)
            if versions[name] != expected: errors.append(f'{name}: expected {expected}, got {versions[name]}')
        except importlib.metadata.PackageNotFoundError:
            errors.append('Missing dependency: '+name)
    required = [source/'src/xsentinel/schema.py', source/'requirements-lock.txt',
                source/'configs/primary_execution.json',
                artifacts/'outputs/jstis_revision_2026_11_09/followup/GLOBAL_ATTACKS_LOCK.json',
                artifacts/'outputs/jstis_revision_2026_11_09/cache_audit/PRIMARY_BEFORE.json']
    required += [artifacts/'data/jstis_revision_2026_11_09'/ds/mode/'COMPLETE.json'
                 for ds in ('EMBER2018','EMBER2024') for mode in ('attacker','evaluator')]
    for path in required:
        if not path.is_file(): errors.append('Missing required input: '+str(path))
    resources = dict(cpu_logical=os.cpu_count(), disk_free_bytes=shutil.disk_usage(artifacts).free)
    if os.name == 'nt':
        class Memory(ctypes.Structure):
            _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in
                ('total','available','page_total','page_available','virtual','virtual_available','extended')]
        m=Memory();m.length=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            resources.update(ram_total_bytes=m.total, ram_available_bytes=m.available)
    return dict(status='PASS' if not errors else 'FAIL', scope='Dependency and manifest preflight only, not full evidence verification',
                source_root=str(source), artifact_root=str(artifacts), python=sys.version, versions=versions,
                resources=resources, errors=errors,
                input_manifest=[dict(path=str(p),sha256=sha(p),bytes=p.stat().st_size) for p in required if p.is_file()])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',required=True,type=Path)
    parser.add_argument('--artifact-root',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--mode',choices=('preflight','saved-evidence','trigger-invariants'),required=True)
    a=parser.parse_args(argv); source=a.source_root.resolve(); artifacts=a.artifact_root.resolve()
    # Load code from the selected source, independent of cwd and installed V3.
    if not (source/'src/xsentinel').is_dir() or not artifacts.is_dir():
        parser.error('Existing source root with src/xsentinel and artifact root required')
    out=output_path(a.output, source, artifacts)
    out.mkdir(parents=True)
    report = None
    try:
        sys.path.insert(0,str(source/'src'))
        report=preflight(source,artifacts)
        if report['status'] != 'PASS':
            raise ValueError('Preflight failed: '+'; '.join(report['errors']))
        if a.mode=='saved-evidence':
            from xsentinel.revision.saved_evidence_audit import verify_saved
            report=verify_saved(source,artifacts)
        elif a.mode=='trigger-invariants':
            from xsentinel.revision.trigger_invariants import inventory,audit_inventory
            rows=inventory(artifacts)
            sources=sorted({r['source'] for r in rows})
            before=[dict(path=str(p.relative_to(artifacts)),sha256=sha(p)) for p in sources]
            report=audit_inventory(rows)
            report['input_manifest']=before
            # A second streaming hash check detects input drift during audit.
            if any(sha(artifacts/r['path']) != r['sha256'] for r in report['input_manifest']):
                raise ValueError('Inputs changed during audit')
            with (out/'endpoints.csv').open('w',encoding='utf8',newline='') as stream:
                fields=['group','dataset','endpoint','fingerprint','schema','status']
                writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(report['endpoints'])
            with (out/'unique_specs.csv').open('w',encoding='utf8',newline='') as stream:
                fields=['fingerprint','schema','status'];writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(report['unique_specs'])
        report['mode']=a.mode
        report['audit_code_manifest']=[dict(path=str(p.relative_to(source)),sha256=sha(p)) for p in
            [Path(__file__).resolve(),source/'src/xsentinel/revision/trigger_invariants.py',source/'src/xsentinel/revision/saved_evidence_audit.py']]
    except Exception as exc:
        report=dict(status='FAIL',mode=a.mode,error=str(exc),preflight=report)
    (out/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('endpoints','unique_specs','input_manifest','preflight')},ensure_ascii=True))
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())
