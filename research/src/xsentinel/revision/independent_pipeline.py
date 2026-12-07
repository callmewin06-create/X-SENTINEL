"""Downstream completeness, immutable identities and metrics for the new study."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
from xsentinel.utils import read_json,sha256
from xsentinel.revision.study_contract import CELLS,require_barrier
from xsentinel.revision.independent_filters import METHODS
from xsentinel.revision.calibration_v2 import exact_interval

ARMS=('asr_only','vmc_aware','reduced_oracle')


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(obj,indent=2,allow_nan=False),encoding='utf8');os.replace(temp,path)


def lock(path,obj):
    normalized=json.loads(json.dumps(obj,allow_nan=False))
    if Path(path).exists():
        if read_json(path)!=normalized:raise ValueError('Immutable identity changed: '+str(path))
    else:save(path,normalized)
    return digest(normalized)


def verify_files(root,files):
    root=Path(root).resolve()
    if not files:raise ValueError('Empty artifact manifest')
    for name,h in files.items():
        p=(root/name).resolve()
        if not p.is_relative_to(root) or not p.is_file() or sha256(p)!=h:raise ValueError('Artifact mismatch: '+name)


def endpoints(base):
    base=Path(base);require_barrier(base,'confirmation');rows=[]
    for cell in CELLS:
        directory=base/'attacks'/cell;protocol=read_json(directory/'protocol.lock.json')
        if protocol['budget_per_arm']!=16 or protocol['confirmation_final_opened']:raise ValueError('Wrong formal cell')
        fingerprints={'static':read_json(directory/'static_control.json')['fingerprint']}
        for arm in ARMS:
            r=read_json(directory/(arm+'.json'))
            if r['budget_completed']!=16 or len(r['trajectory'])!=16:raise ValueError('Incomplete arm')
            if r['status'] not in ('NO_VALID_ATTACK','SELECTED_ON_SEARCH'):raise ValueError('Wrong arm status')
            if bool(r['selected'])!=(r['status']=='SELECTED_ON_SEARCH'):raise ValueError('Selection mismatch')
            fingerprints[arm]=r['selected']['fingerprint'] if r['selected'] else None
        ds,seedpart=cell.split('/')
        for label,fp in fingerprints.items():
            rows.append(dict(cell=cell,dataset=ds,seed=int(seedpart.split('_')[1]),label=label,fingerprint=fp,
                             status='SELECTED' if fp else 'NO_VALID_ATTACK'))
    return rows


def filter_coverage(base,registry):
    """Require each logical endpoint/config outcome, even with model reuse/N/A."""
    root=Path(base)/'filters';out=[]
    selected=[r for r in registry if r['label'] in ('static','reduced_oracle')]
    if len(selected)!=20:raise ValueError('Expected20 logical filter endpoints')
    for row in selected:
        for method in METHODS:
            p=root/row['cell']/row['label']/method/'RESULT.json';r=read_json(p)
            if r['endpoint']!=row or r['method']!=method:raise ValueError('Wrong filter outcome')
            if row['fingerprint'] is None:
                if r['status']!='N_A_NO_VALID_ATTACK':raise ValueError('Missing scientific N/A')
            else:
                if r['status'] not in ('RETRAINED','NO_REMOVAL_REUSED'):raise ValueError('Filter incomplete')
                verify_files(p.parent,r['files'])
                if method in ('random','if32','spectral_shap','spectral_leaf') and r['removed_count']!=5000:
                    raise ValueError('Fixed benign removal budget mismatch')
            out.append(p)
    return out


def counted(flags):
    a=np.asarray(flags,dtype=bool);n=len(a);k=int(a.sum())
    return dict(count=k,n=n,rate=k/n if n else None,pointwise_cp95=exact_interval(k,n) if n else None)


def masks_and_metrics(clean_original,clean_trigger,poison_original,poison_trigger,y,scores,tau):
    y=np.asarray(y);eligible=np.asarray(clean_original)>=.5
    success=eligible&(poison_trigger<.5);paired=success&(clean_trigger>=.5)
    flags=np.asarray(scores)>tau
    return dict(eligible=eligible,successful=success,paired_new=paired),dict(
        asr=counted((poison_trigger<.5)[eligible]),clean_trigger_asr=counted((clean_trigger<.5)[eligible]),
        recall_successful=counted(flags[success]),recall_paired_new=counted(flags[paired]),
        post_defense_asr=counted(((poison_trigger<.5)&~flags)[eligible]))
