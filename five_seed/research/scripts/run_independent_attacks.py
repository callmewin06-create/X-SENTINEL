"""Independent score-oracle poisoning study; pilot budget4 is development only.

Optimizer uses Fit/Selection/Search; the declared oracle additionally owns new
Reference/Calibration pools. Confirmation/Final remain sealed for all ten cells.
"""
import argparse
import ctypes
from ctypes import wintypes
from dataclasses import asdict
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
import shutil
import time
import lightgbm as lgb
import numpy as np

ROOT=Path(__file__).resolve().parents[2]; SOURCE=ROOT/'research'; sys.path.insert(0,str(SOURCE/'src'))
from xsentinel.schema import get_schema
from xsentinel.utils import read_json,write_json,sha256
from xsentinel.experiment import train
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.attacks.selectors import select_supplementary
from xsentinel.attacks.screen import screen_primary
from xsentinel.attacks.sequential import canonical,fingerprint
from xsentinel.revision.reduced_oracle import run_search,ReducedOracle
from xsentinel.baselines.scores import contributions
from xsentinel.detection.components import primary_components,COMPONENT_VERSIONS
from materialize_jstis_attacker import resource_memory

RULES={'min_eligible':1000,'min_asr':.5,'min_paired_gain':.2,'strict_max_accuracy_drop':.005}
SELECTORS=('count_abs_shap',)
PROFILES=('vector_stress',)


def process_memory():
    class COUNTERS(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[
            (k,ctypes.c_size_t) for k in ('peak_ws','ws','peak_paged','paged','peak_nonpaged','nonpaged','commit','peak_commit')]
    c=COUNTERS();c.cb=ctypes.sizeof(c)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(c),c.cb):
        raise OSError('Cannot measure actual worker peak memory')
    return {'worker_pid':os.getpid(),'peak_working_set_bytes':c.peak_ws,'peak_commit_bytes':c.peak_commit}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--attacker',required=True); p.add_argument('--output',required=True)
    p.add_argument('--seed',type=int,choices=[17,29,43,59,71],required=True)
    p.add_argument('--phase',choices=['clean_profile','all'],default='all')
    p.add_argument('--oracle',required=True); p.add_argument('--budget',type=int,choices=[4,16],required=True)
    a=p.parse_args(); source=Path(a.attacker); out=Path(a.output).resolve()
    base=(ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion').resolve()
    namespace='pilot' if a.budget==4 else 'attacks'
    if not out.is_relative_to(base/namespace) or out==base/namespace:
        raise PermissionError('Output must be inside the declared study namespace')
    if (base/'ALL_ATTACKS_LOCKED.json').exists() and namespace=='attacks' and not (out/'ATTACKS_LOCKED.json').exists():
        raise PermissionError('Formal attacks already globally sealed')
    out.mkdir(parents=True,exist_ok=True)
    receipt=read_json(source/'COMPLETE.json'); schema=get_schema(receipt['lock']['schema'])
    if receipt['counts']!={'fit':200000,'selection':10000,'development':10000}:
        raise ValueError('No silent budget reduction')
    for name,h in receipt['array_sha256'].items():
        if sha256(source/name)!=h: raise ValueError('Attacker array changed: '+name)
    roles={r:{k:np.load(source/f'{r}.{k}.npy',mmap_mode='r',allow_pickle=False) for k in ('X','y','ids')}
           for r in ('fit','selection','development')}
    oracle_root=Path(a.oracle).resolve()
    expected=(ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion/data'/schema.dataset/'oracle').resolve()
    if oracle_root!=expected:raise PermissionError('Only newly allocated oracle pools accepted')
    oracle_receipt=read_json(oracle_root/'COMPLETE.json')
    if set(oracle_receipt['roles'])!={'reference','calibration'}:raise PermissionError('Wrong oracle roles')
    for name,h in oracle_receipt['files'].items():
        if Path(name).name!=name or sha256(oracle_root/name)!=h:raise ValueError('Oracle array changed')
    ref=np.load(oracle_root/'reference.X.npy',mmap_mode='r');cal=np.load(oracle_root/'calibration.X.npy',mmap_mode='r')
    if np.any(np.load(oracle_root/'reference.y.npy')) or np.any(np.load(oracle_root/'calibration.y.npy')):raise ValueError('Oracle pools must be benign')
    oracle=ReducedOracle(ref,cal,schema)
    cfg=read_json(SOURCE/'configs/primary_execution.json')
    paths=['experiment.py','schema.py','attacks/primary.py','attacks/selectors.py',
           'attacks/sequential.py','attacks/screen.py','baselines/scores.py','detection/components.py',
           'detection/calibration.py','revision/reviewer_core.py','revision/reduced_oracle.py']
    lock={'version':'independent-reduced-oracle-v1','oracle_receipt_sha256':sha256(oracle_root/'COMPLETE.json'),'oracle_code_sha256':sha256(SOURCE/'src/xsentinel/revision/reduced_oracle.py'),'threat_model':'declared exact defender score oracle; Ref/Cal adaptive reuse; Conf/Final sealed','dataset':schema.dataset,'seed':a.seed,
          'attacker_receipt_sha256':sha256(source/'COMPLETE.json'),'schema_sha256':schema.fingerprint,
          'execution':cfg,'screen':RULES,'selectors':SELECTORS,'profiles':PROFILES,'k':10,
          'rate':.02,'denominator':'all_fit','budget_per_arm':a.budget,'objective_n':1000,
          'view_quotas':None,'optimizer_roles':['fit','selection','development'],
          'oracle_roles':['reference','calibration'],'confirmation_final_opened':[],
          'oracle_scoring':{'reference_rows':500,'calibration_rows':2000,'objective_rows':1000,
                            'calibration_batch':2000,'objective_batch':128,'strict_alert':'score > tau'},
          'code':{s:sha256(SOURCE/'src/xsentinel'/s) for s in paths},
          'runner_sha256':sha256(__file__),'vmc_version':COMPONENT_VERSIONS['M3_view_mass'],
          'runtime':{'python':sys.version,'numpy':np.__version__,'lightgbm':lgb.__version__},
          'poison_buffer':'file-backed-float32-batches128'}
    # Normalize tuple/list representations before comparing JSON receipts.
    lock=json.loads(json.dumps(lock)); lockpath=out/'protocol.lock.json'
    if lockpath.exists() and read_json(lockpath)!=lock: raise ValueError('Protocol/code changed; use new run')
    write_json(lockpath,lock); protocol_digest=digest(lock)
    if (out/'ATTACKS_LOCKED.json').exists():
        sealed=read_json(out/'ATTACKS_LOCKED.json')
        if sealed['protocol_digest']!=protocol_digest:raise ValueError('Cell protocol changed')
        for name,h in sealed['artifacts'].items():
            p=(out/name).resolve()
            if not p.is_relative_to(out) or sha256(p)!=h:raise ValueError('Sealed cell changed')
        print('CELL_ALREADY_LOCKED',schema.dataset,a.seed,flush=True);return
    X,y=roles['fit']['X'],roles['fit']['y']; dev=roles['development']; sel=roles['selection']
    start=time.perf_counter(); memory=resource_memory()
    if memory['available']<3*1024**3: raise OSError('RAM gate: <3GiB free before clean fit')
    print('CLEAN_FIT_START',schema.dataset,a.seed,memory,flush=True)
    clean=train(X,y,out/'clean.txt',cfg,a.seed,schema=schema)
    write_json(out/'clean_profile.json',{'elapsed_including_resume_seconds':time.perf_counter()-start,
        'before':memory,'after':resource_memory(),'rows':len(X),'rounds':500,
        'model_sha256':sha256(out/'clean.txt'),'process_memory':process_memory(),
        'fit_elapsed_seconds':read_json(out/'clean.training.json')['elapsed_seconds'],
        'status':'CLEAN_FIT_COMPLETE_ONLY'})
    if a.phase=='clean_profile': return
    # Full's single clean Behavioral auxiliary is a separate 150-round fit.
    behavioral=train(X,y,out/'behavioral.txt',cfg,a.seed,view='behavioral',schema=schema)
    del behavioral; gc.collect()
    clean_p=clean.predict(dev['X'],num_threads=4); malware=dev['y']==1
    xm=np.asarray(dev['X'][malware]); eligible=clean_p[malware]>=.5
    if eligible.sum()<1000: raise ValueError('Insufficient fixed Search eligibility for objective')
    objective=np.flatnonzero(eligible)[:1000]
    np.save(out/'objective_ids.npy',dev['ids'][malware][objective])
    objective_digest=sha256(out/'objective_ids.npy')
    phi_path=out/'selection_phi.npy'
    if phi_path.exists():
        phistate=read_json(out/'selection_phi.json')
        if sha256(phi_path)!=phistate['sha256'] or phistate['model_sha256']!=sha256(out/'clean.txt'): raise ValueError('Selection SHAP identity changed')
        phi=np.load(phi_path,mmap_mode='r')
    else:
        phi=np.lib.format.open_memmap(phi_path,mode='w+',dtype='float64',shape=sel['X'].shape)
        for start in range(0,len(phi),128): phi[start:start+128]=contributions(clean,sel['X'][start:start+128],schema=schema)
        phi.flush(); write_json(out/'selection_phi.json',{'sha256':sha256(phi_path),'model_sha256':sha256(out/'clean.txt')})
    poison_ids=np.random.default_rng(a.seed).choice(np.flatnonzero(y==0),4000,replace=False)
    np.save(out/'poison_source_ids.npy',roles['fit']['ids'][poison_ids])
    poison_digest=sha256(out/'poison_source_ids.npy')
    catalogue={j:np.unique(np.asarray(sel['X'][:,j],dtype=np.float32)) for j in range(schema.dim)
               if np.ptp(sel['X'][:,j])>0}
    results=[]; initialization=None
    def evaluate(candidate,trigger_digest):
        directory=out/'candidates'/trigger_digest; directory.mkdir(parents=True,exist_ok=True)
        fitkey=digest({'protocol':protocol_digest,'trigger':candidate,'poison_ids':poison_digest})
        scorekey=digest({'fitkey':fitkey,'objective_ids':objective_digest,'vmc':lock['vmc_version'],
                         'batch_size':128,'search':receipt['array_sha256']['development.X.npy']})
        complete=directory/'result.json'
        if complete.exists():
            cached=read_json(complete)
            if cached['fitkey']!=fitkey or cached['scorekey']!=scorekey or cached['model_sha256']!=sha256(directory/'poisoned.txt'):
                raise ValueError('Candidate cache mismatch')
            return cached['metrics']
        idx,val=zip(*candidate)
        trigger=VectorTrigger('supplementary_noquota','vector_stress',schema.version,schema.fingerprint,idx,val)
        write_json(directory/'trigger.json',asdict(trigger))
        if resource_memory()['available']<2*1024**3:
            raise OSError('RAM gate before file-backed poison buffer; no budget reduction')
        if shutil.disk_usage(out).free<int(1.25*X.nbytes)+12*1024**3:
            raise OSError('Disk gate before file-backed poison buffer')
        work=out/'poison_work.npy'
        poisoned=np.lib.format.open_memmap(work,mode='w+',dtype='float32',shape=X.shape)
        for start in range(0,len(X),128):poisoned[start:start+128]=X[start:start+128]
        poisoned[np.ix_(poison_ids,idx)]=val;poisoned.flush()
        model=train(poisoned,y,directory/'poisoned.txt',cfg,a.seed,schema=schema)
        del poisoned; gc.collect(); work.unlink()
        xt=trigger.apply(xm,schema)
        screen=screen_primary(clean_p,model.predict(dev['X'],num_threads=4),clean.predict(xt,num_threads=4),
                              model.predict(xt,num_threads=4),dev['y'],RULES)
        feedback=oracle.query(model,xt[objective])
        metrics={'eligible':screen['n_eligible'],'asr':screen['asr']['rate'],
                 'paired_gain':screen['paired_gain'],'accuracy_drop':screen['accuracy_drop'],'mean_vmc':feedback['mean_vmc'],**feedback}
        write_json(complete,{'fitkey':fitkey,'scorekey':scorekey,'model_sha256':sha256(directory/'poisoned.txt'),
                            'metrics':metrics,'screen':screen,'trigger':asdict(trigger),
                            'oracle_physical_queries':1,'oracle_internal_rows':3500,
                            'process_memory':process_memory(),'system_memory':resource_memory()})
        del model,xt; gc.collect(); print('CANDIDATE_COMPLETE',trigger_digest,metrics,flush=True)
        return metrics
    trigger,meta=select_supplementary(clean,sel['X'],schema=schema,profile='vector_stress',selector='count_abs_shap',phi=phi)
    initialization=canonical(trigger.indices,trigger.values)
    write_json(out/'static_control.json',dict(trigger=asdict(trigger),metadata=meta,fingerprint=fingerprint(initialization)))
    for arm in ('asr_only','vmc_aware','reduced_oracle'):
        trajectory=out/f'{arm}.trajectory.jsonl'
        # Replaying deterministic cached candidates is safe; rebuild one full log.
        with trajectory.open('w',encoding='utf8') as stream:
            def log(row):
                stream.write(json.dumps(row,allow_nan=False)+'\n'); stream.flush()
            result=run_search(initialization,catalogue,evaluate,arm=arm,seed=a.seed,budget=a.budget,on_step=log)
        write_json(out/f'{arm}.json',result)
    write_json(out/'ATTACKS_LOCKED.json',{'status':'CELL_ATTACKS_LOCKED_NOT_EVALUATED','protocol_digest':protocol_digest,
        'artifacts':{str(p.relative_to(out)):sha256(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='ATTACKS_LOCKED.json'},
        'heldout_roles_opened':['oracle_reference','oracle_calibration'],'confirmation_final_opened':[]})


if __name__=='__main__':
    try: main()
    except Exception as exc:
        # Never label a crashed or resource-limited run as NO_VALID_ATTACK.
        print('INCOMPLETE_INFRASTRUCTURE',type(exc).__name__,str(exc),file=sys.stderr,flush=True)
        raise
