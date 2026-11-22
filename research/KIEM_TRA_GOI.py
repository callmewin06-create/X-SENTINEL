"""Verify the shipped snapshot with Python standard library only."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'PACKAGE_MANIFEST.json').read_text(encoding='utf8'))
for item in manifest['files']:
    p=(root/item['path']).resolve()
    if not p.is_relative_to(root):raise ValueError('Invalid path')
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    if p.stat().st_size!=item['bytes'] or h.hexdigest()!=item['sha256']:
        raise ValueError('Changed/missing file: '+item['path'])
print('PACKAGE_FILES_VERIFIED',len(manifest['files']))
