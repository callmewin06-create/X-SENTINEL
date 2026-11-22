"""Live API -> PostgreSQL -> saved history acceptance; run after migration.

Writes ten explicitly marked demo analyses, then verifies retry identity and
conflict rejection. Does not delete history or claim success without readback.
"""
import argparse
import json
import sys
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from xsentinel.detection.research_bundle import METHODS
from xsentinel.service.study import STUDY_ID
from xsentinel.utils import write_json


def verify(base):
    def request(path,payload=None,expected=200):
        body=None if payload is None else json.dumps(payload,allow_nan=False).encode()
        try:
            with urlopen(Request(base.rstrip('/')+path,data=body,headers={'Content-Type':'application/json'}),timeout=90) as r:
                code,data=r.status,json.load(r)
        except HTTPError as exc:
            code,data=exc.code,json.loads(exc.read())
        if code!=expected:
            raise RuntimeError(f'{path}: expected HTTP {expected}, got {code}: {data}')
        return data
    assert request('/ready')['ok']
    entries=[e for e in request('/v1/bundles') if e.get('study_id')==STUDY_ID]
    assert len(entries)==48
    study=request('/v1/studies/'+STUDY_ID)
    assert len(study['per_profile'])==48
    saved=[]
    for dataset in ('EMBER2018','EMBER2024'):
        entry=next(e for e in entries if e['dataset']==dataset and e['objective']=='vmc_aware')
        demo=request('/v1/bundles/'+entry['id']+'/demo?name=triggered_malware')
        for method in METHODS:
            payload={'bundle_id':entry['id'],'features':demo['features'],'method':method,
                'request_id':'acceptance-'+str(uuid.uuid4()),'demo_mode':True,
                'input_metadata':{'kind':'demo','name':'acceptance-triggered-vector','schema':entry['schema'],
                                  'extractor':'locked-evaluator-demo','extraction_ms':0}}
            result=request('/v1/analyze/vector',payload)
            assert result['saved'] and result['provenance']['study_id']==STUDY_ID
            assert result['ground_truth']['label']=='MALWARE'
            assert result['ground_truth']['scope']=='triggered_vector'
            assert request('/v1/analyze/vector',payload)==result
            assert request('/v1/analyses/'+payload['request_id'])==result
            request('/v1/analyze/vector',{**payload,'method':'TADR' if method!='TADR' else 'M3_view_mass'},409)
            request('/v1/analyze/vector',{**payload,'bundle_id':'0'*64},404)
            request('/v1/analyze/vector',{**payload,'features':[0]*2400},422)
            request('/v1/analyze/vector',{**payload,'method':'unavailable'},422)
            from xsentinel.result_pdf import result_pdf
            assert result_pdf(result).startswith(b'%PDF')
            saved.append({'request_id':result['request_id'],'bundle_id':entry['id'],'method':method,
                          'decision':result['decision'],'dataset':dataset})
    ids={r['request_id'] for r in request('/v1/analyses?limit=100')}
    assert all(r['request_id'] in ids for r in saved)
    return {'status':'LIVE_API_DB_HISTORY_VERIFIED','study_id':STUDY_ID,'demo_jobs':saved,
            'checks':['save','identical retry','history readback','conflict 409','unknown bundle 404',
                      'invalid dimension/method 422','saved-result PDF','history listing']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://localhost:8000')
    parser.add_argument('--output',type=Path,default=Path('outputs/backend_acceptance/LIVE.json'))
    args=parser.parse_args()
    report=verify(args.base)
    write_json(args.output,report)
    print(report['status'])
