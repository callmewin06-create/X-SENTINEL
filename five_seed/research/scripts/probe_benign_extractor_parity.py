"""Static same-bytes fixture preparation. Never executes PE or claims absent parity."""
import argparse,json,sys
import importlib.metadata
import importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import sha256,read_json,write_json

FIXTURE_ROOT=ROOT.parent/'historical/output/teacher_revision_2026_11_03/M8_C2_FIXTURE_PROBE'


def build_parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    p.add_argument('--artifact-root',type=Path,default=ROOT,
                   help='Artifact root containing the permitted study output namespace')
    p.add_argument('--fixture-root',type=Path,default=FIXTURE_ROOT,
                   help='Directory containing the bundled benign-fixture manifest')
    p.add_argument('--preflight-only',action='store_true',
                   help='Check paths, fixture hashes and dependency availability without importing the PE adapter or extracting vectors')
    return p


def preflight(fixture,manifest):
    rows=[]
    for v in manifest['variants']:
        f=(fixture/v['path']).resolve()
        if not f.is_relative_to(fixture.resolve()) or sha256(f)!=v['sha256']:raise ValueError('Fixture bytes changed')
        rows.append(dict(fixture=v['fixture'],variant=v['variant'],sha256=v['sha256']))
    dependencies={}
    for module,distribution in (('numpy','numpy'),('lief','lief'),('sklearn','scikit-learn')):
        available=importlib.util.find_spec(module) is not None
        try:version=importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:version=None
        dependencies[module]=dict(available=available,version=version)
    source=ROOT/'research/src/xsentinel'
    for relative in ('data/pe.py','data/vectorizer.py','data/limits.py','schema.py','ember_upstream.py'):
        if not (source/relative).is_file():raise FileNotFoundError(source/relative)
    return dict(status='PREFLIGHT_ONLY',fixture_root=str(fixture),
                fixture_manifest_sha256=sha256(fixture/'manifest.json'),variants_checked=len(rows),
                dependencies=dependencies,missing_dependencies=[k for k,v in dependencies.items() if not v['available']],
                pe_adapter_imported=False,pe_parsing='NOT_RUN',runtime_compatibility_verified=False)


def main(argv=None):
    p=build_parser();a=p.parse_args(argv);out=Path(a.output).resolve()
    base=a.artifact_root.resolve()/'outputs/jstis_self_service_2026_11_26/independent_completion'
    if not out.is_relative_to(base.resolve()) or out.exists():raise ValueError('Fresh study output required')
    fixture=a.fixture_root.resolve();manifest=read_json(fixture/'manifest.json')
    if a.preflight_only:
        result=preflight(fixture,manifest);print(json.dumps(result,indent=2))
        if result['missing_dependencies']:raise SystemExit(1)
        return
    import numpy as np
    import lief
    from xsentinel.data.pe import extract_pe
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
