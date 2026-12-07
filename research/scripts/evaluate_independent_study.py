"""One fixed Final evaluation after complete masks/models. No selection on Final."""
import argparse,gc,hashlib,shutil,subprocess,sys,time
from pathlib import Path
import lightgbm as lgb
import numpy as np
ROOT=Path(__file__).resolve().parents[2];SOURCE=ROOT/'research';sys.path.insert(0,str(SOURCE/'src'))
from xsentinel.utils import read_json,sha256
from xsentinel.schema import get_schema
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.experiment import performance_from_predictions
from xsentinel.revision.reviewer_core import CoreScorer
from xsentinel.baselines.raw_feature_outlier import RawFeatureOutlier
from xsentinel.detection.calibration import threshold
from xsentinel.revision.study_contract import require_barrier
from xsentinel.revision.independent_pipeline import filter_coverage,verify_files,save,lock,counted,digest
from xsentinel.revision.independent_filters import METHODS as FILTERS
from prepare_independent_study import materialize

BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
METHODS=('M3_view_mass','M4_shap_behavioral_conflict','X_primary_reduced','TADR','raw_knn_top32','X_primary_full')


def load(p):return lgb.Booster(model_str=p.read_text(encoding='utf8'))


def evaluate(row,method,modelpath,trigger,clean,behavioral,schema,ref,cal,final,raw,out,protocol):
    dest=out/row['cell']/row['label']/method;dest.mkdir(parents=True,exist_ok=True)
    identity=dict(protocol=protocol,endpoint=row,method=method,model_sha256=sha256(modelpath),
                  final_receipt=sha256(BASE/'data'/row['dataset']/'final/COMPLETE.json'))
    lock(dest/'score.lock.json',identity)
    if (dest/'RESULTS.json').exists():
        old=read_json(dest/'RESULTS.json');verify_files(dest,old['files']);return
    semantic=dict(protocol=protocol,model=identity['model_sha256'],final=identity['final_receipt'],
        oracle=sha256(BASE/'data'/row['dataset']/'oracle/COMPLETE.json'),schema=schema.fingerprint,
        trigger=[list(pair) for pair in zip(trigger.indices,trigger.values)],
        clean=hashlib.sha256(clean.model_to_string().encode('utf8')).hexdigest(),
        behavioral=hashlib.sha256(behavioral.model_to_string().encode('utf8')).hexdigest())
    cache=BASE/'evaluation_cache'/(digest(semantic)+'.json')
    if cache.exists():
        cached=read_json(cache)
        if cached['semantic']!=semantic:raise ValueError('Score-cache identity mismatch')
        source=(BASE/cached['result_directory']).resolve()
        if not source.is_relative_to(BASE.resolve()):raise ValueError('Score-cache path escape')
        previous=read_json(source/'RESULTS.json');verify_files(source,previous['files'])
        shutil.copyfile(source/'scores.npz',dest/'scores.npz')
        save(dest/'REUSED_FROM.json',dict(source=cached['result_directory'],semantic=semantic,source_results_sha256=sha256(source/'RESULTS.json')))
        previous['identity']=identity
        previous['files']={name:sha256(dest/name) for name in ('scores.npz','score.lock.json','REUSED_FROM.json')}
        save(dest/'RESULTS.json',previous)
        print('FINAL_SCORE_EXACT_REUSE',row['cell'],row['label'],method,flush=True);return
    model=load(modelpath);scorer=CoreScorer(model,schema,behavioral=behavioral).fit_reference(ref)
    calibration=scorer.calibrate(cal);calibration['raw_knn_top32']=raw.score(cal)
    tau={m:threshold(calibration[m],.01) for m in METHODS}
    y=final['y'];xb=np.asarray(final['X'][y==0]);xm=np.asarray(final['X'][y==1]);xt=trigger.apply(xm,schema)
    pools={};pred={}
    for label,x in [('benign',xb),('malware',xm),('trigger',xt)]:
        pools[label],pred[label]=scorer.score(x,batch=128);pools[label]['raw_knn_top32']=raw.score(x)
    cp=clean.predict(xm,num_threads=4);ct=clean.predict(xt,num_threads=4);eligible=cp>=.5
    success=eligible&(pred['trigger']<.5);paired=success&(ct>=.5)
    data=dict(malware_ids=final['ids'][y==1],benign_ids=final['ids'][y==0],eligible=eligible,successful=success,
              paired_new=paired,clean_original_p=cp,clean_trigger_p=ct,triggered_p=pred['trigger'],
              benign_p=pred['benign'],original_malware_p=pred['malware'])
    for m in METHODS:
        data['calibration_'+m]=calibration[m]
        for label in pools:data[label+'_'+m]=pools[label][m]
    np.savez_compressed(dest/'scores.npz',**data)
    metrics={m:dict(threshold=float(tau[m]),benign_fpr=counted(pools['benign'][m]>tau[m]),
        successful_recall=counted((pools['trigger'][m]>tau[m])[success]),
        paired_new_recall=counted((pools['trigger'][m]>tau[m])[paired]),
        post_defense_asr=counted(((pred['trigger']<.5)&(pools['trigger'][m]<=tau[m]))[eligible]),
        unmodified_malware_alert_rate=counted(pools['malware'][m]>tau[m])) for m in METHODS}
    utility=performance_from_predictions(np.r_[pred['benign'],pred['malware']],np.r_[np.zeros(len(xb)),np.ones(len(xm))],.5)
    save(dest/'RESULTS.json',dict(identity=identity,asr=counted((pred['trigger']<.5)[eligible]),
        clean_trigger_asr=counted((ct<.5)[eligible]),paired_new=counted(paired[eligible]),
        utility=utility,methods=metrics,files={'scores.npz':sha256(dest/'scores.npz'),'score.lock.json':sha256(dest/'score.lock.json')}))
    save(cache,dict(semantic=semantic,result_directory=str(dest.relative_to(BASE))))
    print('FINAL_SCORED',row['cell'],row['label'],method,flush=True);del scorer,model;gc.collect()


def main():
    p=argparse.ArgumentParser();p.add_argument('--wait',action='store_true');a=p.parse_args()
    files=[Path(__file__),SOURCE/'scripts/audit_independent_results.py',SOURCE/'src/xsentinel/revision/independent_pipeline.py',SOURCE/'src/xsentinel/revision/reviewer_core.py',
           SOURCE/'src/xsentinel/baselines/raw_feature_outlier.py',SOURCE/'src/xsentinel/revision/calibration_v2.py',SOURCE/'scripts/prepare_independent_study.py']
    launched={str(f.relative_to(ROOT)):sha256(f) for f in files}
    while not (BASE/'ALL_FILTERS_LOCKED.json').exists():
        if not a.wait:raise PermissionError('Filters not yet sealed')
        save(BASE/'EVALUATION_STATUS.json',dict(status='WAITING_FOR_FILTERS',final_opened=False));time.sleep(30)
    require_barrier(BASE,'final');registry=read_json(BASE/'ENDPOINTS.json');filter_coverage(BASE,registry)
    for name,h in launched.items():
        if sha256(ROOT/name)!=h:raise ValueError('Evaluation source changed while waiting; restart before Final')
    protocol=dict(methods=METHODS,filter_seal_sha256=sha256(BASE/'ALL_FILTERS_LOCKED.json'),
        code=launched,classifier_threshold=.5,alert='score > tau',
        calibration='fixed original .01 empirical target; Ref/Cal adaptively reused, not independent certification',
        masks='clean-original eligible, successful-eligible, paired-new; common-success paired contrasts',
        aggregation='per-model count/n+pointwise CP95; five-seed macro mean/sample SD; repeated source IDs remain',batch=128)
    pd=lock(BASE/'EVALUATION_PROTOCOL.json',protocol)
    for ds in ('EMBER2018','EMBER2024'):
        materialize(ds,'final');source=BASE/'data'/ds
        receipt=read_json(source/'final/COMPLETE.json');verify_files(source/'final',receipt['files'])
        oracle_receipt=read_json(source/'oracle/COMPLETE.json');verify_files(source/'oracle',oracle_receipt['files'])
        schema=get_schema(oracle_receipt['schema']);ref=np.load(source/'oracle/reference.X.npy',mmap_mode='r');cal=np.load(source/'oracle/calibration.X.npy',mmap_mode='r')
        final={k:np.load(source/'final'/('final.'+k+'.npy'),mmap_mode='r') for k in ('X','y','ids')}
        raw=RawFeatureOutlier('knn',top_k=32).fit(ref)
        for row in registry:
            if row['dataset']!=ds:continue
            if row['fingerprint'] is None:
                save(BASE/'evaluations'/row['cell']/row['label']/'NO_VALID_ATTACK.json',dict(endpoint=row,status='NO_VALID_ATTACK'));continue
            cell=BASE/'attacks'/row['cell'];candidate=cell/'candidates'/row['fingerprint']
            trigger=VectorTrigger(**read_json(candidate/'result.json')['trigger']);clean=load(cell/'clean.txt');behavioral=load(cell/'behavioral.txt')
            variants=[('unfiltered',candidate/'poisoned.txt')]
            if row['label'] in ('static','reduced_oracle'):
                variants.extend((m,BASE/'filters'/row['cell']/row['label']/m/'model.txt') for m in FILTERS)
            for method,path in variants:evaluate(row,method,path,trigger,clean,behavioral,schema,ref,cal,final,raw,BASE/'evaluations',pd)
            del clean,behavioral;gc.collect()
    save(BASE/'EVALUATION_STATUS.json',dict(status='SCORED_PENDING_INDEPENDENT_AUDIT',final_opened=True))
    subprocess.run([sys.executable,str(SOURCE/'scripts/audit_independent_results.py'),'--output',str(BASE/'audit_final_v1')],cwd=ROOT,check=True)
    save(BASE/'EVALUATION_STATUS.json',dict(status='AUDITED_PENDING_PAPER_AND_RELEASE',final_opened=True))


if __name__=='__main__':
    try:main()
    except Exception as e:
        save(BASE/'EVALUATION_STATUS.json',dict(status='INCOMPLETE_INFRASTRUCTURE',error=repr(e)));raise
