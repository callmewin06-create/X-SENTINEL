import os
"""Paired descriptive checks on archived classifier errors, without model fitting."""
import csv
from pathlib import Path
from statistics import mean
from audit_filter_budgets import ROOT, export


def read(name):
    source = Path(os.environ.get("AUDIT_HISTORICAL_DIR", ROOT / "historical"))/name
    with source.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def paired():
    ids = ('dataset','family','seed','rate')
    def key(row):
        return tuple(row[k] for k in ids)
    rows = read('final_paired_metrics.csv')
    alerts = [r for r in read('fixed_threshold_per_run.csv') if r['method']=='X_primary_reduced']
    by_key = {key(r):r for r in alerts}
    if len(rows)!=54 or len(by_key)!=54 or set(map(key,rows))!=set(by_key):
        raise ValueError('Unmatched historical runs')
    for r in rows:
        matched = by_key[key(r)]
        gain = (int(r['paired_new_count'])-int(r['paired_lost_count']))/int(r['n_eligible'])
        if abs(gain-float(r['paired_gain']))>1e-10:
            raise ValueError('Paired count mismatch')
        n = int(matched['n_successful'])
        if n <= 0:
            raise ValueError('No successful observations for recall')
        r['coverage'] = int(matched['detected'])/n
        r['gain'] = gain
    for ds in sorted({r['dataset'] for r in rows}):
        cells = {}
        for r in rows:
            if r['dataset']==ds:
                cells.setdefault((r['family'],r['seed']),{})[float(r['rate'])]=r
        if len(cells)!=9 or any(set(c)!= {.005,.01,.02} for c in cells.values()):
            raise ValueError('Incomplete matched design')
        for metric in ('poisoned_asr','coverage','gain'):
            delta = [100*(float(c[.02][metric])-float(c[.005][metric])) for c in cells.values()]
            yield dict(dataset=ds, outcome=metric, n=len(delta), mean_difference_pp=mean(delta),
                       positive=sum(v>0 for v in delta), negative=sum(v<0 for v in delta),
                       unchanged=sum(v==0 for v in delta))


if __name__ == '__main__':
    export('paired_rates.csv',paired())
