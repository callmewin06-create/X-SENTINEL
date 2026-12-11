"""Exclusive evaluator launcher. Does not change scientific methods or budgets."""
import hashlib,json,msvcrt,os,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'


def main():
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE','') not in ('','0'):
        raise RuntimeError('Audit assertions require unoptimized Python')
    with (BASE/'evaluation.worker.lock').open('a+b') as f:
        f.seek(0);f.write(b'1');f.flush();f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        paths=list((ROOT/'research/src/xsentinel').rglob('*.py'))
        paths.extend(ROOT/'research/scripts'/n for n in ('evaluate_independent_study.py','audit_independent_results.py','prepare_independent_study.py','run_independent_evaluation_once.py'))
        hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        while not (BASE/'ALL_FILTERS_LOCKED.json').exists():time.sleep(15)
        for name,h in hashes.items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise ValueError('Scientific source changed while waiting: '+name)
        receipt=BASE/'EVALUATION_LAUNCH_CODE.json'
        payload=dict(version=1,code=hashes,python=sys.version,optimization=sys.flags.optimize)
        if receipt.exists():
            if json.loads(receipt.read_text())!=payload:raise ValueError('Evaluation launch identity drift')
        else:receipt.write_text(json.dumps(payload,indent=2),encoding='utf8')
        subprocess.run([sys.executable,str(ROOT/'research/scripts/evaluate_independent_study.py')],cwd=ROOT,check=True)


if __name__=='__main__':main()
