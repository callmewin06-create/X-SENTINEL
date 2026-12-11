"""Extract a fresh reproduction ZIP and check bytes and software tests."""
import argparse,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--zip',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    archive=a.zip.resolve();out=a.output.resolve()
    if out.exists():raise ValueError('Fresh QA output directory required')
    out.mkdir(parents=True);unpack=out/'unpacked có dấu';unpack.mkdir()
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad:raise ValueError('Bad ZIP CRC: '+bad)
        for name in z.namelist():
            if not (unpack/name).resolve().is_relative_to(unpack.resolve()):raise ValueError('Unsafe ZIP member')
        z.extractall(unpack)
    candidates=list(unpack.glob('*/PACKAGE_MANIFEST.json'))
    if len(candidates)!=1:raise ValueError('Ambiguous package root')
    root=candidates[0].parent;env=dict(os.environ,PYTHONUTF8='1')
    commands=[('manifest',[sys.executable,str(root/'research/scripts/verify_independent_package.py'),'--root',str(root)]),
       ('tests',[sys.executable,'-m','pytest','tests/test_independent_filters.py','tests/test_independent_study.py',
        'tests/test_independent_pipeline.py','tests/test_independent_evaluation.py','tests/test_trigger_invariants.py','tests/test_article_release_guards.py','-q'])]
    if json.loads((root/'PACKAGE_SCOPE.json').read_text())['status']=='FINAL_SAVED_EVIDENCE':
        commands.append(('scores',[sys.executable,str(root/'research/scripts/verify_independent_package.py'),'--root',str(root),'--scores']))
    records=[]
    for name,cmd in commands:
        process=subprocess.run(cmd,cwd=root/'research',env=env,capture_output=True,text=True,encoding='utf8',errors='replace')
        (out/(name+'.log')).write_text(process.stdout+'\n'+process.stderr,encoding='utf8')
        records.append(dict(check=name,exit_code=process.returncode,log=name+'.log'))
    report=dict(status='PASS' if all(r['exit_code']==0 for r in records) else 'FAIL',
       archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),checks=records,interpreter=sys.executable,
       dependencies_clean_installed=False,full_scientific_reproduction_validated=False,
       scope='Extracted Unicode-path software smoke and manifest consistency; optional saved-score arithmetic only')
    (out/'QA_REPORT.json').write_text(json.dumps(report,indent=2),encoding='utf8');print(json.dumps(report))
    if report['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()
