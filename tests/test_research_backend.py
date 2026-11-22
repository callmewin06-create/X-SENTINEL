"""Deployment contract: locked scores, capabilities, labels and API-only UI."""
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
import pytest
from fastapi.testclient import TestClient
from xsentinel.detection.research_bundle import ResearchDetector, METHODS
from xsentinel.service.api import create_app
from xsentinel.service.registry import BundleRegistry
from xsentinel.service.scoring import score_input
from xsentinel.service.study import StudyRelease, STUDY_ID
from xsentinel.demo_provenance import demo_ground_truth
from xsentinel.dashboard_catalog import api_catalog

RELEASE = Path('outputs/releases/jstis-m3-v1')


@pytest.fixture(scope='module')
def exported_bundle():
    manifests = sorted(RELEASE.glob('bundles/*/bundle.json'))
    if not manifests:
        pytest.skip('Locked research export not installed')
    return manifests[0].parent


def test_research_selected_suite_and_serialization_parity(exported_bundle):
    detector = ResearchDetector.load(exported_bundle)
    with np.load(exported_bundle/'demos.npz') as demos:
        x = np.concatenate([demos[k] for k in demos.files])
    scores, flags, _, _ = detector.predict(x)
    assert set(detector.views)=={'behavioral'}
    assert set(scores)==set(METHODS)
    for method in METHODS:
        selected, selected_flags, _, _ = detector.predict_selected(x, method)
        assert np.array_equal(selected[method], scores[method])
        assert np.array_equal(selected_flags[method], flags[method])
        result = score_input(detector,x[:1],method,scope='selected')
        assert result['scores'][0]['Score']==pytest.approx(scores[method][0],abs=1e-12,rel=1e-10)
        assert result['backdoor_alert']==bool(flags[method][0])
        json.dumps(result,allow_nan=False)
    # Reduced/raw must not request the auxiliary model.
    class Forbidden:
        def predict(self,*args,**kwargs):
            raise AssertionError('Behavioral model unexpectedly used')
    detector.views={'behavioral':Forbidden()}
    for method in METHODS:
        if method!='X_primary_full':
            detector.predict_selected(x[:1],method)


def test_research_loader_and_demo_labels_fail_closed(exported_bundle,tmp_path):
    copied=tmp_path/'bundle';shutil.copytree(exported_bundle,copied)
    state=json.loads((copied/'bundle.json').read_text())
    detector=ResearchDetector.load(copied)
    x=detector.reference[:1]
    assert demo_ground_truth(state,x,True)['label']=='BENIGN'
    assert demo_ground_truth(state,x,False) is None
    assert demo_ground_truth(state,x+1,True) is None
    with (copied/'main.txt').open('a') as f:f.write('\nchanged')
    with pytest.raises(ValueError,match='checksum'):
        ResearchDetector.load(copied)


def test_unpublished_study_stays_unavailable(tmp_path):
    study=StudyRelease(tmp_path)
    assert study.listing()==[] and study.profiles()==[]
    with pytest.raises(KeyError):study.results()
    (tmp_path/'release.json').write_text(json.dumps({'study_id':STUDY_ID,'status':'BUILDING'}))
    with pytest.raises(ValueError,match='not verified'):StudyRelease(tmp_path)


def test_history_keeps_unconfirmed_and_old_optional_fields():
    from xsentinel.storage.history import history_value
    assert history_value({'confirmed':False},{'experiment':{'confirmed':True}},'confirmed') is False
    assert history_value({}, {'experiment':{'seed':17}},'seed')==17
    assert history_value({}, {},'study_id') is None


def test_asr_macro_is_seed_mean_and_retains_unconfirmed():
    from xsentinel.service.study import macro_asr
    profiles=[{'dataset':'EMBER2018','kind':'static','label':'test','seed':seed,
        'confirmed':confirmed,'metrics':{'asr':{'rate':rate,'count':count,'n':n}}}
        for seed,confirmed,rate,count,n in ((17,True,1.,1,1),(29,False,0.,0,1000))]
    rows=macro_asr(profiles)
    assert rows[0]['macro_asr']==.5 and rows[0]['cells']==2
    assert rows[1]['macro_asr']==1. and rows[1]['cells']==1
    assert rows[1]['asr_sample_sd'] is None


def test_published_release_and_api_contract():
    if not (RELEASE/'release.json').exists():pytest.skip('Release parity still pending')
    registry=BundleRegistry()
    profiles=registry.study.profiles()
    assert len(profiles)==48 and sum(p['confirmed'] for p in profiles)==40
    entries=[e for e in registry.listing() if e.get('study_id')]
    assert len(entries)==48
    for dataset in ('EMBER2018','EMBER2024'):
        assert len(api_catalog(entries,dataset,STUDY_ID))==24
    with TestClient(create_app(engine=object(),registry=registry)) as client:
        assert client.get('/v1/studies').json()[0]['profile_count']==48
        result=client.get('/v1/studies/'+STUDY_ID).json()
        assert len(result['per_profile'])==48
        assert client.get('/v1/studies/unknown').status_code==404
        entry=entries[0]
        demo=client.get('/v1/bundles/'+entry['id']+'/demo').json()
        assert len(demo['features']) in (2381,2568)
        assert client.get('/v1/bundles/'+entry['id']+'/demo?name=../../x').status_code==404
    # Legacy identities retain precisely their original definition.
    for entry in registry.entries.values():
        if not entry.get('study_id'):
            assert entry['id']==hashlib.sha256(entry['relative_path'].encode()+b'\0'+(entry['path']/'bundle.json').read_bytes()).hexdigest()


def test_api_dashboard_has_no_local_model_dependency(monkeypatch,exported_bundle):
    import xsentinel.service.client as client
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('XS_API_BASE_URL','http://api.invalid')
    state=json.loads((exported_bundle/'bundle.json').read_text())
    detector=ResearchDetector.load(exported_bundle)
    entry={'id':'a'*64,'dataset':state['dataset'],'family':'test/api-only','seed':17,'rate':.02,
        'variant':'reduced','study_id':STUDY_ID,'domain':'vector_stress','kind':'adaptive','objective':'vmc_aware',
        'confirmed':False,**{k:state[k] for k in ('schema','method_version','thresholds','hashes')},
        'demos':['reference_benign']}
    calls=[]
    def request(base,path,payload=None):
        calls.append(path)
        if path=='/v1/bundles':return [entry]
        if path=='/v1/studies':return [{'id':STUDY_ID}]
        if path=='/v1/studies/'+STUDY_ID:
            return {'limitations':[], 'per_profile':[], 'macro_seed_summary':[
                {'cohort':'all_attempts','dataset':'EMBER2018','kind':'adaptive','label':'vmc_aware',
                 'method':'X_primary_reduced','seeds':3,'macro_recall':0.,'recall_sample_sd':0.,
                 'macro_fpr':.01,'macro_post_defense_asr':.98}]}
        if '/demo' in path:return {'schema':state['schema'],'features':detector.reference[0].tolist()}
        if path=='/v1/analyze/vector':
            return {**score_input(detector,[payload['features']],payload['method'],scope='selected'),
                'saved':True,'request_id':payload['request_id'],'input_metadata':payload['input_metadata']}
        raise AssertionError(path)
    monkeypatch.setattr(client,'api_request',request)
    def forbidden(*args,**kwargs):raise AssertionError('Local primary loader used in API mode')
    monkeypatch.setattr('xsentinel.detection.detector.Detector.load',forbidden)
    app=AppTest.from_file('dashboard/app.py').run(timeout=60)
    if state['dataset']!='EMBER2018':app.selectbox(key='dataset').set_value(state['dataset']).run(timeout=60)
    app.radio(key='mode_Phân tích').set_value('Dùng mẫu demo').run(timeout=60)
    app.button(key='analyze').click().run(timeout=60)
    assert not app.exception and not app.error
    assert '/v1/analyze/vector' in calls
    app.radio(key='page').set_value('Nghiên cứu').run(timeout=60)
    assert not app.exception and not app.error
