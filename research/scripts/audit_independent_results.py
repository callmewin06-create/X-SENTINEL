"""Recompute metrics from saved score arrays, independently of the scorer runner."""
import argparse,csv,json,sys
from pathlib import Path
import numpy as np
from scipy.stats import beta
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import read_json,sha256
from xsentinel.revision.independent_pipeline import verify_files,filter_coverage,save
from xsentinel.revision.study_contract import require_barrier
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'


def check_rate(saved,flags):
    a=np.asarray(flags,dtype=bool);n=len(a);k=int(a.sum())
    assert saved['n']==n and saved['count']==k
    assert saved['rate']==(k/n if n else None)
    expected=None if not n else [0. if k==0 else float(beta.ppf(.025,k,n-k+1)),1. if k==n else float(beta.ppf(.975,k+1,n-k))]
    if expected is None:assert saved['pointwise_cp95'] is None
    else:np.testing.assert_allclose(saved['pointwise_cp95'],expected,atol=1e-12,rtol=0)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output).resolve()
    if not out.is_relative_to(BASE.resolve()) or out.exists():raise ValueError('Fresh audit output under study root required')
    require_barrier(BASE,'confirmation');require_barrier(BASE,'final');registry=read_json(BASE/'ENDPOINTS.json');filter_coverage(BASE,registry)
    for endpoint in registry:
        if endpoint['label'] not in ('static','reduced_oracle') or endpoint['fingerprint'] is None:continue
        ids=np.load(ROOT/'data/jstis_revision_2026_11_09'/endpoint['dataset']/'attacker/fit.ids.npy',mmap_mode='r')
        poisons=np.load(BASE/'attacks'/endpoint['cell']/'poison_source_ids.npy')
        from xsentinel.revision.independent_filters import METHODS as CONFIGS
        for method in CONFIGS:
            dest=BASE/'filters'/endpoint['cell']/endpoint['label']/method;r=read_json(dest/'RESULT.json')
            keep=np.load(dest/'keep.npy');removed=np.load(dest/'removed_ids.npy')
            np.testing.assert_array_equal(np.sort(ids[~keep]),np.sort(removed))
            assert r['removed_count']==len(removed) and r['poison_removed']==int(np.isin(removed,poisons).sum())
            assert r['unpoisoned_removed']==len(removed)-r['poison_removed']
            assert r['model_sha256']==sha256(dest/'model.txt')
    protocol=read_json(BASE/'EVALUATION_PROTOCOL.json')
    for name,h in protocol['code'].items():assert sha256(ROOT/name)==h,'Evaluation source drift'
    rows=[];results={}
    confirmation={(r['endpoint']['cell'],r['endpoint']['label']):r.get('screen') for r in read_json(BASE/'CONFIRMATION_SCREENS.json')}
    for endpoint in registry:
        folder=BASE/'evaluations'/endpoint['cell']/endpoint['label']
        if endpoint['fingerprint'] is None:
            assert read_json(folder/'NO_VALID_ATTACK.json')['status']=='NO_VALID_ATTACK';continue
        methods=['unfiltered']
        if endpoint['label'] in ('static','reduced_oracle'):
            from xsentinel.revision.independent_filters import METHODS
            methods.extend(METHODS)
        for method in methods:
            dest=folder/method;r=read_json(dest/'RESULTS.json');verify_files(dest,r['files'])
            expected_model=(BASE/'attacks'/endpoint['cell']/'candidates'/endpoint['fingerprint']/'poisoned.txt') if method=='unfiltered' else (BASE/'filters'/endpoint['cell']/endpoint['label']/method/'model.txt')
            assert r['identity']['endpoint']==endpoint and r['identity']['model_sha256']==sha256(expected_model)
            final_source=BASE/'data'/endpoint['dataset']/'final'
            verify_files(final_source,read_json(final_source/'COMPLETE.json')['files'])
            final_ids=np.load(final_source/'final.ids.npy',mmap_mode='r');final_y=np.load(final_source/'final.y.npy',mmap_mode='r')
            with np.load(dest/'scores.npz',allow_pickle=False) as s:
                np.testing.assert_array_equal(s['malware_ids'],final_ids[final_y==1]);np.testing.assert_array_equal(s['benign_ids'],final_ids[final_y==0])
                eligible=s['clean_original_p']>=.5;success=eligible&(s['triggered_p']<.5);paired=success&(s['clean_trigger_p']>=.5)
                for key,expected in [('eligible',eligible),('successful',success),('paired_new',paired)]:np.testing.assert_array_equal(s[key],expected)
                check_rate(r['asr'],(s['triggered_p']<.5)[eligible]);check_rate(r['clean_trigger_asr'],(s['clean_trigger_p']<.5)[eligible])
                bp=s['benign_p']>=.5;mp=s['original_malware_p']>=.5
                accuracy=float(np.mean(np.r_[~bp,mp]));assert r['utility']['accuracy']==accuracy
                for metric,flags in [('tpr',mp),('fpr',bp)]:
                    q=r['utility'][metric];assert q['count']==int(flags.sum()) and q['n']==len(flags) and q['rate']==float(flags.mean())
                filter_record=None if method=='unfiltered' else read_json(BASE/'filters'/endpoint['cell']/endpoint['label']/method/'RESULT.json')
                for name,m in r['methods'].items():
                    cal=np.sort(s['calibration_'+name]);tau=float(cal[len(cal)-int(len(cal)*.01)-1]);assert m['threshold']==tau
                    flags=s['trigger_'+name]>tau
                    check_rate(m['benign_fpr'],s['benign_'+name]>tau);check_rate(m['successful_recall'],flags[success]);check_rate(m['paired_new_recall'],flags[paired])
                    check_rate(m['post_defense_asr'],((s['triggered_p']<.5)&~flags)[eligible])
                    row=dict(dataset=endpoint['dataset'],seed=endpoint['seed'],label=endpoint['label'],filter=method,detector=name,
                             confirmation_pass=bool(confirmation[endpoint['cell'],endpoint['label']]['strong_and_stealth']),
                             asr=r['asr']['rate'],recall=m['successful_recall']['rate'],fpr=m['benign_fpr']['rate'],
                             post_asr=m['post_defense_asr']['rate'],tp=m['successful_recall']['count'],success_n=m['successful_recall']['n'],
                             fp=m['benign_fpr']['count'],benign_n=m['benign_fpr']['n'],
                             accuracy=accuracy,classifier_tpr=float(mp.mean()),classifier_fpr=float(bp.mean()),
                             classifier_tp=int(mp.sum()),classifier_malware_n=len(mp),classifier_fp=int(bp.sum()),classifier_benign_n=len(bp),
                             removed_count=filter_record['removed_count'] if filter_record else 0,
                             poison_removed=filter_record['poison_removed'] if filter_record else 0,
                             unpoisoned_removed=filter_record['unpoisoned_removed'] if filter_record else 0)
                    rows.append(row)
                results[endpoint['cell'],endpoint['label'],method]=dict(success=success.copy(),
                    scores={m:s['trigger_'+m].copy() for m in r['methods']},thresholds={m:v['threshold'] for m,v in r['methods'].items()})
    common=[]
    for cell in dict.fromkeys(e['cell'] for e in registry):
        for left,right in [('asr_only','vmc_aware'),('asr_only','reduced_oracle'),('vmc_aware','reduced_oracle')]:
            a=results.get((cell,left,'unfiltered'));b=results.get((cell,right,'unfiltered'))
            if a is None or b is None:continue
            mask=a['success']&b['success']
            for m in a['scores']:
                common.append(dict(cell=cell,left=left,right=right,method=m,n=int(mask.sum()),
                    left_tp=int(np.sum((a['scores'][m]>a['thresholds'][m])[mask])),right_tp=int(np.sum((b['scores'][m]>b['thresholds'][m])[mask]))))
    summaries=[]
    for key in sorted(set((r['dataset'],r['label'],r['filter'],r['detector']) for r in rows)):
        group=[r for r in rows if (r['dataset'],r['label'],r['filter'],r['detector'])==key]
        entry=dict(zip(('dataset','label','filter','detector'),key));entry['completed_seeds']=len(group)
        entry['confirmation_pass_seeds']=sum(r['confirmation_pass'] for r in group)
        entry['aggregation_scope']='all Search-selected logical endpoints; Confirmation failures retained'
        for metric in ('asr','recall','fpr','post_asr','accuracy','classifier_tpr','classifier_fpr','removed_count','poison_removed','unpoisoned_removed'):
            values=[r[metric] for r in group if r[metric] is not None]
            entry[metric+'_mean']=float(np.mean(values)) if values else None
            entry[metric+'_sample_sd']=float(np.std(values,ddof=1)) if len(values)>1 else None
            entry[metric+'_defined_seeds']=len(values)
        summaries.append(entry)
    out.mkdir(parents=True)
    for name,data in [('per_seed.csv',rows),('summary.csv',summaries),('common_success.csv',common)]:
        if data:
            with (out/name).open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    save(out/'AUDIT.json',dict(status='PASS',metric_rows=len(rows),logical_endpoints=len(registry),
        no_valid=sum(r['fingerprint'] is None for r in registry),scope='Saved score consistency; no independent execution attestation',
        code_sha256=sha256(__file__),files={p.name:sha256(p) for p in out.iterdir() if p.is_file()}))
    print('AUDIT_PASS',out)


if __name__=='__main__':main()
