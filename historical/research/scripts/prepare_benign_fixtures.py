"""Portable entry point for the original allowlisted benign-fixture producer.

Invoking this producer deliberately rebuilds fixture edits; no PE is executed.
It is not needed to inspect the distributed fixtures or their saved test logs.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile


def main():
    source=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact-root',type=Path,default=source.parent)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.artifact_root.resolve()
    if a.output.exists():raise FileExistsError('Use a new output directory')
    package=root/'output/teacher_revision_2026_11_03/M8_C2_FIXTURE_PROBE'
    original=package/'prepare_c2_fixture_probe.py'
    manifest=json.loads((package/'manifest.json').read_text(encoding='utf8'))
    if hashlib.sha256(original.read_bytes()).hexdigest()!=manifest['producer_sha256']:
        raise ValueError('Original fixture producer identity changed')
    sys.path.insert(0,str(source/'src'))
    spec=importlib.util.spec_from_file_location('original_fixture_producer',original)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.ROOT=root
    with tempfile.TemporaryDirectory(prefix='benign-fixture-inputs-') as temp:
        inputs=Path(temp)
        shutil.copy2(package/'binaries/native_original.exe',inputs/'native_original.exe')
        shutil.copy2(package/'binaries/managed_original.exe',inputs/'ReviewedBenignFixture.exe')
        sys.argv=[str(original),'--fixtures',str(inputs),'--output',str(a.output.resolve())]
        module.main()


if __name__=='__main__':main()
