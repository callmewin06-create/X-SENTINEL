"""Metadata-only new allocation and gated materialization; no Final access by default."""
import argparse
from collections import defaultdict
import json
import hashlib
from pathlib import Path
import sqlite3
import sys
import zipfile
import numpy as np

SOURCE=Path(__file__).resolve().parents[1]
ROOT=SOURCE.parent
sys.path.insert(0,str(SOURCE/'src'))
from xsentinel.utils import sha256,read_json,write_json
from xsentinel.schema import get_schema,V2_PRIMARY,V3_PRIMARY
from xsentinel.revision.study_contract import require_barrier

EXECUTED_SOURCE=Path(__file__).read_bytes()
EXECUTED_SOURCE_SHA256=hashlib.sha256(EXECUTED_SOURCE).hexdigest()

BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
SIZES={'confirmation':10000,'reference':500,'calibration':2000,'final':20000}


def allocate():
    dest=BASE/'metadata';dest.mkdir(parents=True,exist_ok=True)
    if (dest/'COMPLETE.json').exists():
        r=read_json(dest/'COMPLETE.json')
        for name,h in r['files'].items():
            if sha256(dest/name)!=h:raise ValueError('Metadata changed')
        return
    path=dest/'steward.sqlite'
    if path.exists():raise FileExistsError('Interrupted allocation must be inspected; do not overwrite')
    db=sqlite3.connect(path,uri=True)
    old=ROOT/'outputs/jstis_revision_2026_11_09/fresh_metadata_v2/steward.sqlite'
    db.execute('attach database ? as history',('file:'+old.resolve().as_posix()+'?mode=ro',))
    db.execute('create table excluded(id text primary key)')
    db.execute('insert into excluded select id from history.excluded')
    db.execute('insert or ignore into excluded select id from history.roles')
    db.commit();db.execute('detach database history')
    from xsentinel.data.protocol import collect_seen_ids
    extra,exposure_sources=collect_seen_ids(ROOT)
    db.executemany('insert or ignore into excluded values (?)',((v,) for v in sorted(extra)))
    db.commit()
    write_json(dest/'EXPOSURE_INVENTORY.json',dict(sources=exposure_sources,extra_unique_ids=len(extra)))
    db.execute('create table roles(dataset text,role text,id text,label integer,partition text,archive text,member text,line integer,primary key(dataset,id))')
    for ds,source in [('EMBER2018','ember2018_full'),('EMBER2024','ember2024_primary_source_v2')]:
        sourcepath=ROOT/'data'/source/'audit.sqlite'
        db.execute('attach database ? as source',('file:'+sourcepath.resolve().as_posix()+'?mode=ro',))
        rng=np.random.default_rng(20261126);pools={};available={};offset={0:0,1:0};ids={}
        for part in ('train','test'):
            for label in (0,1):
                rows=db.execute('select s.id from source.samples s left join excluded e on s.id=e.id where s.partition=? and s.label=? and e.id is null order by s.id',(part,label)).fetchall()
                pool=rng.permutation(np.asarray([r[0] for r in rows],dtype='U64'));pools[part,label]=pool;available[f'{part}_{label}']=len(pool)
        for role,n in SIZES.items():
            ids[role]=[];part='test' if role=='final' else 'train'
            for label in (0,1):
                count=n if role in ('reference','calibration') and label==0 else 0 if role in ('reference','calibration') else n//2
                start=0 if part=='test' else offset[label]
                chosen=pools[part,label][start:start+count]
                if len(chosen)!=count:raise ValueError('Insufficient unused IDs')
                if part=='train':offset[label]+=count
                ids[role].extend(chosen.tolist())
                db.executemany('insert into roles(dataset,role,id,label,partition) values(?,?,?,?,?)',((ds,role,str(s),label,part) for s in chosen))
        if ds=='EMBER2024':
            db.execute('update roles set archive=(select archive from source.samples s where s.id=roles.id),member=(select member from source.samples s where s.id=roles.id),line=(select line from source.samples s where s.id=roles.id) where dataset=?',(ds,))
        db.commit();db.execute('detach database source')
        write_json(dest/(ds+'.roles.json'),dict(ids={k:sorted(v) for k,v in ids.items()},sizes=SIZES,availability=available,source_metadata_sha256=sha256(sourcepath),features_opened=False))
        print(ds,available,flush=True)
    if db.execute('select count(*) from roles join excluded using(id)').fetchone()[0]:raise ValueError('Exposure overlap')
    db.commit();db.close()
    write_json(dest/'COMPLETE.json',dict(status='METADATA_ALLOCATED_NO_FEATURES_OPENED',files={p.name:sha256(p) for p in dest.iterdir() if p.is_file()},code_sha256=sha256(__file__),historical_ledger_sha256=sha256(old),scope='Local inventoried history plus all November roles; no family/time independence'))


def materialize(ds,phase):
    allocate();meta=BASE/'metadata'
    receipt=read_json(meta/'COMPLETE.json')
    for name,h in receipt['files'].items():
        if sha256(meta/name)!=h:raise ValueError('Allocation changed')
    roles={'oracle':('reference','calibration'),'confirmation':('confirmation',),'final':('final',)}[phase]
    if phase!='oracle':
        require_barrier(BASE,phase)
    out=BASE/'data'/ds/phase
    if (out/'COMPLETE.json').exists():
        for name,h in read_json(out/'COMPLETE.json')['files'].items():
            if sha256(out/name)!=h:raise ValueError('Materialized array changed')
        return
    if out.exists():raise FileExistsError('Incomplete materialization: inspect before resuming')
    out.mkdir(parents=True)
    schema=get_schema(V2_PRIMARY if ds=='EMBER2018' else V3_PRIMARY)
    db=sqlite3.connect('file:'+(meta/'steward.sqlite').resolve().as_posix()+'?mode=ro',uri=True)
    arrays={};wanted=defaultdict(dict);counts={r:0 for r in roles}
    for role in roles:
        rows=db.execute('select id,label,partition,archive,member,line from roles where dataset=? and role=? order by id',(ds,role)).fetchall()
        arrays[role]=np.lib.format.open_memmap(out/(role+'.X.npy'),mode='w+',dtype='float32',shape=(len(rows),schema.dim))
        np.save(out/(role+'.ids.npy'),np.asarray([x[0] for x in rows],dtype='S64'))
        np.save(out/(role+'.y.npy'),np.asarray([x[1] for x in rows],dtype=np.int8))
        for pos,(sid,label,part,archive,member,line) in enumerate(rows):wanted[archive,member][line]=(role,pos,sid,label)
    if ds=='EMBER2018':
        part='test' if phase=='final' else 'train';src=ROOT/'data/ember2018_full'
        lookup={str(s):i for i,s in enumerate(np.load(src/f'ids_{part}.npy').astype(str))}
        X=np.load(src/f'X_{part}.npy',mmap_mode='r');y=np.load(src/f'y_{part}.npy',mmap_mode='r')
        for role in roles:
            ids=np.load(out/(role+'.ids.npy')).astype(str);idx=np.asarray([lookup[s] for s in ids])
            if not np.array_equal(y[idx],np.load(out/(role+'.y.npy'))):raise ValueError('Label mismatch')
            for start in range(0,len(idx),128):arrays[role][start:start+128]=X[idx[start:start+128]]
            counts[role]=len(idx)
    else:
        from xsentinel.data.vectorizer import Vectorizer
        v=Vectorizer(schema)
        for (archive,member),locations in sorted(wanted.items()):
            if phase!='final' and not archive.endswith('_train.zip'):raise PermissionError('Test source forbidden')
            left=len(locations)
            with zipfile.ZipFile(ROOT/'data/ember2024_archives'/archive) as z,z.open(member) as stream:
                for line_no,line in enumerate(stream,1):
                    if line_no not in locations:continue
                    role,pos,sid,label=locations[line_no];r=json.loads(line)
                    if r['sha256']!=sid or r['label']!=label:raise ValueError('Raw provenance mismatch')
                    arrays[role][pos]=v.transform(r);counts[role]+=1;left-=1
                    if left==0:break
            if left:raise ValueError('Incomplete raw source')
            print(ds,phase,archive,member,counts,flush=True)
    db.close()
    for role,a in arrays.items():
        if counts[role]!=len(a) or not np.isfinite(a).all():raise ValueError('Incomplete/nonfinite arrays')
        a.flush()
    (out/'materializer_source.py').write_bytes(EXECUTED_SOURCE)
    write_json(out/'COMPLETE.json',dict(status='MATERIALIZED',roles=roles,schema=schema.version,allocation_sha256=sha256(meta/'COMPLETE.json'),files={p.name:sha256(p) for p in out.glob('*.npy')},code_sha256=EXECUTED_SOURCE_SHA256,source_snapshot_sha256=sha256(out/'materializer_source.py')))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['allocate','oracle','confirmation','final']);p.add_argument('--dataset',choices=['EMBER2018','EMBER2024'])
    a=p.parse_args()
    if a.phase=='allocate':allocate()
    else:
        if not a.dataset:p.error('--dataset required')
        materialize(a.dataset,a.phase)
