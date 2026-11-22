"""Only catalogued primary bundles can be requested through the API."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import threading
from xsentinel.dashboard_catalog import primary_catalog
from xsentinel.detection.detector import Detector
from xsentinel.detection.research_bundle import ResearchDetector
from xsentinel.service.study import StudyRelease
from xsentinel.utils import read_json, sha256


class BundleRegistry:
    def __init__(self, root='outputs/primary', research_root=None):
        self.root = Path(root).resolve()
        self.study = StudyRelease(research_root)
        self.entries = {}
        for dataset in ('EMBER2018','EMBER2024'):
            for (family,seed,rate),variants in primary_catalog(dataset,self.root).items():
                for variant,path in variants.items():
                    path = Path(path).resolve()
                    relative = path.relative_to(self.root).as_posix()
                    manifest = (path/'bundle.json').read_bytes()
                    identity = hashlib.sha256(relative.encode()+b'\0'+manifest).hexdigest()
                    state = json.loads(manifest)
                    self.entries[identity] = {'id':identity,'dataset':dataset,'family':family,
                        'seed':seed,'rate':rate,'variant':variant,'relative_path':relative,
                        'path':path,'state':state}
        for profile in self.study.profiles():
            path = (self.study.root/profile['bundle_path']).resolve()
            if not path.is_relative_to(self.study.root) or sha256(path/'bundle.json') != profile['bundle_sha256']:
                raise ValueError('Research catalog manifest mismatch')
            manifest = (path/'bundle.json').read_bytes()
            identity = hashlib.sha256(profile['bundle_path'].encode()+b'\0'+manifest).hexdigest()
            state = read_json(path/'bundle.json')
            self.entries[identity] = {'id':identity, 'dataset':profile['dataset'],
                'family':profile['label'], 'seed':profile['seed'], 'rate':profile['poison_rate'],
                'variant':'multi_method', 'relative_path':profile['bundle_path'], 'path':path, 'state':state,
                **{k:profile[k] for k in ('study_id','profile_id','kind','domain','selector','objective','confirmed','fingerprint')}}

    def listing(self):
        return [{**{k:v for k,v in e.items() if k not in ('path','state')},
                 'schema':e['state']['schema'], 'method_version':e['state']['method_version'],
                 'thresholds':e['state']['thresholds'], 'hashes':e['state']['hashes'],
                 'bundle_format':e['state'].get('bundle_format','primary-v2'),
                 'provenance':e['state'].get('provenance'),
                 'demos':list(e['state'].get('demos',{})) or ['reference_benign']}
                for e in self.entries.values()]

    def demo(self, identity, name='reference_benign'):
        import numpy as np
        entry = self.entry(identity)
        detector, lock = self.loaded(identity)
        with lock:
            if entry.get('study_id'):
                if name not in entry['state']['demos']:
                    raise KeyError('Unknown demo')
                with np.load(entry['path']/'demos.npz',allow_pickle=False) as a:
                    x = a[name].copy()
            else:
                if name != 'reference_benign':
                    raise KeyError('Unknown demo')
                x = detector.reference[:1].copy()
        return {'schema':detector.schema.version,'features':x[0].tolist(),'name':name}

    def entry(self, identity):
        if identity not in self.entries:
            raise KeyError('Unknown bundle')
        return self.entries[identity]

    @lru_cache(maxsize=4)
    def loaded(self, identity):
        entry = self.entry(identity)
        # Windows LightGBM's native file loader cannot open an absolute Unicode
        # workspace path. Relative ASCII bundle paths preserve the same bytes.
        load_path=Path(os.path.relpath(entry['path'])) if os.name=='nt' else entry['path']
        loader = ResearchDetector if entry.get('study_id') else Detector
        detector = loader.load(load_path,expected_dataset=entry['dataset'])
        if detector.protocol!='xsentinel-primary-v2' or detector.enable_m5:
            raise ValueError('API requires primary protocol with M5 disabled')
        return detector,threading.Lock()
