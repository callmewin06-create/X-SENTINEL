"""Replay frozen boundary/coverage cases on another runtime without full corpora.

Build cases on the research workstation; check cases in the deployment image.
The case pack is a transient acceptance artifact, not a training input.
"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.detection.research_bundle import ResearchDetector, METHODS
from xsentinel.service.study import StudyRelease
from xsentinel.utils import read_json,write_json


def build(release, output):
    study=StudyRelease(release); cases={};index=[]
    for profile in study.profiles():
        dataset,seed,fp=profile['dataset'],profile['seed'],profile['fingerprint']
        base=Path('data/jstis_revision_2026_11_09')/dataset/'evaluator'
        final=np.load(base/'final.X.npy',mmap_mode='r');y=np.load(base/'final.y.npy')
        groups={'calibration':np.load(base/'calibration.X.npy',mmap_mode='r'),
                'benign':final[y==0],'original_malware':final[y==1]}
        trigger=VectorTrigger(**read_json(Path('outputs/jstis_revision_2026_11_09/attacks_v2')/dataset/f'seed_{seed}'/'candidates'/fp/'result.json')['trigger'])
        detector=ResearchDetector.load(release/profile['bundle_path'])
        score_path=Path('outputs/jstis_revision_2026_11_09/followup/evaluations')/dataset/f'seed_{seed}'/fp/'scores.npz'
        with np.load(score_path) as cache:
            for group in ('calibration','benign','original_malware','triggered'):
                original=groups['original_malware'] if group=='triggered' else groups[group]
                selected=np.unique(np.r_[np.linspace(0,len(original)-1,16,dtype=int),
                    *[np.argsort(np.abs(cache[group+'_'+m]-detector.thresholds[m]),kind='stable')[:4] for m in METHODS]])
                x=original[selected]
                if group=='triggered':x=trigger.apply(x,detector.schema)
                key='case_'+str(len(index))
                cases[key+'_X']=x
                cases[key+'_scores']=np.stack([cache[group+'_'+m][selected] for m in METHODS])
                if group=='triggered':cases[key+'_p']=cache['triggered_p'][selected]
                index.append({'key':key,'bundle_path':profile['bundle_path'],'group':group,
                              'manifest_sha256':profile['bundle_sha256']})
    cases['index_json']=np.array(json.dumps(index))
    np.savez_compressed(output,**cases)
    print('PLATFORM_CASES_BUILT',len(index))


def check(release, cases_path, output):
    from xsentinel.utils import sha256
    StudyRelease(release)
    current=None;checks=0;single_checks=0
    with np.load(cases_path,allow_pickle=False) as cases:
        index=json.loads(str(cases['index_json']))
        for item in index:
            bundle=release/item['bundle_path']
            assert sha256(bundle/'bundle.json')==item['manifest_sha256']
            if current!=bundle:
                detector=ResearchDetector.load(bundle);current=bundle
            key=item['key'];x=cases[key+'_X'];expected=cases[key+'_scores']
            scores,flags,details,_=detector.predict(x)
            for i,m in enumerate(METHODS):
                assert np.allclose(scores[m],expected[i],rtol=1e-10,atol=1e-12),(item,m,'scores')
                assert np.array_equal(flags[m],expected[i]>detector.thresholds[m]),(item,m,'flags')
                checks+=len(x)
                nearest=np.argsort(np.abs(expected[i]-detector.thresholds[m]),kind='stable')[:2]
                for row in nearest:
                    one,flag,_,_=detector.predict_selected(x[row:row+1],m)
                    assert np.isclose(one[m][0],expected[i,row],rtol=1e-10,atol=1e-12),(item,m,'single score')
                    assert bool(flag[m][0])==bool(expected[i,row]>detector.thresholds[m]),(item,m,'single flag')
                    single_checks+=1
            if item['group']=='triggered':
                assert np.allclose(details['malware_probability'],cases[key+'_p'],rtol=1e-12,atol=1e-14)
    write_json(output,{'status':'PLATFORM_PARITY_VERIFIED','profiles':len({i['bundle_path'] for i in index}),
        'cases_sha256':sha256(cases_path),'batch_score_checks':checks,'single_score_checks':single_checks})
    print('PLATFORM_PARITY_VERIFIED',checks,single_checks)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('build','check'))
    parser.add_argument('--release',type=Path,default=Path('outputs/releases/jstis-m3-v1'))
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path('/tmp/platform_parity.json'))
    args=parser.parse_args()
    if args.mode=='build':build(args.release,args.cases)
    else:check(args.release,args.cases,args.output)
