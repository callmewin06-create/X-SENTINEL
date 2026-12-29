import os
"""Replay archived defensive rankings. No retraining or classifier claims."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / 'src'))
from xsentinel.revision.independent_filters import (
    activation_removal, fixed_removal, leaf_csr, spectral_removal,
)

BASE = Path(os.environ.get("AUDIT_BASE_DIR", ROOT / "outputs"))
OUT = Path(os.environ.get("AUDIT_OUT_DIR", ROOT / "evidence"))
SEEDS = (17, 29, 43, 59, 71)


def replay():
    for ds in ('EMBER2018', 'EMBER2024'):
        raw = Path(os.environ.get("AUDIT_DATA_DIR", ROOT / "data"))/ds/'attacker'
        ids = np.load(raw/'fit.ids.npy')[np.load(raw/'fit.y.npy') == 0]
        if len(ids) != 100000:
            raise ValueError('Unexpected benign pool')
        for seed in SEEDS:
            cell = ds + '/seed_' + str(seed)
            annotated = np.load(BASE/'attacks'/cell/'poison_source_ids.npy')
            if len(annotated) != 4000 or not np.isin(annotated, ids).all():
                raise ValueError('Invalid recovery denominator')
            for case in ('static','reduced_oracle'):
                for name in ('random','if32','spectral_shap','spectral_leaf'):
                    path = BASE/'filters'/cell/case/name
                    if name == 'random':
                        # Independent random draws at each budget, same seed convention.
                        order = None
                    else:
                        with np.load(path/'selection.npz') as data:
                            scores = data['anomaly_scores' if name == 'if32' else 'scores']
                        order = fixed_removal(scores, ids, .20)
                    for budget in (1,2,5,10,15,20):
                        count = len(ids)*budget//100
                        index = (np.random.default_rng(seed+1000003).choice(len(ids),count,replace=False)
                                 if order is None else order[:count])
                        selected = ids[index]
                        if budget == 5 and not np.array_equal(
                                np.sort(selected), np.sort(np.load(path/'removed_ids.npy'))):
                            raise ValueError('Archived mask mismatch at 5%')
                        hits = len(np.intersect1d(selected, annotated))
                        yield dict(dataset=ds, seed=seed, case=case, method=name,
                                   budget_pct=budget, removed=count, recovered=hits,
                                   clean_removed=count-hits, recovery=hits/4000,
                                   clean_loss=(count-hits)/96000)


def controls(seed):
    """Known minority in artificial dense and sparse matrices, not PE files."""
    rng = np.random.default_rng(seed)
    ids = np.arange(1000)
    dense = rng.normal(0,.1,(1000,24))
    dense[:40] += 3
    leaves = rng.integers(0,3,(1000,24))
    leaves[:40] = 3
    for kind, matrix in [('dense',dense),('leaf',leaf_csr(leaves,[4]*24))]:
        for method, fn in [('spectral',spectral_removal),('ac',activation_removal)]:
            idx, info = fn(matrix, ids, seed)
            yield dict(seed=seed, representation=kind, method=method,
                       minority_found=int(sum(idx<40)), other_removed=int(sum(idx>=40)),
                       status=info['status'])


def export(name, rows):
    rows = list(rows)
    with (OUT/name).open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(name,len(rows))


if __name__ == '__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    export('controls.csv',(r for seed in SEEDS for r in controls(seed)))
    export('budgets.csv', replay())
