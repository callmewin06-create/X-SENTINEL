import os
"""Measure removal of unmodified benign records under default Isolation Forest."""
from sklearn.ensemble import IsolationForest
import sklearn
import numpy as np
from audit_filter_budgets import BASE, ROOT, SEEDS, export


def run():
    for ds in ('EMBER2018','EMBER2024'):
        folder = Path(os.environ.get("AUDIT_DATA_DIR", ROOT / "data"))/ds/'attacker'
        x = np.load(folder/'fit.X.npy',mmap_mode='r')
        benign = np.flatnonzero(np.load(folder/'fit.y.npy') == 0)
        if len(benign) != 100000:
            raise ValueError('Unexpected Fit cohort')
        for seed in SEEDS:
            with np.load(BASE/'filters'/ds/f'seed_{seed}/static/if32/selection.npz') as sel:
                cols = sel['columns']
            if cols.shape != (32,) or len(set(cols)) != 32:
                raise ValueError('Expected 32 distinct features')
            samples = x[np.ix_(benign,cols)]
            forest = IsolationForest(random_state=seed)
            flags = forest.fit_predict(samples) == -1
            yield dict(dataset=ds, seed=seed, n=len(samples), removed=int(flags.sum()),
                       fraction=float(flags.mean()), sklearn=sklearn.__version__)


if __name__ == '__main__':
    export('default_if_clean.csv',run())
