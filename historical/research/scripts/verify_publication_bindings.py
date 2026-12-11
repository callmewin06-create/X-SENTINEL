"""Verify declared original-to-publication receipt bindings without model execution.

A PUBLICATION_DERIVATIVE_MATCH is distinct from matching original bytes. Original
private metadata is not distributed and cannot be reconstructed from its hash.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path,PurePosixPath,PureWindowsPath


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def local(root,name):
    if not isinstance(name,str) or not name or '\\' in name:raise ValueError('Expected portable relative path')
    p=PurePosixPath(name)
    if p.is_absolute() or PureWindowsPath(name).drive or '..' in p.parts:raise ValueError('Path escapes artifact')
    target=(root/name).resolve()
    if not target.is_relative_to(root):raise ValueError('Path escapes artifact')
    return target


def value_at(value,pointer):
    for key in pointer.lstrip('/').split('/'):
        value=value[int(key)] if isinstance(value,list) else value[key.replace('~1','/').replace('~0','~')]
    return value


def scientific_digest(value,pointers):
    value=copy.deepcopy(value)
    for pointer in pointers:
        parts=pointer.lstrip('/').split('/');parent=value
        for key in parts[:-1]:parent=parent[int(key)] if isinstance(parent,list) else parent[key]
        key=int(parts[-1]) if isinstance(parent,list) else parts[-1]
        parent[key]='<PRIVATE_PATH_REDACTED>'
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def allowed_pointers(path):
    if path=='historical/output/teacher_revision_2026_11_03/M8_C2_TARGET_AUDIT_MANIFEST.json':
        return ['/attack_record']+[f'/pairs/{i}/{k}' for i in range(8) for k in ('original_path','edited_path')]
    if path in [f'historical/outputs/primary/{ds}/protocol_v2/run.lock.json' for ds in ('EMBER2018','EMBER2024')]:return ['/roles_directory']
    raise ValueError('Unknown path-redaction target')


def verify(root):
    root=root.resolve(strict=True)
    registry=json.loads(local(root,'PUBLICATION_PROVENANCE.json').read_text(encoding='utf8'))
    changes={c['path']:c for c in registry['changes']}
    if len(changes)!=len(registry['changes']):raise ValueError('Duplicate publication derivative')
    for path,entry in changes.items():
        if sha(local(root,path))!=entry['published_sha256']:raise ValueError('Published derivative bytes changed: '+path)
    records=[];seen=set()
    for binding in registry['original_bindings']:
        receipt=local(root,binding['receipt_path'])
        expected=value_at(json.loads(receipt.read_text(encoding='utf8')),binding['receipt_json_pointer'])
        if expected!=binding['original_sha256']:raise ValueError('Original receipt identity changed')
        path=binding['published_target_path'];target=local(root,path);actual=sha(target)
        if path in seen:raise ValueError('Duplicate original binding')
        seen.add(path)
        if actual==expected:
            status='DIRECT_ORIGINAL_HASH_MATCH'
        else:
            entry=changes.get(path)
            if not entry or binding['original_target_path']!=path or entry['original_sha256']!=expected or actual!=entry['published_sha256'] or actual!=binding['published_sha256']:
                raise ValueError('Unverified original-to-publication mapping')
            pointers=allowed_pointers(path)
            if entry.get('changed_json_pointers')!=pointers or entry.get('path_base')!='publication_root':raise ValueError('Unexpected derivative scope')
            value=json.loads(target.read_text(encoding='utf8'))
            for pointer in pointers:
                p=value_at(value,pointer)
                # Role inputs may be explicitly external; all values must still be relative and confined.
                local(root,p)
            if scientific_digest(value,pointers)!=entry['scientific_content_sha256']:raise ValueError('Scientific content differs from publication declaration')
            status='PUBLICATION_DERIVATIVE_MATCH'
        records.append(dict(receipt=binding['receipt_path'],target=path,status=status))
    if len(records)!=3:raise ValueError('Incomplete original binding coverage')
    return dict(scope='Public derivative/receipt consistency only; not independent proof of original private bytes, timestamps, execution or resume compatibility',declared_derivatives_checked=len(changes),bindings=records,model_execution=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact-root',type=Path,default=Path(__file__).resolve().parents[3])
    a=p.parse_args();print(json.dumps(verify(a.artifact_root),indent=2))


if __name__=='__main__':main()
