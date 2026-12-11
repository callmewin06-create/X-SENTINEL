"""Static same-bytes fixture preparation. Never executes PE or claims absent parity."""
import argparse,json,sys
from pathlib import Path
import numpy as np
import lief
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import sha256,read_json,write_json
from xsentinel.data.pe import extract_pe


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output).resolve()
    base=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
    if not out.is_relative_to(base.resolve()) or out.exists():raise ValueError('Fresh study output required')
    fixture=ROOT/'output/teacher_revision_2026_11_03/M8_C2_FIXTURE_PROBE';manifest=read_json(fixture/'manifest.json')
    out.mkdir(parents=True);vectors={};rows=[]
    for v in manifest['variants']:
        f=(fixture/v['path']).resolve()
        if not f.is_relative_to(fixture.resolve()) or sha256(f)!=v['sha256']:raise ValueError('Fixture bytes changed')
        x,metadata=extract_pe(f.read_bytes());key=v['fixture']+'_'+v['variant'];vectors[key]=x
        rows.append(dict(fixture=v['fixture'],variant=v['variant'],sha256=sha256(f),dimensions=len(x),extractor=metadata))
    np.savez_compressed(out/'modern_vectors.npz',**vectors)
    write_json(out/'READINESS.json',dict(status='LEGACY_PARITY_NOT_ESTABLISHED',modern_lief=lief.__version__,
        required_runtime='Isolated actual LIEF0.9 compatible interpreter and pinned upstream EMBER source',
        observations=['Local scientific Python3.12 has LIEF0.16.6','Docker CLI cannot reach Docker Desktop Linux engine',
                      'Python launcher reports no installed interpreters','Only locally found LIEF wheel is0.16.6 cp311 manylinux'],
        resource_policy='Do not start another VM while formal training owns current RAM headroom',
        modern_vectors_sha256=sha256(out/'modern_vectors.npz'),fixture_manifest_sha256=sha256(fixture/'manifest.json'),
        code_sha256=sha256(__file__),rows=rows,pe_execution='NEVER',parity_pass=False,
        next='Run actual pinned legacy extractor on these identical SHA256 bytes in isolated runtime, then compare coordinates; modern-only vectors are not parity evidence'))
    print('MODERN_STATIC_VECTORS_SAVED_LEGACY_PARITY_PENDING',len(rows))


if __name__=='__main__':main()
