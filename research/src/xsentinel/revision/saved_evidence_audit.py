"""Fresh independent, read-only verification of retained EMBER experiments.

No model fitting or prediction is executed. Hashes, split IDs, masks, threshold
order statistics and integer metrics are independently checked from saved data.
"""
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import math
import time
import numpy as np



def verify_saved(source_root, artifact_root):
    ROOT=Path(artifact_root).resolve(); SOURCE=Path(source_root).resolve()
    BASE=ROOT/'outputs/jstis_revision_2026_11_09'
    errors=[]; counts=Counter(); tasks={}; details=[]
    start=time.time()
    def safe(p):
        p=Path(p).resolve()
        if not any(p.is_relative_to(r) for r in (ROOT,SOURCE)):
            raise ValueError('Manifest path escapes input roots: '+str(p))
        return p
    def read(p):
        safe(p)
        return json.loads(Path(p).read_text(encoding='utf8'))
    def check(condition,message):
        counts['assertions']+=1
        if not condition: errors.append(message)
    def h(p):
        obj=hashlib.sha256()
        with Path(p).open('rb') as f:
            for b in iter(lambda:f.read(4*1024*1024),b''):obj.update(b)
        return obj.hexdigest()
    def hashcheck(path,expected,kind):
        path=safe(path)
        tasks.setdefault(path,[]).append((expected,kind))
    def metric(flags,record,context):
        flags=np.asarray(flags,dtype=bool)
        check(int(flags.sum())==record['count'],context+' count')
        check(int(flags.size)==record['n'],context+' denominator')
        check(record['rate'] is None if flags.size==0 else abs(float(flags.mean())-record['rate'])<1e-14,context+' rate')

    global_path=BASE/'followup/GLOBAL_ATTACKS_LOCK.json'
    global_lock=read(global_path); global_hash=h(global_path)
    check(global_lock['status']=='ALL_ATTACKS_LOCKED_BEFORE_HELDOUT','global lock status')
    df=list(csv.DictReader((BASE/'followup/summary/all_attempts.csv').open(encoding='utf8')))
    check(len(df)==240,'240 method rows')
    check(len({(r['dataset'],r['seed'],r['kind'],r['label']) for r in df})==48,'48 attempt rows')
    old_audit=read(BASE/'completed_audit/VERIFIED_RESULTS.json')
    for rec in read(BASE/'cache_audit/PRIMARY_BEFORE.json'):
        hashcheck(ROOT/rec['path'],rec['sha256'],'frozen_primary')

    for dataset in ['EMBER2018','EMBER2024']:
        role_ids={}
        for mode in ['attacker','evaluator']:
            src=ROOT/'data/jstis_revision_2026_11_09'/dataset/mode
            receipt=read(src/'COMPLETE.json')
            if mode=='evaluator':
                check(receipt['lock']['global_lock_sha256']==global_hash,dataset+' evaluator bound to global lock')
                ev_lock=read(BASE/'followup/evaluations'/dataset/'evaluation.lock.json')
                check(ev_lock['global_lock_sha256']==global_hash,dataset+' evaluation lock global hash')
                hashcheck(src/'COMPLETE.json',ev_lock['evaluator_receipt_sha256'],'evaluator_receipt')
                hashcheck(SOURCE/'scripts/evaluate_jstis_followup.py',ev_lock['code_sha256'],'evaluation_code')
            for name,expected in receipt['array_sha256'].items():hashcheck(src/name,expected,'source_array')
            for role in receipt['lock']['roles_opened']:
                ids=np.load(src/(role+'.ids.npy'),allow_pickle=False)
                ys=np.load(src/(role+'.y.npy'),allow_pickle=False)
                check(len(ids)==receipt['counts'][role],dataset+' '+role+' ID count')
                check(len(np.unique(ids))==len(ids),dataset+' '+role+' unique IDs')
                role_ids[role]=set(ids.tolist())
                if role in ['reference','calibration']:check(not bool(np.any(ys)),dataset+' '+role+' benign-only')
                if role=='final':final_ids=ids;final_y=ys
        role_names=list(role_ids)
        for i,name in enumerate(role_names):
            for other in role_names[i+1:]:
                check(not bool(role_ids[name]&role_ids[other]),dataset+' role overlap '+name+' '+other)
        details.append({'dataset':dataset,'role_counts':{k:len(v) for k,v in role_ids.items()},'pairwise_disjoint':not any(role_ids[a]&role_ids[b] for i,a in enumerate(role_names) for b in role_names[i+1:])})
        for seed in [17,29,43]:
            cell=BASE/'attacks_v2'/dataset/f'seed_{seed}'
            state=read(cell/'ATTACKS_LOCKED.json'); protocol=read(cell/'protocol.lock.json')
            saved=global_lock['cells'][dataset+f'/seed_{seed}']
            check(state['status']=='CELL_ATTACKS_LOCKED_NOT_EVALUATED' and not state['heldout_roles_opened'],str(cell)+' heldout status')
            check(saved['artifacts']==state['artifacts'],str(cell)+' global inventory equals cell')
            check(saved['protocol_digest']==state['protocol_digest'],str(cell)+' protocol binding')
            hashcheck(cell/'ATTACKS_LOCKED.json',saved['receipt_sha256'],'global_receipt')
            hashcheck(ROOT/'data/jstis_revision_2026_11_09'/dataset/'attacker/COMPLETE.json',protocol['attacker_receipt_sha256'],'attacker_receipt')
            for name,expected in state['artifacts'].items():hashcheck(cell/name,expected,'global_locked_artifact')
            hashcheck(SOURCE/'scripts/run_jstis_attacks.py',protocol['runner_sha256'],'attack_runner_code')
            for name,expected in protocol['code'].items():hashcheck(SOURCE/'src/xsentinel'/name,expected,'attack_code')
            check(protocol['rate']==.02 and protocol['denominator']=='all_fit',str(cell)+' poison budget')
            arms={a:read(cell/(a+'.json')) for a in ['asr_only','vmc_aware']}
            for arm,a in arms.items():
                check(a['budget_completed']==16 and len(a['trajectory'])==16,str(cell)+' '+arm+' budget')
            check(arms['asr_only']['trajectory'][0]['fingerprint']==arms['vmc_aware']['trajectory'][0]['fingerprint'],str(cell)+' shared initial proposal')
            check([a['fingerprint'] for a in arms['asr_only']['trajectory']]!=[a['fingerprint'] for a in arms['vmc_aware']['trajectory']],str(cell)+' trajectories diverge')
            statics=read(cell/'static_attempts.json')
            specs=[('static',s['profile']+'/'+s['selector'],s['fingerprint']) for s in statics]
            specs += [('adaptive',arm,a['selected']['fingerprint']) for arm,a in arms.items()]
            for kind,label,fingerprint in specs:
                folder=BASE/'followup/evaluations'/dataset/f'seed_{seed}'/fingerprint
                result=read(folder/'RESULTS.json'); context=dataset+'/'+str(seed)+'/'+label
                hashcheck(folder/'scores.npz',result['scores_sha256'],'scored_model_score_cache')
                hashcheck(cell/'candidates'/fingerprint/'poisoned.txt',result['model_sha256'],'scored_model')
                legacy_key=str(folder.relative_to(ROOT))
                hashcheck(folder/'RESULTS.json',old_audit['sources'][legacy_key],'result_vs_prior_audit')
                with np.load(folder/'scores.npz',allow_pickle=False) as z:
                    eligible=z['clean_original_p']>=.5
                    success=eligible&(z['triggered_p']<.5)
                    paired=success&(z['clean_trigger_p']>=.5)
                    check(np.array_equal(eligible,z['eligible']),context+' eligible mask')
                    check(np.array_equal(success,z['successful']),context+' success mask')
                    check(np.array_equal(paired,z['paired_new']),context+' paired-new mask')
                    check(np.array_equal(z['malware_ids'],final_ids[final_y==1]),context+' final malware IDs')
                    check(np.array_equal(z['benign_ids'],final_ids[final_y==0]),context+' final benign IDs')
                    metric((z['triggered_p']<.5)[eligible],result['asr'],context+' ASR')
                    metric((z['clean_trigger_p']<.5)[eligible],result['clean_trigger_asr'],context+' clean-trigger ASR')
                    for method,m in result['methods'].items():
                        calibration=np.sort(z['calibration_'+method]); n=len(calibration)
                        tau=float(calibration[n-math.floor(n*.01)-1])
                        check(abs(tau-m['tau'])<=1e-12,context+' '+method+' calibration threshold')
                        flags=z['triggered_'+method]>tau
                        metric(z['benign_'+method]>tau,m['benign_fpr'],context+' '+method+' benign FPR')
                        metric(flags[success],m['successful_recall'],context+' '+method+' successful recall')
                        metric(flags[paired],m['paired_new_recall'],context+' '+method+' paired recall')
                        metric((z['original_malware_'+method]>tau),m['unmodified_malware_alert_rate'],context+' '+method+' original alerts')
                        metric(((z['triggered_p']<.5)&~flags)[eligible],m['post_defense_asr'],context+' '+method+' post ASR')
                        row=next(r for r in df if r['dataset']==dataset and int(r['seed'])==seed and r['kind']==kind and r['label']==label and r['method']==method)
                        check(int(row['fp'])==m['benign_fpr']['count'] and abs(float(row['recall'])-m['successful_recall']['rate'])<1e-14,context+' '+method+' summary CSV')
                        counts['method_metric_records']+=1
                counts['attempt_records']+=1
            counts['cells']+=1

    print('Hashing '+str(len(tasks))+' unique source/evidence files',flush=True)
    def run_hash(item):
        path,checks=item
        if not path.is_file():return path,None,checks
        return path,h(path),checks
    with ThreadPoolExecutor(max_workers=4) as pool:
        for path,actual,checks in pool.map(run_hash,tasks.items()):
            for expected,kind in checks:
                counts['hash_checks']+=1; counts['hash_'+kind]+=1
                if actual!=expected:errors.append(kind+' hash mismatch or missing: '+str(path))
            counts['unique_files_hashed']+=1

    return dict(status="PASS" if not errors else "FAIL", scope="Saved EMBER 09-Nov study only; no fitting/prediction; lock ordering is not external timestamp attestation", counts=dict(counts), elapsed_seconds=time.time()-start, source_roles=details, errors=errors)
