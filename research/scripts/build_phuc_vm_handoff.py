"""Build a small, explicitly allowlisted VM intake handoff; no malware payloads."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path(__file__).resolve().parent/'phuc_vm_handoff'
FILES=('handoff.py','test_handoff.py','m8_preflight.py','self_test.py',
       '00_DOC_TRUOC_VI.md','02_CONG_VIEC_M8_VI.md','03_EVIDENCE_SCHEMA_VI.md',
       'TIN_NHAN_GUI_PHUC.txt','templates/ORIGINAL_EVIDENCE_TEMPLATE.json')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--directory',required=True);p.add_argument('--zip',required=True)
    a=p.parse_args();dest=Path(a.directory).resolve();archive=Path(a.zip).resolve()
    allowed=(ROOT/'output/phuc_vm_handoff_2026_11_28').resolve()
    for path in (dest,archive):
        if not path.is_relative_to(allowed) or path==allowed:raise ValueError('Output must be inside handoff output namespace')
        if path.exists():raise FileExistsError('Choose new output version: '+str(path))
    dest.mkdir(parents=True);archive.parent.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        src=SOURCE/name
        if not src.is_file() or src.is_symlink():raise ValueError('Missing/invalid source: '+name)
        target=dest/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(src.read_bytes())
    (dest/'README.txt').write_bytes((dest/'00_DOC_TRUOC_VI.md').read_bytes())
    base_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    source=dict(package_id=dest.name,created_utc=datetime.now(timezone.utc).isoformat(),
                base_git_commit=base_commit,source_changes_committed=False,
                phase='A: VM/corpus/oracle intake; B: work order, not executable malware harness',
                scope='Static read-only collection + structural validation + report-only return ZIP',
                sample_execution='NEVER',malware_included=False,model_scoring_included=False,
                m8_complete=False,baseline_benign_c2='Already accepted 40/40 cases on2benign fixtures; no rerun requested',
                builder_sha256=sha(Path(__file__)))
    (dest/'SOURCE_INFO.json').write_text(json.dumps(source,indent=2,ensure_ascii=True)+'\n',encoding='utf8')
    files=sorted(p for p in dest.rglob('*') if p.is_file())
    (dest/'SHA256SUMS.txt').write_text(''.join(sha(f)+'  '+f.relative_to(dest).as_posix()+'\n' for f in files),encoding='utf8')
    manifest=dict(source,files={f.relative_to(dest).as_posix():sha(f) for f in sorted(dest.rglob('*')) if f.is_file()})
    (dest/'PACKAGE_MANIFEST.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=True)+'\n',encoding='utf8')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(dest.rglob('*')):
            if f.is_file():z.write(f,dest.name+'/'+f.relative_to(dest).as_posix())
    archive.with_suffix(archive.suffix+'.sha256').write_text(sha(archive)+'  '+archive.name+'\n',encoding='utf8')
    print(json.dumps(dict(zip=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),files=len(manifest['files'])+1)))


if __name__=='__main__':main()
