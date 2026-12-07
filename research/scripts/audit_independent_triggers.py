"""Static necessary-constraint audit of the new locked logical endpoints."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import read_json,sha256,write_json
from xsentinel.revision.trigger_invariants import audit_inventory


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    base=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion';out=Path(a.output).resolve()
    if not out.is_relative_to(base.resolve()) or out.exists():raise ValueError('Fresh study output required')
    seal=read_json(base/'ALL_ATTACKS_LOCKED.json');registry=read_json(base/'ENDPOINTS.json');rows=[];inputs={}
    if seal['status']!='LOCKED' or len(registry)!=40:raise ValueError('Incomplete endpoint registry')
    protocol=read_json(base/'FILTER_PROTOCOL.json')
    if sha256(base/'ENDPOINTS.json')!=protocol['endpoints_sha256']:raise ValueError('Endpoint registry changed')
    for row in registry:
        if row['fingerprint'] is None:continue
        path=base/'attacks'/row['cell']/'candidates'/row['fingerprint']/'result.json';name=str(path.relative_to(base))
        h=sha256(path)
        if h!=seal['files'][name]:raise ValueError('Candidate source changed')
        inputs[name]=h;rows.append(dict(group=row['label'],dataset=row['dataset'],endpoint=row['cell']+'/'+row['label'],trigger=read_json(path)['trigger']))
    report=audit_inventory(rows);report.update(code_sha256=sha256(__file__),rules_code_sha256=sha256(ROOT/'research/src/xsentinel/revision/trigger_invariants.py'),
        source_hashes=inputs,endpoint_registry_sha256=sha256(base/'ENDPOINTS.json'),
        no_valid_endpoints=sum(r['fingerprint'] is None for r in registry),
        meaning='Audit execution PASS is not binary feasibility; an unflagged trigger is not certified functional')
    out.mkdir(parents=True);write_json(out/'REPORT.json',report)
    print(json.dumps({k:report[k] for k in ('status','endpoint_count','unique_spec_count','endpoint_status_counts','unique_status_counts')}))


if __name__=='__main__':main()
