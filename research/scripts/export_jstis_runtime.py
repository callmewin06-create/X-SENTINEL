"""Export locked research models and verify cached score parity; never train/tune.

Default parity covers all 48 profiles, every method/group, deterministic coverage
and threshold-nearest rows, plus every cached aggregate count. --full-replay
additionally replays every cached score; --sample-only suppresses publication.
Interrupted exports resume after revalidating source hashes and bundle receipts.
"""
import argparse
import csv
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path
import numpy as np
import lightgbm as lgb
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from xsentinel.utils import read_json, write_json, sha256
from xsentinel.schema import get_schema
from xsentinel.baselines.raw_feature_outlier import RawFeatureOutlier
from xsentinel.attacks.primary import VectorTrigger
from xsentinel.detection.components import PRIMARY_PROTOCOL, COMPONENT_VERSIONS
from xsentinel.detection.research_bundle import ResearchDetector, FORMAT, METHODS, RANKS
from xsentinel.revision.jstis_gate import verify_global_lock
from xsentinel.service.study import STUDY_ID


def csv_rows(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def export(source, data, dest, sample_only=False, full_replay=False):
    follow = source/'followup'
    global_lock = follow/'GLOBAL_ATTACKS_LOCK.json'
    verify_global_lock(source/'attacks_v2', global_lock)
    dest.mkdir(parents=True, exist_ok=True)
    code_hash = hashlib.sha256(b''.join(p.read_bytes() for p in (
        Path(__file__), ROOT/'src/xsentinel/detection/research_bundle.py',
        ROOT/'src/xsentinel/detection/detector.py', ROOT/'src/xsentinel/detection/components.py',
        ROOT/'src/xsentinel/detection/calibration.py', ROOT/'src/xsentinel/baselines/scores.py'))).hexdigest()
    parity_scope = 'all_cached_rows' if full_replay else 'boundary_and_coverage_all_profiles'
    if (dest/'release.json').exists():
        from xsentinel.service.study import StudyRelease
        published = StudyRelease(dest)
        if published.state.get('export_code_sha256') != code_hash or published.state['parity_scope'] != parity_scope:
            raise ValueError('Published releases are immutable; choose a fresh --output directory')
        print('EXISTING_RELEASE_VERIFIED',flush=True)
        return
    profiles, results, parity = [], [], []
    for dataset in ('EMBER2018', 'EMBER2024'):
        evaluator = data/dataset/'evaluator'
        receipt = read_json(evaluator/'COMPLETE.json')
        for name, digest in receipt['array_sha256'].items():
            if sha256(evaluator/name) != digest:
                raise ValueError('Evaluator array changed: '+name)
        schema = get_schema(receipt['lock']['schema'])
        arrays = {role: np.load(evaluator/f'{role}.X.npy', mmap_mode='r') for role in ('reference','calibration','final')}
        labels = np.load(evaluator/'final.y.npy', mmap_mode='r')
        final = {'benign': arrays['final'][labels==0], 'original_malware': arrays['final'][labels==1]}
        raw = RawFeatureOutlier('knn', top_k=32).fit(arrays['reference'])
        rows = csv_rows(follow/'evaluations'/dataset/'per_attempt.csv')
        unique = {(r['seed'], r['kind'], r['label'], r['fingerprint']): r for r in rows}
        for (seed, kind, label, fingerprint), row in unique.items():
            started = time.perf_counter()
            cell = source/'attacks_v2'/dataset/f'seed_{seed}'
            candidate = cell/'candidates'/fingerprint
            score_dir = follow/'evaluations'/dataset/f'seed_{seed}'/fingerprint
            metrics = read_json(score_dir/'RESULTS.json')
            if sha256(candidate/'poisoned.txt') != metrics['model_sha256'] or sha256(score_dir/'scores.npz') != metrics['scores_sha256']:
                raise ValueError('Cached model/scores changed')
            profile_key = f'{dataset}/{seed}/{kind}/{label}'
            profile_id = hashlib.sha256(profile_key.encode()).hexdigest()
            relative = 'bundles/'+profile_id
            bundle = dest/relative
            bundle.mkdir(parents=True, exist_ok=True)
            lock = read_json(cell/'protocol.lock.json')
            artifact = read_json(candidate/'result.json')
            trigger = VectorTrigger(**artifact['trigger'])
            provenance = {'study_id': STUDY_ID, 'profile_id': profile_id, 'dataset': dataset, 'seed': int(seed),
                'kind': kind, 'label': label, 'domain': artifact['trigger']['profile'],
                'selector': label.split('/')[-1] if kind=='static' else None,
                'objective': label if kind=='adaptive' else 'static_selector',
                'fingerprint': fingerprint, 'confirmed': row['confirmed']=='True',
                'poison_rate': lock['rate'], 'rate_denominator': lock['denominator'],
                'source_results_sha256': sha256(score_dir/'RESULTS.json'),
                'source_scores_sha256': metrics['scores_sha256'], 'global_lock_sha256': sha256(global_lock),
                'evaluator_receipt_sha256': sha256(evaluator/'COMPLETE.json')}
            if not (bundle/'bundle.json').exists():
                main = lgb.Booster(model_str=(candidate/'poisoned.txt').read_text(encoding='utf8'))
                # Validate with no auxiliary model first, then attach Behavioral only.
                detector = ResearchDetector(main, arrays['reference'], schema=schema, config=lock['execution']['detector'])
                detector.views = {'behavioral': lgb.Booster(model_str=(cell/'behavioral.txt').read_text(encoding='utf8'))}
                schema.check_model(detector.views['behavioral'], 'behavioral')
                reference = {k: [] for k in RANKS}
                for offset in range(0, len(arrays['reference']), 128):
                    scores, _ = detector.components(arrays['reference'][offset:offset+128], include_strip=False)
                    for k in RANKS:
                        reference[k].extend(scores[k])
                np.savez(bundle/'reference.npz', X=arrays['reference'],
                         **{'rank_'+k: np.sort(reference[k]) for k in RANKS})
                z = raw.scaler.transform(raw._transform(arrays['reference'])[:,raw.indices])
                np.savez(bundle/'raw_knn.npz', indices=raw.indices, mean=raw.scaler.mean_, scale=raw.scaler.scale_, reference_z=z)
                shutil.copyfile(candidate/'poisoned.txt', bundle/'main.txt')
                shutil.copyfile(cell/'behavioral.txt', bundle/'view_behavioral.txt')
                original = final['original_malware'][:1]
                demos = {'reference_benign': arrays['reference'][:1], 'original_malware': original,
                         'triggered_malware': trigger.apply(original,schema)}
                with np.load(score_dir/'scores.npz', allow_pickle=False) as cache:
                    fp = np.flatnonzero(cache['benign_X_primary_reduced'] > metrics['methods']['X_primary_reduced']['tau'])
                    miss = np.flatnonzero(cache['successful'] & (cache['triggered_X_primary_reduced'] <= metrics['methods']['X_primary_reduced']['tau']))
                    if len(fp): demos['illustrative_false_positive'] = final['benign'][fp[:1]]
                    if len(miss): demos['illustrative_missed_attack'] = trigger.apply(final['original_malware'][miss[:1]],schema)
                np.savez(bundle/'demos.npz', **demos)
                demo_truth = {name: {'vector_sha256': hashlib.sha256(x.astype('<f4').tobytes()).hexdigest(),
                    'label': 'BENIGN' if name in ('reference_benign','illustrative_false_positive') else 'MALWARE',
                    'scope': 'triggered_vector' if name in ('triggered_malware','illustrative_missed_attack') else 'original_vector',
                    'source': 'Locked evaluator labels; illustrative vector, no PE functionality assertion'} for name,x in demos.items()}
                write_json(bundle/'bundle.json', {'bundle_format': FORMAT, 'schema': schema.version,
                    'dataset': dataset, 'schema_sha256': schema.fingerprint, 'method_version': PRIMARY_PROTOCOL,
                    'component_versions': COMPONENT_VERSIONS, 'config': lock['execution']['detector'],
                    'thresholds': {m:metrics['methods'][m]['tau'] for m in METHODS},
                    'hashes': {n:sha256(bundle/n) for n in ('main.txt','view_behavioral.txt','reference.npz','raw_knn.npz','demos.npz')},
                    'provenance': provenance, 'demos': demo_truth})
            detector = ResearchDetector.load(bundle, expected_dataset=dataset)
            state = detector.bundle_state
            if state['provenance'] != provenance or state['hashes']['main.txt'] != metrics['model_sha256']:
                raise ValueError('Stale export; use a fresh release directory')
            manifest_hash = sha256(bundle/'bundle.json')
            parity_path = bundle/'parity.json'
            old = read_json(parity_path) if parity_path.exists() else {}
            if (old.get('bundle_sha256')==manifest_hash and old.get('scope')==parity_scope and
                old.get('code_sha256')==code_hash and old.get('source_scores_sha256')==metrics['scores_sha256']):
                report = old
            else:
                checks = []
                with np.load(score_dir/'scores.npz', allow_pickle=False) as cache:
                    # Verify all cached per-profile counts and denominators, including failures.
                    eligible, successful, new = cache['eligible'], cache['successful'], cache['paired_new']
                    if (int(eligible.sum()) != metrics['asr']['n'] or
                        int((cache['triggered_p'][eligible]<.5).sum()) != metrics['asr']['count']):
                        raise ValueError('Cached ASR count mismatch')
                    for m in METHODS:
                        tau = detector.thresholds[m]
                        flags = cache['triggered_'+m] > tau
                        values = {'benign_fpr': cache['benign_'+m]>tau,
                            'successful_recall':flags[successful], 'paired_new_recall':flags[new],
                            'unmodified_malware_alert_rate':cache['original_malware_'+m]>tau,
                            'post_defense_asr':((cache['triggered_p']<.5)&~flags)[eligible]}
                        for metric, flags_for_metric in values.items():
                            recorded = metrics['methods'][m][metric]
                            if (int(flags_for_metric.sum()) != recorded['count'] or len(flags_for_metric) != recorded['n']):
                                raise ValueError('Cached metric count mismatch: '+m+'/'+metric)
                    groups = {'calibration': arrays['calibration'], **final,
                              'triggered': trigger.apply(final['original_malware'],schema)}
                    for group, x in groups.items():
                        indices = np.arange(len(x))
                        if not full_replay:
                            # Deterministic broad coverage plus closest samples to each locked tau.
                            indices = np.unique(np.r_[np.linspace(0,len(x)-1,16,dtype=int),
                                *[np.argsort(np.abs(cache[f'{group}_{m}']-detector.thresholds[m]),kind='stable')[:4] for m in METHODS]])
                        actual = {m: [] for m in METHODS}; probabilities = []
                        for offset in range(0,len(indices),128):
                            scores, _, detail, _ = detector.predict(x[indices[offset:offset+128]])
                            for m in METHODS: actual[m].extend(scores[m])
                            probabilities.extend(detail['malware_probability'])
                        for m in METHODS:
                            observed = np.asarray(actual[m]); expected = cache[f'{group}_{m}'][indices]
                            if not np.allclose(observed, expected, rtol=1e-10, atol=1e-12):
                                raise ValueError(f'Score parity failed: {profile_key}/{group}/{m}')
                            if not np.array_equal(observed>detector.thresholds[m], expected>detector.thresholds[m]):
                                raise ValueError('Alert parity failed')
                            checks.append({'group':group,'method':m,'n':len(indices),
                                           'max_abs_error':float(np.max(np.abs(observed-expected)))})
                        if group=='triggered' and not np.allclose(probabilities,cache['triggered_p'][indices],rtol=1e-12,atol=1e-14):
                            raise ValueError('Classifier probability parity failed')
                        # API requests contain one row. Check each method near its
                        # threshold in that execution shape too, with exact flags.
                        for m in METHODS:
                            near = np.argsort(np.abs(cache[f'{group}_{m}']-detector.thresholds[m]),kind='stable')[:2]
                            for index in near:
                                one, flag, detail, _ = detector.predict_selected(x[index:index+1],m)
                                expected = cache[f'{group}_{m}'][index]
                                if (not np.isclose(one[m][0],expected,rtol=1e-10,atol=1e-12) or
                                    bool(flag[m][0]) != bool(expected>detector.thresholds[m])):
                                    raise ValueError(f'Single-row parity failed: {profile_key}/{group}/{m}/{index}')
                                if group=='triggered' and not np.isclose(detail['malware_probability'][0],cache['triggered_p'][index],rtol=1e-12,atol=1e-14):
                                    raise ValueError('Single-row probability parity failed')
                            checks.append({'group':group,'method':m,'single_row_boundary_n':len(near)})
                report = {'status':'PASS','scope':'sample_diagnostic' if sample_only else 'all_cached_rows',
                    'bundle_sha256':manifest_hash,'source_scores_sha256':metrics['scores_sha256'],
                    'code_sha256':code_hash,'all_cached_metric_counts_verified':True,'checks':checks}
                report['scope'] = parity_scope
                write_json(parity_path,report)
            profiles.append({**provenance, 'bundle_path': relative, 'bundle_sha256':manifest_hash,
                             'supported_methods': list(METHODS)})
            results.append({'profile_id':profile_id, **provenance, 'metrics':metrics})
            parity.append(report)
            print(json.dumps({'profile':profile_key,'parity':report['scope'],'seconds':round(time.perf_counter()-started,2)}),flush=True)
    if len(profiles)!=48:
        raise ValueError(f'Expected all 48 profiles, got {len(profiles)}')
    write_json(dest/'profiles.json',profiles)
    macro_rows = csv_rows(follow/'summary'/'macro_seed_summary.csv')
    for row in macro_rows:
        for key in ('cells','seeds'):
            row[key] = int(row[key])
        for key in ('macro_recall','recall_sample_sd','macro_fpr','fpr_sample_sd','macro_post_defense_asr'):
            row[key] = float(row[key]) if row[key] else None
    write_json(dest/'results.json',{'study_id':STUDY_ID,'per_profile':results,
        'macro_seed_summary':macro_rows,
        'no_valid_arms':read_json(follow/'summary'/'NO_VALID_ARMS.json'),
        'interpretation':'Macro across seeds; sample SD, no pooled independent-sample claim. Per-profile intervals are pointwise CP95.',
        'limitations':['Vector-space study; no executable malware functionality validation.',
                      'VMC-aware attackers defeat the detector in this evaluation; no general defense guarantee.']})
    verify_global_lock(source/'attacks_v2',global_lock)
    if not sample_only:
        files = {p.relative_to(dest).as_posix():sha256(p) for p in dest.rglob('*') if p.is_file() and p.name!='release.json'}
        write_json(dest/'release.json',{'study_id':STUDY_ID,'status':'PARITY_VERIFIED',
                   'parity_scope':parity_scope,'profile_count':48,'export_code_sha256':code_hash,'files':files})
    print('DIAGNOSTIC_ONLY' if sample_only else 'RELEASE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path('outputs/jstis_revision_2026_11_09'))
    parser.add_argument('--data',type=Path,default=Path('data/jstis_revision_2026_11_09'))
    parser.add_argument('--output',type=Path,default=Path('outputs/releases/jstis-m3-v1'))
    parser.add_argument('--sample-only',action='store_true')
    parser.add_argument('--full-replay',action='store_true')
    args=parser.parse_args()
    export(args.source,args.data,args.output,args.sample_only,args.full_replay)
