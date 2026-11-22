"""The integrated UI keeps research evidence and V3 demo decisions distinct."""
import json
from pathlib import Path


def test_gateway_keeps_api_namespaces_and_auth_header():
    root=Path(__file__).resolve().parents[2]
    conf=(root/'infrastructure/nginx/integrated.conf').read_text()
    assert 'location /research/' in conf
    assert 'proxy_pass http://backend:8000/' in conf
    assert 'proxy_pass http://platform-api:8000' in conf
    assert 'proxy_set_header Authorization $http_authorization' in conf


def test_portal_switches_to_v3_without_relabeling_research(monkeypatch):
    import pytest
    pytest.importorskip('xsentinel',reason='Run portal UI test in the pinned research environment')
    import httpx
    import xsentinel.service.client as client
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[2]
    monkeypatch.setenv('XS_API_BASE_URL','http://gateway/research')
    monkeypatch.setenv('XS_PLATFORM_API_BASE_URL','http://gateway')
    monkeypatch.setenv('XS_PLATFORM_PAGE',str(root/'frontend/platform.py'))
    state=json.loads(next((root/'research/outputs/releases/jstis-m3-v1/bundles').glob('*/bundle.json')).read_text(encoding='utf8'))
    entry={'id':'a'*64,'dataset':'EMBER2018','family':'feature_restricted/min_population',
        'seed':17,'rate':.02,'variant':'multi_method','study_id':'jstis-fresh-m3-2026-11-10',
        'domain':'feature_restricted','kind':'static','objective':'static_selector','confirmed':True,
        **{k:state[k] for k in ('schema','method_version','thresholds','hashes')},'demos':['reference_benign']}
    def api(base,path,payload=None):
        assert base=='http://gateway/research'
        assert path=='/v1/bundles'
        return [entry]
    monkeypatch.setattr(client,'api_request',api)
    seen=[]
    def get(url,**kwargs):
        seen.append(url)
        return httpx.Response(200,json={'demo_mode':True,'status':'ready'})
    monkeypatch.setattr(httpx,'get',get)
    app=AppTest.from_file(str(root/'frontend/app.py')).run(timeout=60)
    assert not app.exception and not app.error
    app.radio(key='page').set_value('Platform V3').run(timeout=60)
    assert not app.exception and not app.error
    assert 'http://gateway/health' in seen
    assert any('integration placeholders' in w.value for w in app.warning)
    assert not app.metric
    app.radio(key='page').set_value('Phân tích').run(timeout=60)
    assert not app.exception and not app.error
