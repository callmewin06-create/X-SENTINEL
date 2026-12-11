"""Toy numerical plumbing only: no real study held-outs are opened."""
import importlib.util
from pathlib import Path
import json
import numpy as np
import lightgbm as lgb
import pytest
from xsentinel.schema import get_schema,V2_PRIMARY
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.baselines.raw_feature_outlier import RawFeatureOutlier


def module(name):
    path=Path(__file__).resolve().parents[1]/'scripts'/name
    spec=importlib.util.spec_from_file_location(name[:-3],path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_saved_scores_reproduce_threshold_metrics_and_reject_tampered_cache(tmp_path,monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    e=module('evaluate_independent_study.py');auditor=module('audit_independent_results.py')
    monkeypatch.setattr(e,'BASE',tmp_path)
    receipt=tmp_path/'data/EMBER2018/final/COMPLETE.json';receipt.parent.mkdir(parents=True);receipt.write_text('{}')
    oracle_receipt=tmp_path/'data/EMBER2018/oracle/COMPLETE.json';oracle_receipt.parent.mkdir(parents=True);oracle_receipt.write_text('{}')
    schema=get_schema(V2_PRIMARY);rng=np.random.default_rng(17)
    x=np.zeros((100,schema.dim),np.float32);x[:,:4]=rng.normal(size=(100,4));y=(x[:,0]>0).astype(int)
    model=lgb.train(dict(objective='binary',num_leaves=4,min_data_in_leaf=5,num_threads=1,verbosity=-1),lgb.Dataset(x,label=y),4)
    modelpath=tmp_path/'model.txt';modelpath.write_text(model.model_to_string(),encoding='utf8')
    class Behavioral:
        def predict(self,x,**kwargs):return np.full(len(x),.2)
        def model_to_string(self):return 'toy-behavioral'
    ref=np.tile(x,(5,1));cal=np.tile(x,(20,1));raw=RawFeatureOutlier('knn',top_k=32).fit(ref)
    row=dict(cell='EMBER2018/seed_17',dataset='EMBER2018',seed=17,label='static',fingerprint='toy')
    trigger=VectorTrigger('supplementary_noquota','vector_stress',schema.version,schema.fingerprint,(1,),(0.,))
    args=(row,'unfiltered',modelpath,trigger,model,Behavioral(),schema,ref,cal,dict(X=x,y=y,ids=np.arange(100)),raw,tmp_path/'scores','toy-protocol')
    e.evaluate(*args);dest=tmp_path/'scores/EMBER2018/seed_17/static/unfiltered'
    result=json.loads((dest/'RESULTS.json').read_text())
    verifier=module('verify_independent_package.py')
    verifier.scores(dest/'RESULTS.json')
    changed=json.loads(json.dumps(result))
    changed['methods']['X_primary_reduced']['threshold']+=1
    (dest/'RESULTS.json').write_text(json.dumps(changed))
    with pytest.raises(ValueError,match='threshold mismatch'):verifier.scores(dest/'RESULTS.json')
    (dest/'RESULTS.json').write_text(json.dumps(result))
    with np.load(dest/'scores.npz') as s:
        eligible=s['clean_original_p']>=.5;success=eligible&(s['triggered_p']<.5)
        auditor.check_rate(result['asr'],(s['triggered_p']<.5)[eligible])
        for m,v in result['methods'].items():
            ordered=np.sort(s['calibration_'+m]);tau=ordered[len(ordered)-int(.01*len(ordered))-1]
            assert tau==v['threshold']
            auditor.check_rate(v['benign_fpr'],s['benign_'+m]>tau)
            auditor.check_rate(v['successful_recall'],(s['trigger_'+m]>tau)[success])
    e.evaluate(*args)
    reused=list(args);reused[1]='ac_shap';e.evaluate(*reused)
    reused_dest=dest.parent/'ac_shap'
    assert (reused_dest/'REUSED_FROM.json').exists()
    assert json.loads((reused_dest/'RESULTS.json').read_text())['identity']['method']=='ac_shap'
    assert (reused_dest/'scores.npz').read_bytes()==(dest/'scores.npz').read_bytes()
    (dest/'scores.npz').write_bytes(b'tampered')
    with pytest.raises(ValueError):e.evaluate(*args)
