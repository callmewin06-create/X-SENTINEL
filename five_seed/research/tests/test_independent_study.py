import json
import lightgbm as lgb
import numpy as np
import pytest
from xsentinel.schema import get_schema,V2_PRIMARY
from xsentinel.revision.reviewer_core import CoreScorer
from xsentinel.revision.reduced_oracle import ReducedOracle,ranking,run_search
from xsentinel.revision.study_contract import require_barrier,CELLS
from xsentinel.utils import sha256


def metrics(**kw):
    return dict(eligible=1000,asr=.8,paired_gain=.5,accuracy_drop=.001,
                mean_vmc=.5,joint_reduced_evasion=.4,**kw)


def test_three_objectives_choose_different_candidates():
    a=metrics();b=metrics();c=metrics()
    a.update(asr=.95,mean_vmc=.8,joint_reduced_evasion=.2)
    b.update(asr=.75,mean_vmc=.1,joint_reduced_evasion=.3)
    c.update(asr=.8,mean_vmc=.4,joint_reduced_evasion=.7)
    rows=list(zip('abc',[a,b,c]))
    assert [min(rows,key=lambda r:ranking(r[1],arm,r[0]))[0]
            for arm in ('asr_only','vmc_aware','reduced_oracle')]==list('abc')
    c['accuracy_drop']=.005
    assert ranking(c,'reduced_oracle','c')[0]==1
    c['joint_reduced_evasion']=float('nan')
    with pytest.raises(ValueError):ranking(c,'reduced_oracle','c')


def test_deterministic_replay_has_fixed_budget_and_propagates_failures():
    cache={};calls=[]
    def evaluate(trigger,h):
        if h not in cache:calls.append(h);cache[h]=metrics()
        return cache[h]
    kw=dict(arm='reduced_oracle',seed=17,budget=16)
    cat={j:np.arange(4,dtype=np.float32) for j in range(15)}
    first=run_search(tuple((j,0) for j in range(10)),cat,evaluate,**kw)
    second=run_search(tuple((j,0) for j in range(10)),cat,evaluate,**kw)
    assert first==second and first['budget_completed']==16 and len(calls)==16
    def fail(*a):raise OSError('interrupted fit')
    with pytest.raises(OSError):run_search(((0,0),),cat,fail,**kw)
    def infeasible(*a):
        m=metrics();m['asr']=.1;return m
    assert run_search(((0,0),),cat,infeasible,**kw)['status']=='NO_VALID_ATTACK'


def test_actual_oracle_matches_canonical_scorer_and_tied_threshold():
    schema=get_schema(V2_PRIMARY);rng=np.random.default_rng(17)
    x=np.zeros((100,schema.dim),dtype=np.float32);x[:,:4]=rng.normal(size=(100,4))
    y=(x[:,0]>0).astype(int)
    model=lgb.train(dict(objective='binary',num_leaves=4,min_data_in_leaf=5,
                         num_threads=1,verbosity=-1,seed=17),lgb.Dataset(x,label=y),num_boost_round=4)
    ref=np.tile(x,(5,1));cal=np.tile(x,(20,1));search=np.tile(x,(10,1))
    oracle=ReducedOracle(ref,cal,schema);answer=oracle.query(model,search)
    canonical=CoreScorer(model,schema).fit_reference(ref);cal_scores=canonical.calibrate(cal)
    scores,p=canonical.score(search,batch=128);tau=canonical.thresholds['X_primary_reduced']
    assert answer['joint_reduced_evasion']==np.mean((p<.5)&(scores['X_primary_reduced']<=tau))
    assert answer['oracle_threshold']==tau
    assert np.count_nonzero(cal_scores['X_primary_reduced']>tau)<=20
    assert np.any(cal_scores['X_primary_reduced']==tau)
    with pytest.raises(ValueError):oracle.query(model,search[:999])
    with pytest.raises(ValueError):ReducedOracle(ref[:499],cal,schema)


def test_global_gate_rejects_partial_tampered_and_escaped_seals(tmp_path):
    with pytest.raises(PermissionError):require_barrier(tmp_path,'final')
    seal=tmp_path/'ALL_FILTERS_LOCKED.json'
    seal.write_text(json.dumps(dict(status='LOCKED',files={})))
    with pytest.raises(PermissionError):require_barrier(tmp_path,'final')
    evidence=tmp_path/'mask.npy';evidence.write_bytes(b'locked mask')
    state=dict(status='LOCKED',kind='independent-study-filters-v1',cells=CELLS,
               files={'mask.npy':sha256(evidence)})
    seal.write_text(json.dumps(state));require_barrier(tmp_path,'final')
    evidence.write_bytes(b'tampered mask')
    with pytest.raises(ValueError):require_barrier(tmp_path,'final')
    state['files']={'../escape':sha256(evidence)};seal.write_text(json.dumps(state))
    with pytest.raises(ValueError):require_barrier(tmp_path,'final')
