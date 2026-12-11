"""Export saved per-endpoint thresholds and pointwise intervals after audit."""
import argparse,csv,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    audit_path=BASE/'audit_final_v1/AUDIT.json'
    audit=json.loads(audit_path.read_text())
    if audit['status']!='PASS':raise ValueError('Final audit PASS required')
    for name,h in audit['files'].items():
        if sha(audit_path.parent/name)!=h:raise ValueError('Canonical audit export changed')
    if a.output.exists():raise ValueError('Fresh output required')
    rows=[]
    for path in sorted((BASE/'evaluations').rglob('RESULTS.json')):
        r=json.loads(path.read_text());e=r['identity']['endpoint']
        for name,h in r['files'].items():
            target=(path.parent/name).resolve()
            if not target.is_relative_to(path.parent.resolve()) or sha(target)!=h:raise ValueError('Score result changed')
        for detector,metrics in r['methods'].items():
            row=dict(dataset=e['dataset'],seed=e['seed'],label=e['label'],filter=r['identity']['method'],detector=detector,threshold=metrics['threshold'])
            for key in ('benign_fpr','successful_recall','paired_new_recall','post_defense_asr','unmodified_malware_alert_rate'):
                value=metrics[key];interval=value['pointwise_cp95']
                for suffix in ('count','n','rate'):row[key+'_'+suffix]=value[suffix]
                row[key+'_cp95_low']=interval[0] if interval else None
                row[key+'_cp95_high']=interval[1] if interval else None
            rows.append(row)
    keys=[tuple(r[k] for k in ('dataset','seed','label','filter','detector')) for r in rows]
    if len(set(keys))!=len(rows) or len(rows)!=audit['metric_rows']:raise ValueError('Export coverage mismatch')
    a.output.mkdir(parents=True)
    with (a.output/'per_seed_details.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (a.output/'EXPORT.json').write_text(json.dumps(dict(status='POST_AUDIT_EXPORT',audit_sha256=sha(audit_path),rows=len(rows),csv_sha256=sha(a.output/'per_seed_details.csv'),exporter_sha256=sha(Path(__file__))),indent=2),encoding='utf8')


if __name__=='__main__':main()
