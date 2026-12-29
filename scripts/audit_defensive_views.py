import os
"""Recompute benign attribution diagnostics from frozen static models only."""
import hashlib
import json
from pathlib import Path
import sys

import lightgbm as lgb
import numpy as np

ROOT = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / 'src'))
from xsentinel.baselines.scores import contributions
from xsentinel.detection.components import primary_components
from xsentinel.detection.coordinate_tail import CoordinateTail, dominant_view
from xsentinel.schema import get_schema, V2_PRIMARY, V3_PRIMARY

BASE = Path(os.environ.get("AUDIT_BASE_DIR", ROOT / "outputs"))
OUT = Path(os.environ.get("AUDIT_OUT_DIR", ROOT / "evidence"))


def audit(row):
    ds, cell = row['dataset'], row['cell']
    schema = get_schema({'EMBER2018': V2_PRIMARY, 'EMBER2024': V3_PRIMARY}[ds])
    model_path = BASE/'attacks'/cell/'candidates'/row['fingerprint']/'poisoned.txt'
    digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    lock = json.loads((BASE/'filters'/cell/'static/if32/mask.lock.json').read_text())
    if digest != lock['identity']['source_model']:
        raise ValueError('Model hash mismatch')
    model = lgb.Booster(model_str=model_path.read_text())
    def load(role, field):
        folder = 'final' if role == 'final' else 'oracle'
        return np.load(BASE/'data'/ds/folder/f'{role}.{field}.npy', mmap_mode='r')
    test = np.flatnonzero(load('final','y') == 0)
    ids = load('final','ids')[test]
    chosen = test[np.argsort(ids)[:1000]]
    roles = [load(k,'ids') for k in ('reference','calibration')] + [ids]
    if list(map(len, roles)) != [500,2000,10000] or len(np.unique(np.concatenate(roles))) != 12500:
        raise ValueError('Unexpected role sizes or ID overlap')
    def explain(x):
        return contributions(model, x, schema=schema)
    score = CoordinateTail(explain(load('reference','X')))
    cal = score.score(explain(load('calibration','X')))
    phi = explain(load('final','X')[chosen])
    _, shares, _ = primary_components(phi, np.zeros(len(phi)), schema, methods=set())
    winner = dominant_view(shares)
    with np.load(BASE/'evaluations'/cell/'static/unfiltered/scores.npz') as old:
        by_id = dict(zip(old['benign_ids'], old['benign_M3_view_mass']))
        np.testing.assert_allclose(np.max(list(shares.values()),axis=0),
                                   [by_id[k] for k in load('final','ids')[chosen]],atol=1e-8)
    tau = np.sort(cal)[1979]
    return dict(dataset=ds,seed=row['seed'],model_sha256=digest,n=len(phi),
                winners={k:int(sum(winner==k)) for k in [*shares,'tie','none']},
                mean_mass={k:float(v.mean()) for k,v in shares.items()},
                calibration_fp=int(sum(cal>tau)),fp=int(sum(score.score(phi)>tau)))


if __name__ == '__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    for row in json.loads((BASE/'ENDPOINTS.json').read_text()):
        if row['label'] != 'static':
            continue
        result = audit(row)
        dest = OUT / ("views_%s_%s.json" % (row['dataset'],row['seed']))
        dest.write_text(json.dumps(result,indent=2))
        print(dest.name,result['winners'],result['fp'], flush=True)
