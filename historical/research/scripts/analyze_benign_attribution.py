"""Portable entry point for the preserved original benign-fixture analysis.

An intentional invocation performs the original model scoring; packaging and
saved-result analysis do not invoke it. Use a fresh output directory.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def main():
    source=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact-root',type=Path,default=source.parent)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.artifact_root.resolve()
    if a.output.exists():raise FileExistsError('Use a new output directory')
    original=source/'scripts/original/analyze_c2_attribution.py'
    record=json.loads((root/'outputs/jstis_revision_2026_11_09/c2_attribution/RESULTS.json').read_text(encoding='utf8'))
    if hashlib.sha256(original.read_bytes()).hexdigest()!=record['script_sha256']:
        raise ValueError('Original analysis source differs from saved result identity')
    sys.path.insert(0,str(source/'src'))
    spec=importlib.util.spec_from_file_location('original_benign_attribution',original)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.ROOT=root
    sys.argv=[str(original),'--output',str(a.output.resolve())]
    module.main()


if __name__=='__main__':main()
