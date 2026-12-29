"""Read-only, hash-verified research release, separate from analysis history."""
import os
import statistics
from pathlib import Path
from xsentinel.utils import read_json, sha256

STUDY_ID = 'jstis-fresh-m3-2026-11-10'


def macro_asr(profiles):
    rows = []
    keys = sorted({(p['dataset'],p['kind'],p['label']) for p in profiles})
    for dataset,kind,label in keys:
        group = [p for p in profiles if (p['dataset'],p['kind'],p['label'])==(dataset,kind,label)]
        for cohort in ('all_attempts','confirmed_only'):
            cells = [p for p in group if cohort=='all_attempts' or p['confirmed']]
            rates = [p['metrics']['asr']['rate'] for p in cells if p['metrics']['asr']['rate'] is not None]
            rows.append({'dataset':dataset,'kind':kind,'label':label,'cohort':cohort,
                'cells':len(cells),'seeds':len({p['seed'] for p in cells}),'valid_rate_cells':len(rates),
                'macro_asr':statistics.mean(rates) if rates else None,
                'asr_sample_sd':statistics.stdev(rates) if len(rates)>1 else None})
    return rows


class StudyRelease:
    def __init__(self, root=None):
        self.root = Path(root or os.getenv('XS_RESEARCH_ROOT', 'outputs/releases/jstis-m3-v1')).resolve()
        self.state = None
        if (self.root/'release.json').is_file():
            state = read_json(self.root/'release.json')
            if state.get('study_id') != STUDY_ID or state.get('status') != 'PARITY_VERIFIED':
                raise ValueError('Research release is not verified')
            for name, digest in state['files'].items():
                target = (self.root/name).resolve()
                if not target.is_relative_to(self.root) or sha256(target) != digest:
                    raise ValueError('Research release checksum mismatch: '+name)
            self.state = state

    def listing(self):
        if self.state is None:
            return []
        return [{'id': STUDY_ID, 'status': self.state['status'], 'profile_count': len(self.profiles()),
                 'scope': 'locked vector-space poisoning; no live-malware functionality claim',
                 'parity_scope': self.state['parity_scope']}]

    def profiles(self):
        return read_json(self.root/'profiles.json') if self.state else []

    def results(self):
        if self.state is None:
            raise KeyError('Study not published')
        result = read_json(self.root/'results.json')
        result['asr_macro_seed_summary'] = macro_asr(result['per_profile'])
        return result
