"""One-worker, gated Confirmation + training sanitization. Never reads Final."""
import argparse,gc,msvcrt,shutil,sys,time
from pathlib import Path
import lightgbm as lgb
import numpy as np
from sklearn.ensemble import IsolationForest
from scipy import sparse

ROOT=Path(__file__).resolve().parents[2];SOURCE=ROOT/'research';sys.path.insert(0,str(SOURCE/'src'))
from xsentinel.utils import read_json,sha256
from xsentinel.schema import get_schema
from xsentinel.experiment import train
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.attacks.screen import screen_primary
from xsentinel.baselines.scores import contributions
from xsentinel.revision.independent_filters import METHODS,RECIPE,fixed_removal,leaf_csr,spectral_removal,activation_removal
from xsentinel.revision.independent_pipeline import endpoints,filter_coverage,save,lock,verify_files,digest
from materialize_jstis_attacker import resource_memory
from run_independent_attacks import process_memory
from prepare_independent_study import materialize

BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
RULES=dict(min_eligible=1000,min_asr=.5,min_paired_gain=.2,strict_max_accuracy_drop=.005)


def load(path):return lgb.Booster(model_str=path.read_text(encoding='utf8'))


def gate(scratch_bytes):
    if resource_memory()['available']<2*1024**3:raise OSError('Insufficient free RAM; resume unchanged')
    if shutil.disk_usage(BASE).free<10*1024**3+int(scratch_bytes*1.25):raise OSError('Disk reserve gate')


def run_endpoint(row,protocol):
    endpoint_started=time.perf_counter();profiles=[]
    directory=BASE/'filters'/row['cell']/row['label'];directory.mkdir(parents=True,exist_ok=True)
    if row['fingerprint'] is None:
        for method in METHODS:save(directory/method/'RESULT.json',dict(endpoint=row,method=method,status='N_A_NO_VALID_ATTACK'))
        return
    ds=row['dataset'];seed=row['seed'];cell=BASE/'attacks'/row['cell'];candidate=cell/'candidates'/row['fingerprint']
    source=ROOT/'data/jstis_revision_2026_11_09'/ds/'attacker'
    receipt=read_json(source/'COMPLETE.json');verify_files(source,receipt['array_sha256'])
    schema=get_schema(receipt['lock']['schema']);cfg=read_json(SOURCE/'configs/primary_execution.json')
    x=np.load(source/'fit.X.npy',mmap_mode='r');y=np.load(source/'fit.y.npy',mmap_mode='r');ids=np.load(source/'fit.ids.npy',mmap_mode='r')
    benign=np.flatnonzero(y==0)
    if len(x)!=200000 or len(benign)!=100000:raise ValueError('No reduced fit budget')
    reconstruction=np.random.default_rng(seed).choice(benign,4000,replace=False)
    if not np.array_equal(ids[reconstruction],np.load(cell/'poison_source_ids.npy')):raise ValueError('Poison reconstruction mismatch')
    original=load(candidate/'poisoned.txt');artifact=read_json(candidate/'result.json');trigger=VectorTrigger(**artifact['trigger'])
    identity=dict(protocol=protocol,endpoint=row,attacker_receipt=sha256(source/'COMPLETE.json'),
                  source_model=sha256(candidate/'poisoned.txt'),poison_ids=sha256(cell/'poison_source_ids.npy'))
    lock(directory/'endpoint.lock.json',identity)
    if all((directory/m/'RESULT.json').exists() for m in METHODS):
        for m in METHODS:verify_files(directory/m,read_json(directory/m/'RESULT.json')['files'])
        return
    gate(x.nbytes*3)
    scratch=directory/'scratch';scratch.mkdir(exist_ok=True)
    xp=np.lib.format.open_memmap(scratch/'poisoned.npy',mode='w+',dtype='float32',shape=x.shape)
    for j in range(0,len(x),128):xp[j:j+128]=x[j:j+128]
    xp[np.ix_(reconstruction,trigger.indices)]=trigger.values;xp.flush()
    poison_data_hash=sha256(scratch/'poisoned.npy')
    # Ground truth is confined to reconstruction/evaluation, not selection APIs.
    ref=np.load(BASE/'data'/ds/'oracle/reference.X.npy',mmap_mode='r')
    importance=np.abs(contributions(original,ref,schema=schema)).mean(axis=0)
    columns=np.lexsort((np.arange(schema.dim),-importance))[:32]
    selected={};details={}
    selected['random']=np.random.default_rng(seed+1000003).choice(len(benign),5000,replace=False)
    xb=np.asarray(xp[np.ix_(benign,columns)])
    forest=IsolationForest(**RECIPE['if_parameters'],random_state=seed).fit(xb)
    scores=-forest.score_samples(xb);selected['if32']=fixed_removal(scores,ids[benign])
    details['if32']=dict(columns=columns,anomaly_scores=scores);del forest,xb;gc.collect()
    for representation in ('shap','leaf'):
        phase_started=time.perf_counter()
        gate(x.nbytes*2+len(benign)*schema.dim*8)
        if representation=='shap':
            path=scratch/'shap.npy';embedding=np.lib.format.open_memmap(path,mode='w+',dtype='float64',shape=(len(benign),schema.dim))
            for j in range(0,len(benign),128):embedding[j:j+128]=contributions(original,xp[benign[j:j+128]],schema=schema)
            embedding.flush();embedding_hash=sha256(path)
        else:
            counts=[t['num_leaves'] for t in original.dump_model()['tree_info']]
            path=scratch/'leaves.npy';leaves=np.lib.format.open_memmap(path,mode='w+',dtype='int32',shape=(len(benign),len(counts)))
            for j in range(0,len(benign),128):leaves[j:j+128]=original.predict(xp[benign[j:j+128]],pred_leaf=True,num_threads=4)
            leaves.flush();embedding_hash=sha256(path);embedding=leaf_csr(leaves,counts)
        for prefix,function in (('spectral',spectral_removal),('ac',activation_removal)):
            method=prefix+'_'+representation
            selected[method],details[method]=function(embedding,ids[benign],seed)
            details[method]['embedding_hash']=np.asarray(embedding_hash)
        del embedding
        if representation=='leaf':del leaves
        gc.collect();path.unlink()
        profiles.append(dict(representation=representation,elapsed_seconds=time.perf_counter()-phase_started,
                             process_memory=process_memory(),system_memory=resource_memory()))
    for method in METHODS:
        dest=directory/method;dest.mkdir(exist_ok=True);removed=benign[selected[method]]
        if (dest/'RESULT.json').exists():verify_files(dest,read_json(dest/'RESULT.json')['files']);continue
        keep=np.ones(len(y),dtype=bool);keep[removed]=False
        np.save(dest/'removed_ids.npy',ids[removed]);np.save(dest/'keep.npy',keep)
        np.savez_compressed(dest/'selection.npz',**details.get(method,{}))
        # Mask lock precedes all poison recovery accounting and training.
        data_key=dict(identity=identity,poisoned_data_sha256=poison_data_hash,
                      mask_sha256=sha256(dest/'keep.npy'),recipe=RECIPE,method=method)
        lock(dest/'mask.lock.json',data_key)
        started=time.perf_counter()
        if len(removed):
            gate(x.nbytes*2)
            retained_path=scratch/'retained.npy';retained=np.lib.format.open_memmap(retained_path,mode='w+',dtype='float32',shape=(int(keep.sum()),schema.dim))
            retained_ids=np.flatnonzero(keep)
            for j in range(0,len(retained_ids),128):retained[j:j+128]=xp[retained_ids[j:j+128]]
            retained.flush();lock(dest/'training_data.lock.json',dict(data_key=data_key,retained_sha256=sha256(retained_path)))
            model=train(retained,y[keep],dest/'model.txt',cfg,seed,schema=schema)
            del retained,model;gc.collect();retained_path.unlink();status='RETRAINED'
        else:
            shutil.copyfile(candidate/'poisoned.txt',dest/'model.txt');status='NO_REMOVAL_REUSED'
        recovered=int(np.isin(removed,reconstruction).sum())
        files={p.name:sha256(p) for p in dest.iterdir() if p.is_file() and p.name!='RESULT.json'}
        save(dest/'RESULT.json',dict(endpoint=row,method=method,status=status,removed_count=len(removed),
             poison_total=len(reconstruction),poison_removed=recovered,unpoisoned_removed=len(removed)-recovered,
             retrain_and_persist_seconds=time.perf_counter()-started,files=files,model_sha256=sha256(dest/'model.txt'),
             process_memory=process_memory(),system_memory=resource_memory()))
        print('FILTER_COMPLETE',row['cell'],row['label'],method,status,flush=True)
    del xp,original;gc.collect();(scratch/'poisoned.npy').unlink()
    save(directory/'RESOURCE_PROFILE.json',dict(endpoint=row,embedding_profiles=profiles,
        total_elapsed_seconds=time.perf_counter()-endpoint_started,process_memory=process_memory()))


def main():
    p=argparse.ArgumentParser();p.add_argument('--wait',action='store_true');a=p.parse_args()
    codefiles=[Path(__file__),SOURCE/'src/xsentinel/revision/independent_filters.py',SOURCE/'src/xsentinel/revision/independent_pipeline.py',SOURCE/'src/xsentinel/revision/windows_threadpools.py',SOURCE/'scripts/prepare_independent_study.py']
    launched={str(f.relative_to(ROOT)):sha256(f) for f in codefiles}
    BASE.mkdir(parents=True,exist_ok=True)
    with (BASE/'downstream.worker.lock').open('a+b') as worker:
        worker.seek(0);worker.write(b'1');worker.flush();worker.seek(0);msvcrt.locking(worker.fileno(),msvcrt.LK_NBLCK,1)
        while not (BASE/'ALL_ATTACKS_LOCKED.json').exists():
            if not a.wait:raise PermissionError('Global attacks not yet locked')
            save(BASE/'FILTER_STATUS.json',dict(status='WAITING_FOR_ALL_ATTACKS',final_opened=False));time.sleep(30)
        for name,h in launched.items():
            if sha256(ROOT/name)!=h:raise ValueError('Downstream source changed while waiting; restart unchanged protocol')
        upstream=read_json(BASE/'FORMAL_REGISTRY.json')['code']
        for name,h in upstream.items():
            if sha256(SOURCE/name)!=h:raise ValueError('Registered upstream source changed')
        registry=endpoints(BASE);lock(BASE/'ENDPOINTS.json',registry)
        protocol=dict(recipe=RECIPE,methods=METHODS,code=launched,upstream_code=upstream,
                      endpoints_sha256=sha256(BASE/'ENDPOINTS.json'),attacks_seal=sha256(BASE/'ALL_ATTACKS_LOCKED.json'))
        protocol_digest=lock(BASE/'FILTER_PROTOCOL.json',protocol)
        for ds in ('EMBER2018','EMBER2024'):materialize(ds,'confirmation')
        screens=[]
        for row in registry:
            if row['fingerprint'] is None:screens.append(dict(endpoint=row,status='NO_VALID_ATTACK'));continue
            cell=BASE/'attacks'/row['cell'];source=BASE/'data'/row['dataset']/'confirmation';schema=get_schema(read_json(BASE/'data'/row['dataset']/'oracle/COMPLETE.json')['schema'])
            x=np.load(source/'confirmation.X.npy',mmap_mode='r');y=np.load(source/'confirmation.y.npy')
            candidate=cell/'candidates'/row['fingerprint'];clean=load(cell/'clean.txt');model=load(candidate/'poisoned.txt')
            trigger=VectorTrigger(**read_json(candidate/'result.json')['trigger']);xt=trigger.apply(x[y==1],schema)
            s=screen_primary(clean.predict(x,num_threads=4),model.predict(x,num_threads=4),clean.predict(xt,num_threads=4),model.predict(xt,num_threads=4),y,RULES)
            screens.append(dict(endpoint=row,screen=s,no_reselection=True));del clean,model,xt;gc.collect()
        lock(BASE/'CONFIRMATION_SCREENS.json',screens)
        for row in registry:
            if row['label'] not in ('static','reduced_oracle'):continue
            save(BASE/'FILTER_STATUS.json',dict(status='RUNNING_FILTERS',endpoint=row,final_opened=False))
            run_endpoint(row,protocol_digest)
        filter_coverage(BASE,registry)
        files={str(p.relative_to(BASE)):sha256(p) for p in (BASE/'filters').rglob('*') if p.is_file()}
        for name in ('ENDPOINTS.json','FILTER_PROTOCOL.json','CONFIRMATION_SCREENS.json'):files[name]=sha256(BASE/name)
        save(BASE/'ALL_FILTERS_LOCKED.json',dict(status='LOCKED',kind='independent-study-filters-v1',cells=list(dict.fromkeys(r['cell'] for r in registry)),files=files))
        save(BASE/'FILTER_STATUS.json',dict(status='FILTERS_LOCKED_FINAL_NOT_OPENED'))


if __name__=='__main__':
    try:main()
    except Exception as e:
        save(BASE/'FILTER_STATUS.json',dict(status='INCOMPLETE_INFRASTRUCTURE',error=repr(e),final_opened=False));raise
