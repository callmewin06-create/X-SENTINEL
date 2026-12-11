"""Verify an extracted package, and optionally its bundled saved-score evidence.

This intentionally does not certify missing model weights, original feature
arrays, training execution, malware behavior, or authorship.
"""
import argparse,csv,hashlib,json
from pathlib import Path


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):return json.loads(path.read_text(encoding='utf8'))


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def relative(root,name):
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError('Escaped evidence path')
    return p


def rate(saved,flags):
    import numpy as np
    from scipy.stats import beta
    values=np.asarray(flags,dtype=bool);n=len(values);k=int(values.sum())
    if saved['count']!=k or saved['n']!=n:raise ValueError('Saved score count/denominator mismatch')
    expected=k/n if n else None
    if saved['rate']!=expected:raise ValueError('Saved rate mismatch')
    interval=None if n==0 else [0. if k==0 else float(beta.ppf(.025,k,n-k+1)),1. if k==n else float(beta.ppf(.975,k+1,n-k))]
    if interval is None:
        if saved['pointwise_cp95'] is not None:raise ValueError('Undefined interval mismatch')
    else:np.testing.assert_allclose(saved['pointwise_cp95'],interval,atol=1e-12,rtol=0)


def scores(result):
    import numpy as np
    record=read(result);root=result.parent
    for name,h in record['files'].items():
        if sha(relative(root,name))!=h:raise ValueError('Saved result file hash mismatch: '+name)
    with np.load(root/'scores.npz',allow_pickle=False) as s:
        eligible=s['clean_original_p']>=.5;success=eligible&(s['triggered_p']<.5);paired=success&(s['clean_trigger_p']>=.5)
        for key,expected in [('eligible',eligible),('successful',success),('paired_new',paired)]:np.testing.assert_array_equal(s[key],expected)
        rate(record['asr'],(s['triggered_p']<.5)[eligible]);rate(record['clean_trigger_asr'],(s['clean_trigger_p']<.5)[eligible]);rate(record['paired_new'],paired[eligible])
        accuracy=float(np.mean(np.r_[s['benign_p']<.5,s['original_malware_p']>=.5]))
        if accuracy!=record['utility']['accuracy']:raise ValueError('Classifier accuracy mismatch')
        for key,flags in [('tpr',s['original_malware_p']>=.5),('fpr',s['benign_p']>=.5)]:
            r=record['utility'][key]
            if r['count']!=int(flags.sum()) or r['n']!=len(flags) or r['rate']!=float(flags.mean()):raise ValueError('Classifier utility count mismatch')
        for name,r in record['methods'].items():
            cal=np.sort(s['calibration_'+name]);tau=float(cal[len(cal)-int(len(cal)*.01)-1])
            if tau!=r['threshold']:raise ValueError('Calibration threshold mismatch')
            alert=s['trigger_'+name]>tau
            rate(r['successful_recall'],alert[success]);rate(r['paired_new_recall'],alert[paired])
            rate(r['benign_fpr'],s['benign_'+name]>tau)
            rate(r['post_defense_asr'],((s['triggered_p']<.5)&~alert)[eligible])
            rate(r['unmodified_malware_alert_rate'],s['malware_'+name]>tau)
    return record


def evidence_bindings(root,records):
    """Check bundled provenance while reporting explicit external omissions."""
    import numpy as np
    base=root/'outputs/jstis_self_service_2026_11_26/independent_completion'
    registry=read(base/'ENDPOINTS.json');protocol=read(base/'EVALUATION_PROTOCOL.json')
    external=read(root/'EXTERNAL_ARTIFACTS.json')['files']
    checked=omitted=0
    def binding(path,h):
        nonlocal checked,omitted
        if path.is_file():
            if sha(path)!=h:raise ValueError('Original seal/receipt binding mismatch: '+str(path.relative_to(root)))
            checked+=1
        elif external.get(path.relative_to(root).as_posix())==h:omitted+=1
        else:raise ValueError('Missing undeclared external artifact: '+str(path.relative_to(root)))
    for name in ('ALL_ATTACKS_LOCKED.json','ALL_FILTERS_LOCKED.json'):
        seal=read(base/name)
        if seal['status']!='LOCKED':raise ValueError('Unsealed original evidence')
        for rel,h in seal['files'].items():binding(relative(base,rel),h)
    for rel,h in read(base/'metadata/COMPLETE.json')['files'].items():binding(relative(base/'metadata',rel),h)
    if sha(base/'metadata/COMPLETE.json')!=read(base/'FORMAL_REGISTRY.json')['metadata_receipt']:raise ValueError('Wrong metadata allocation receipt')
    if sha(base/'ALL_FILTERS_LOCKED.json')!=protocol['filter_seal_sha256']:raise ValueError('Wrong evaluation filter seal')
    for rel,h in protocol['code'].items():binding(relative(root,rel),h)
    for rel,h in read(base/'FORMAL_REGISTRY.json')['code'].items():binding(relative(root/'research',rel),h)
    for ds in ('EMBER2018','EMBER2024'):
        attacker=root/'data/jstis_revision_2026_11_09'/ds/'attacker'
        for rel,h in read(attacker/'COMPLETE.json')['array_sha256'].items():binding(relative(attacker,rel),h)
        for phase in ('oracle','confirmation','final'):
            source=base/'data'/ds/phase
            for rel,h in read(source/'COMPLETE.json')['files'].items():binding(relative(source,rel),h)
    methods=('unfiltered','random','if32','spectral_shap','spectral_leaf','ac_shap','ac_leaf')
    detectors=set(protocol['methods']);expected=set();model_records={};filter_count=0
    for e in registry:
        if e['fingerprint'] is None:continue
        variants=methods if e['label'] in ('static','reduced_oracle') else ('unfiltered',)
        for method in variants:expected.add((e['cell'],e['label'],method))
        if e['label'] not in ('static','reduced_oracle'):continue
        attacker=root/'data/jstis_revision_2026_11_09'/e['dataset']/'attacker'
        ids=np.load(attacker/'fit.ids.npy',allow_pickle=False);labels=np.load(attacker/'fit.y.npy',allow_pickle=False)
        poisons=np.load(base/'attacks'/e['cell']/'poison_source_ids.npy',allow_pickle=False)
        for method in methods[1:]:
            source=base/'filters'/e['cell']/e['label']/method;r=read(source/'RESULT.json')
            if r['endpoint']!=e or r['method']!=method or r['status'] not in ('RETRAINED','NO_REMOVAL_REUSED'):raise ValueError('Filter identity/status mismatch')
            for rel,h in r['files'].items():binding(relative(source,rel),h)
            keep=np.load(source/'keep.npy',allow_pickle=False);removed=np.load(source/'removed_ids.npy',allow_pickle=False)
            if keep.dtype!=np.bool_ or keep.shape!=labels.shape or bool(np.any(labels[~keep]!=0)):raise ValueError('Wrong removal-mask shape/class')
            np.testing.assert_array_equal(np.sort(ids[~keep]),np.sort(removed))
            k=int(np.isin(removed,poisons).sum())
            if r['removed_count']!=len(removed) or r['poison_removed']!=k or r['unpoisoned_removed']!=len(removed)-k:raise ValueError('Poison recovery mismatch')
            if method in methods[1:5] and len(removed)!=5000:raise ValueError('Fixed benign removal budget mismatch')
            model_records[e['cell'],e['label'],method]=r['model_sha256'];filter_count+=1
    actual=set()
    for r in records:
        identity=r['identity'];e=identity['endpoint'];key=(e['cell'],e['label'],identity['method'])
        if e not in registry or key in actual or set(r['methods'])!=detectors:raise ValueError('Wrong logical score/detector coverage')
        actual.add(key)
        if identity['protocol']!=digest(protocol):raise ValueError('Wrong score protocol identity')
        final=base/'data'/e['dataset']/'final'
        if identity['final_receipt']!=sha(final/'COMPLETE.json'):raise ValueError('Wrong Final receipt')
        expected_model=(read(base/'attacks'/e['cell']/'candidates'/e['fingerprint']/'result.json')['model_sha256'] if identity['method']=='unfiltered' else model_records[key])
        if identity['model_sha256']!=expected_model:raise ValueError('Wrong model identity')
        source=base/'evaluations'/e['cell']/e['label']/identity['method']
        if read(source/'score.lock.json')!=identity:raise ValueError('Score lock identity differs from saved result')
        final_ids=np.load(final/'final.ids.npy',allow_pickle=False);y=np.load(final/'final.y.npy',allow_pickle=False)
        with np.load(source/'scores.npz',allow_pickle=False) as s:
            np.testing.assert_array_equal(s['malware_ids'],final_ids[y==1]);np.testing.assert_array_equal(s['benign_ids'],final_ids[y==0])
        if (source/'REUSED_FROM.json').exists():
            reuse=read(source/'REUSED_FROM.json');old=relative(base,reuse['source'])
            if sha(old/'RESULTS.json')!=reuse['source_results_sha256'] or sha(old/'scores.npz')!=sha(source/'scores.npz'):raise ValueError('Exact score-reuse provenance mismatch')
    if actual!=expected:raise ValueError('Incomplete endpoint/filter score coverage')
    return dict(original_receipt_bindings_checked=checked,external_bindings_explicitly_omitted=omitted,filter_masks_verified=filter_count,logical_score_variants_verified=len(actual))


def verify(root,include_scores=False):
    root=root.resolve();manifest=read(root/'PACKAGE_MANIFEST.json')
    for name,h in manifest['files'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or sha(path)!=h:raise ValueError('Package file missing/changed: '+name)
    report=dict(status='PASS',scope='Package manifest byte consistency',manifest_files_checked=len(manifest['files']),score_results_checked=0,
       independent_training_reproduced=False,original_feature_identity_verified=False,model_predictions_reproduced=False,malware_functionality_proven=False)
    if include_scores:
        if read(root/'PACKAGE_SCOPE.json')['status']!='FINAL_SAVED_EVIDENCE':raise ValueError('Saved-score verification requires final evidence package')
        paths=list((root/'outputs').rglob('RESULTS.json'))
        if not paths:raise ValueError('No saved score results in package')
        records=[scores(path) for path in paths]
        audit=read(root/'audited_export/AUDIT.json')
        for name,h in audit['files'].items():
            if sha(root/'audited_export'/name)!=h:raise ValueError('Canonical export hash mismatch')
        with (root/'audited_export/per_seed.csv').open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
        by_key={}
        for r in records:
            e=r['identity']['endpoint'];method=r['identity']['method']
            for detector,m in r['methods'].items():
                key=(e['dataset'],str(e['seed']),e['label'],method,detector)
                if key in by_key:raise ValueError('Duplicate logical score result')
                by_key[key]=(r,m)
        if len(by_key)!=len(rows) or len(rows)!=audit['metric_rows']:raise ValueError('Metric row coverage mismatch')
        for row in rows:
            r,m=by_key.pop(tuple(row[k] for k in ('dataset','seed','label','filter','detector')))
            for field,value in [('asr',r['asr']['rate']),('recall',m['successful_recall']['rate']),('fpr',m['benign_fpr']['rate']),('post_asr',m['post_defense_asr']['rate'])]:
                actual=None if row[field]=='' else float(row[field])
                if actual!=value:raise ValueError('Canonical rate mismatch: '+field)
        if by_key:raise ValueError('Unexported score results')
        report.update(scope='Manifest and saved-score arithmetic/threshold/export consistency; external feature/model execution remains unverified',score_results_checked=len(records),canonical_metric_rows=len(rows))
        report.update(evidence_bindings(root,records))
        report.update(canonical_aggregates(root,records,rows))
    return report


def canonical_aggregates(root,records,rows):
    import numpy as np
    base=root/'outputs/jstis_self_service_2026_11_26/independent_completion'
    lookup={(r['identity']['endpoint']['dataset'],str(r['identity']['endpoint']['seed']),r['identity']['endpoint']['label'],r['identity']['method']):r for r in records}
    confirmation={(r['endpoint']['cell'],r['endpoint']['label']):r.get('screen') for r in read(base/'CONFIRMATION_SCREENS.json')}
    for row in rows:
        r=lookup[tuple(row[k] for k in ('dataset','seed','label','filter'))];e=r['identity']['endpoint'];m=r['methods'][row['detector']]
        for key,value in [('tp',m['successful_recall']['count']),('success_n',m['successful_recall']['n']),('fp',m['benign_fpr']['count']),('benign_n',m['benign_fpr']['n']),
            ('accuracy',r['utility']['accuracy']),('classifier_tpr',r['utility']['tpr']['rate']),('classifier_fpr',r['utility']['fpr']['rate']),
            ('classifier_tp',r['utility']['tpr']['count']),('classifier_malware_n',r['utility']['tpr']['n']),('classifier_fp',r['utility']['fpr']['count']),('classifier_benign_n',r['utility']['fpr']['n'])]:
            if float(row[key])!=value:raise ValueError('Canonical count/utility mismatch: '+key)
        if (row['confirmation_pass']=='True')!=bool(confirmation[e['cell'],e['label']]['strong_and_stealth']):raise ValueError('Confirmation flag mismatch')
        filtering=None if row['filter']=='unfiltered' else read(base/'filters'/e['cell']/e['label']/row['filter']/'RESULT.json')
        for metric in ('removed_count','poison_removed','unpoisoned_removed'):
            if int(row[metric])!=(filtering[metric] if filtering else 0):raise ValueError('Canonical removal metric mismatch')
    with (root/'audited_export/summary.csv').open(encoding='utf8',newline='') as f:summary=list(csv.DictReader(f))
    keys=set(tuple(r[k] for k in ('dataset','label','filter','detector')) for r in rows)
    if len(summary)!=len(keys):raise ValueError('Summary group coverage mismatch')
    for row in summary:
        key=tuple(row[k] for k in ('dataset','label','filter','detector'))
        if key not in keys:raise ValueError('Duplicate or missing summary group')
        keys.remove(key);group=[r for r in rows if tuple(r[k] for k in ('dataset','label','filter','detector'))==key]
        if int(row['completed_seeds'])!=len(group) or int(row['confirmation_pass_seeds'])!=sum(r['confirmation_pass']=='True' for r in group):raise ValueError('Summary seed counts mismatch')
        for metric in ('asr','recall','fpr','post_asr','accuracy','classifier_tpr','classifier_fpr','removed_count','poison_removed','unpoisoned_removed'):
            values=[float(r[metric]) for r in group if r[metric]!='']
            if int(row[metric+'_defined_seeds'])!=len(values):raise ValueError('Defined seed count mismatch')
            for suffix,value in [('mean',float(np.mean(values)) if values else None),('sample_sd',float(np.std(values,ddof=1)) if len(values)>1 else None)]:
                actual=None if row[metric+'_'+suffix]=='' else float(row[metric+'_'+suffix])
                if actual!=value:raise ValueError('Canonical summary arithmetic mismatch: '+metric+'_'+suffix)
    with (root/'audited_export/common_success.csv').open(encoding='utf8',newline='') as f:common=list(csv.DictReader(f))
    common_expected=set()
    for cell in dict.fromkeys(r['identity']['endpoint']['cell'] for r in records):
        for left,right in [('asr_only','vmc_aware'),('asr_only','reduced_oracle'),('vmc_aware','reduced_oracle')]:
            for detector in read(base/'EVALUATION_PROTOCOL.json')['methods']:common_expected.add((cell,left,right,detector))
    for row in common:
        key=tuple(row[k] for k in ('cell','left','right','method'))
        if key not in common_expected:raise ValueError('Common-success coverage mismatch')
        common_expected.remove(key);cell,left,right,detector=key;source=base/'evaluations'/cell
        with np.load(source/left/'unfiltered/scores.npz',allow_pickle=False) as a,np.load(source/right/'unfiltered/scores.npz',allow_pickle=False) as b:
            mask=a['successful']&b['successful']
            left_tau=read(source/left/'unfiltered/RESULTS.json')['methods'][detector]['threshold']
            right_tau=read(source/right/'unfiltered/RESULTS.json')['methods'][detector]['threshold']
            if int(row['n'])!=int(mask.sum()) or int(row['left_tp'])!=int(((a['trigger_'+detector]>left_tau)&mask).sum()) or int(row['right_tp'])!=int(((b['trigger_'+detector]>right_tau)&mask).sum()):raise ValueError('Common-success counts mismatch')
    if common_expected:raise ValueError('Missing common-success comparisons')
    return dict(summary_groups_recomputed=len(summary),common_success_rows_recomputed=len(common))


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--scores',action='store_true');p.add_argument('--report',type=Path);a=p.parse_args()
    result=verify(a.root,a.scores)
    if a.report:
        if a.report.exists():raise ValueError('Fresh report path required')
        a.report.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result))


if __name__=='__main__':main()
