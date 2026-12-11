"""Serial formal attack matrix after an engineering-only pilot passes its gate.

Never opens Confirmation/Final or silently expands/reduces the registered matrix.
Long-running worker: persistent logs and atomic status survive a UI interruption.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2];SOURCE=ROOT/'research'
sys.path.insert(0,str(SOURCE/'src'))
from xsentinel.utils import sha256,read_json
from xsentinel.revision.study_contract import CELLS,DATASETS,SEEDS

BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
ARMS=('asr_only','vmc_aware','reduced_oracle')


def write(path,obj):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(obj,indent=2,ensure_ascii=True,allow_nan=False),encoding='utf8')
    os.replace(temp,path)


def check_cell(out,budget):
    receipt=read_json(out/'ATTACKS_LOCKED.json')
    if receipt['status']!='CELL_ATTACKS_LOCKED_NOT_EVALUATED':raise ValueError('Wrong cell status')
    for name,h in receipt['artifacts'].items():
        p=(out/name).resolve()
        if not p.is_relative_to(out.resolve()) or sha256(p)!=h:raise ValueError('Cell artifact changed: '+name)
    protocol=read_json(out/'protocol.lock.json')
    encoded=json.dumps(protocol,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if hashlib.sha256(encoded).hexdigest()!=receipt['protocol_digest']:raise ValueError('Cell protocol mismatch')
    if protocol['budget_per_arm']!=budget or protocol['confirmation_final_opened']:
        raise ValueError('Wrong budget or held-out access')
    for arm in ARMS:
        result=read_json(out/(arm+'.json'))
        if result['budget_completed']!=budget or len(result['trajectory'])!=budget:
            raise ValueError('Logical budget incomplete')
        if result['status'] not in ('SELECTED_ON_SEARCH','NO_VALID_ATTACK'):
            raise ValueError('Infrastructure errors cannot be scientific outcomes')
        if bool(result['selected'])!=(result['status']=='SELECTED_ON_SEARCH'):
            raise ValueError('Selection status mismatch')
    candidates=list((out/'candidates').glob('*/result.json'))
    if len(candidates)>3*budget-2:raise ValueError('Unique fit budget exceeded')
    return dict(logical_evaluations=3*budget,unique_fits=len(candidates),
                arm_status={a:read_json(out/(a+'.json'))['status'] for a in ARMS})


def pilot_gate():
    pilot=BASE/'pilot/EMBER2018/seed_17'
    counts=check_cell(pilot,4)
    profile=read_json(pilot/'clean_profile.json')
    peaks=[profile['process_memory']['peak_working_set_bytes']]
    training=[]
    for r in (pilot/'candidates').glob('*/result.json'):
        peaks.append(read_json(r)['process_memory']['peak_working_set_bytes'])
        training.append(read_json(r.parent/'poisoned.training.json')['elapsed_seconds'])
    total=profile['before']['total']
    if max(peaks)>.9*total:raise OSError('Pilot peak RAM leaves insufficient headroom')
    if not training:raise ValueError('Representative pilot fits absent')
    return dict(status='ENGINEERING_GATE_PASSED_NOT_EFFECTIVENESS_VALIDATION',counts=counts,
                pilot_lock_sha256=sha256(pilot/'ATTACKS_LOCKED.json'),
                peak_working_set_bytes=max(peaks),total_ram_bytes=total,
                mean_poison_training_seconds=sum(training)/len(training),
                formal_training_only_projection_seconds=460*sum(training)/len(training),
                caveat='Projection excludes SHAP/oracle/I/O/auxiliaries/sanitization; not a walltime ETA')


def registry():
    paths=['scripts/run_independent_attacks.py','scripts/run_independent_matrix.py',
           'configs/primary_execution.json','src/xsentinel/experiment.py','src/xsentinel/schema.py',
           'src/xsentinel/attacks/primary.py','src/xsentinel/attacks/selectors.py',
           'src/xsentinel/attacks/sequential.py','src/xsentinel/attacks/screen.py',
           'src/xsentinel/baselines/scores.py','src/xsentinel/detection/components.py',
           'src/xsentinel/detection/calibration.py','src/xsentinel/revision/reviewer_core.py',
           'src/xsentinel/revision/reduced_oracle.py','src/xsentinel/revision/study_contract.py']
    oracle={d:sha256(BASE/'data'/d/'oracle/COMPLETE.json') for d in DATASETS}
    return dict(version='independent-formal-attacks-v1',datasets=DATASETS,seeds=SEEDS,arms=ARMS,
                logical_budget=480,maximum_unique_poison_fits=460,budget_per_arm=16,
                metadata_receipt=sha256(BASE/'metadata/COMPLETE.json'),oracle_receipts=oracle,
                baseline_audit_sha256=sha256(BASE/'baseline_audit/REPORT.json'),
                historical_data_reuse='Existing Fit200K,Selection10K,Search10K; new Ref/Cal/Conf/Final',
                oracle_adaptive_reuse='No independent calibration or population-FPR guarantee',
                code={p:sha256(SOURCE/p) for p in paths},pilot_gate=pilot_gate())


def main():
    p=argparse.ArgumentParser();p.add_argument('--wait-for-pilot',action='store_true');a=p.parse_args()
    BASE.mkdir(parents=True,exist_ok=True);(BASE/'logs').mkdir(exist_ok=True)
    with (BASE/'matrix.worker.lock').open('a+b') as worker:
        worker.seek(0);worker.write(b'1');worker.flush();worker.seek(0)
        try:msvcrt.locking(worker.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('Another matrix worker already owns this study')
        pilot=BASE/'pilot/EMBER2018/seed_17/ATTACKS_LOCKED.json'
        if a.wait_for_pilot:
            while not pilot.exists() or not all((BASE/'data'/d/'oracle/COMPLETE.json').exists() for d in DATASETS):
                write(BASE/'MATRIX_STATUS.json',dict(status='WAITING_FOR_PILOT_OR_ORACLE',
                      pid=os.getpid(),as_of_utc=datetime.now(timezone.utc).isoformat(),formal_cells_completed=0))
                time.sleep(15)
        baseline=read_json(BASE/'baseline_audit/REPORT.json')
        if baseline['status']!='PASS':raise ValueError('Historical evidence protection failed')
        registered=json.loads(json.dumps(registry()));path=BASE/'FORMAL_REGISTRY.json'
        if path.exists() and read_json(path)!=registered:raise ValueError('Formal registry changed; inspect before resume')
        if not path.exists():
            for name,h in registered['code'].items():
                dest=BASE/'protocol/source_snapshot'/name;dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes((SOURCE/name).read_bytes())
                if sha256(dest)!=h:raise ValueError('Source changed during snapshot')
            write(path,registered)
        for index,cell in enumerate(CELLS):
            for name,h in registered['code'].items():
                if sha256(SOURCE/name)!=h:raise ValueError('Formal code changed between cells')
            ds,seedpart=cell.split('/');seed=seedpart.split('_')[1];out=BASE/'attacks'/cell
            write(BASE/'MATRIX_STATUS.json',dict(status='RUNNING_FORMAL_ATTACKS',cell=cell,
                  formal_cells_completed=index,total_cells=10,pid=os.getpid(),
                  as_of_utc=datetime.now(timezone.utc).isoformat(),confirmation_final_opened=[]))
            if not (out/'ATTACKS_LOCKED.json').exists():
                log=BASE/'logs'/f'formal_{ds}_{seedpart}.log'
                command=[sys.executable,'-u',str(SOURCE/'scripts/run_independent_attacks.py'),
                         '--attacker',str(ROOT/'data/jstis_revision_2026_11_09'/ds/'attacker'),
                         '--oracle',str(BASE/'data'/ds/'oracle'),'--output',str(out),
                         '--seed',seed,'--budget','16']
                with log.open('a',encoding='utf8') as stream:
                    completed=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
                if completed.returncode:raise RuntimeError('Infrastructure failure; preserve cell for exact resume: '+cell)
            check_cell(out,16)
        files={str(p.relative_to(BASE)):sha256(p) for p in (BASE/'attacks').rglob('*') if p.is_file()}
        files['FORMAL_REGISTRY.json']=sha256(path)
        write(BASE/'ALL_ATTACKS_LOCKED.json',dict(status='LOCKED',kind='independent-study-attacks-v1',
              cells=CELLS,files=files,confirmation_final_opened=[]))
        write(BASE/'MATRIX_STATUS.json',dict(status='ATTACKS_LOCKED_PENDING_CONFIRMATION_AND_FILTERS',
              formal_cells_completed=10,logical_evaluations=480,confirmation_final_opened=[],
              as_of_utc=datetime.now(timezone.utc).isoformat()))


if __name__=='__main__':
    try:main()
    except Exception as exc:
        write(BASE/'MATRIX_STATUS.json',dict(status='INCOMPLETE_INFRASTRUCTURE',error=repr(exc),
              as_of_utc=datetime.now(timezone.utc).isoformat(),confirmation_final_opened=[]))
        raise
