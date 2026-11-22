"""Populate an optional Linux/Python 3.11 wheel cache from pip's resolved log.

Downloads use official PyPI metadata and verify each published SHA256. No
environment/package is modified by this helper; wheel binaries stay Git-ignored.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import urlopen
from packaging.utils import parse_wheel_filename

root=Path(__file__).resolve().parents[1]
cache=root/'infrastructure/wheels';cache.mkdir(exist_ok=True)
log=(root/'outputs/V3_WHEEL_DOWNLOAD.log').read_text(encoding='utf8',errors='replace')
names=re.findall(r'([A-Za-z0-9_.]+-[0-9][A-Za-z0-9_.+!\-]*\.whl)',log)
selected={str(parse_wheel_filename(name)[0]):name for name in names}
selected['setuptools']='setuptools-75.8.0-py3-none-any.whl'
selected['wheel']='wheel-0.45.1-py3-none-any.whl'
if 'uvloop' not in selected:
    # pip's cross-platform resolver still evaluates environment markers on its
    # host; Windows omits uvicorn's Linux-only uvloop dependency.
    with urlopen('https://pypi.org/pypi/uvloop/json',timeout=30) as response:
        uvloop=json.load(response)
    selected['uvloop']=next(r['filename'] for r in uvloop['urls']
        if 'cp311-cp311' in r['filename'] and 'manylinux' in r['filename'] and 'x86_64' in r['filename'])

def download(name):
    dist,version,_,_=parse_wheel_filename(name)
    with urlopen(f'https://pypi.org/pypi/{dist}/{version}/json',timeout=30) as response:
        record=next(r for r in json.load(response)['urls'] if r['filename']==name)
    url=record['url']
    if urlparse(url).scheme!='https' or urlparse(url).hostname!='files.pythonhosted.org':
        raise ValueError('Unexpected package host')
    target=cache/name
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==record['digests']['sha256']:
        return name
    temporary=target.with_suffix('.part')
    h=hashlib.sha256()
    with urlopen(url,timeout=180) as response,temporary.open('wb') as output:
        while block:=response.read(1024*1024):
            h.update(block);output.write(block)
    if h.hexdigest()!=record['digests']['sha256']:raise ValueError('Wheel checksum mismatch')
    temporary.replace(target)
    print('CACHED',name,flush=True)
    return name

if __name__=='__main__':
    if len(selected)<50:raise ValueError('Pip resolution log incomplete')
    with ThreadPoolExecutor(max_workers=8) as pool:
        completed=list(pool.map(download,selected.values()))
    (cache/'SHA256SUMS.txt').write_text('\n'.join(hashlib.sha256((cache/name).read_bytes()).hexdigest()+'  '+name for name in sorted(completed))+'\n',encoding='ascii')
    print('WHEEL_CACHE_VERIFIED',len(completed),flush=True)
