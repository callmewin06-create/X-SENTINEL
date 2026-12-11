"""Reaggregate bundled five-seed scores without models or feature matrices.

This is analysis of existing predictions, not training or prediction execution.
The original immutable scorer/auditor sources and launch receipts remain intact.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

FILTERS = ('random', 'if32', 'spectral_shap', 'spectral_leaf', 'ac_shap', 'ac_leaf')
PAIRS = (('asr_only', 'vmc_aware'), ('asr_only', 'reduced_oracle'),
         ('vmc_aware', 'reduced_oracle'))
METRICS = ('asr', 'recall', 'fpr', 'post_asr', 'accuracy', 'classifier_tpr',
           'classifier_fpr', 'removed_count', 'poison_removed', 'unpoisoned_removed')


def read_json(path):
    return json.loads(path.read_text(encoding='utf8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction(flags):
    flags = np.asarray(flags, dtype=bool)
    return float(flags.mean()) if len(flags) else None


def write_csv(path, rows):
    if not rows:
        raise ValueError('No scientific rows were produced: ' + path.name)
    with path.open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def analyze(root):
    base = root / 'outputs/jstis_self_service_2026_11_26/independent_completion'
    registry = read_json(base / 'ENDPOINTS.json')
    protocol = read_json(base / 'EVALUATION_PROTOCOL.json')
    if sha(base / 'ENDPOINTS.json') != read_json(base / 'FILTER_PROTOCOL.json')['endpoints_sha256']:
        raise ValueError('Endpoint registry differs from the locked study protocol')
    confirmation = {(r['endpoint']['cell'], r['endpoint']['label']): r.get('screen')
                    for r in read_json(base / 'CONFIRMATION_SCREENS.json')}
    rows, common, summaries = [], [], []
    intersections, fit_ids = {}, {}
    inputs = {str(p.relative_to(root)): sha(p) for p in
              (base / 'ENDPOINTS.json', base / 'EVALUATION_PROTOCOL.json', base / 'FILTER_PROTOCOL.json',
               base / 'CONFIRMATION_SCREENS.json')}
    score_variants = filter_masks = 0
    for endpoint in registry:
        if endpoint['fingerprint'] is None:
            continue
        variants = ('unfiltered',) + (FILTERS if endpoint['label'] in
                                     ('static', 'reduced_oracle') else ())
        for method in variants:
            directory = base / 'evaluations' / endpoint['cell'] / endpoint['label'] / method
            result = read_json(directory / 'RESULTS.json')
            if result['identity']['endpoint'] != endpoint or result['identity']['method'] != method:
                raise ValueError('Saved endpoint identity differs from the locked registry')
            if set(result['methods']) != set(protocol['methods']):
                raise ValueError('Saved detector coverage differs from the evaluation protocol')
            for name, expected in result['files'].items():
                path = (directory / name).resolve()
                if not path.is_relative_to(directory.resolve()) or sha(path) != expected:
                    raise ValueError('Saved score binding differs: ' + name)
            inputs[str((directory / 'RESULTS.json').relative_to(root))] = sha(directory / 'RESULTS.json')
            inputs[str((directory / 'scores.npz').relative_to(root))] = sha(directory / 'scores.npz')
            removed_count = poison_removed = unpoisoned_removed = 0
            if method != 'unfiltered':
                mask_dir = base / 'filters' / endpoint['cell'] / endpoint['label'] / method
                ds = endpoint['dataset']
                if ds not in fit_ids:
                    path = root / 'data/jstis_revision_2026_11_09' / ds / 'attacker/fit.ids.npy'
                    fit_ids[ds] = np.load(path, allow_pickle=False, mmap_mode='r')
                    inputs[str(path.relative_to(root))] = sha(path)
                keep = np.load(mask_dir / 'keep.npy', allow_pickle=False)
                removed = np.load(mask_dir / 'removed_ids.npy', allow_pickle=False)
                poisons = np.load(base / 'attacks' / endpoint['cell'] / 'poison_source_ids.npy',
                                  allow_pickle=False)
                if keep.dtype != np.bool_ or len(keep) != len(fit_ids[ds]):
                    raise ValueError('Removal-mask/source-ID shape differs')
                np.testing.assert_array_equal(np.sort(fit_ids[ds][~keep]), np.sort(removed))
                removed_count = int((~keep).sum())
                poison_removed = int(np.isin(removed, poisons).sum())
                unpoisoned_removed = removed_count - poison_removed
                original = read_json(mask_dir / 'RESULT.json')
                for name, value in (('removed_count', removed_count), ('poison_removed', poison_removed),
                                    ('unpoisoned_removed', unpoisoned_removed)):
                    if original[name] != value:
                        raise ValueError('Removal count differs from the stored scientific record')
                for path in (mask_dir / 'keep.npy', mask_dir / 'removed_ids.npy',
                             mask_dir / 'RESULT.json'):
                    inputs[str(path.relative_to(root))] = sha(path)
                filter_masks += 1
            with np.load(directory / 'scores.npz', allow_pickle=False) as arrays:
                eligible = arrays['clean_original_p'] >= .5
                successful = eligible & (arrays['triggered_p'] < .5)
                paired = successful & (arrays['clean_trigger_p'] >= .5)
                for name, value in (('eligible', eligible), ('successful', successful), ('paired_new', paired)):
                    np.testing.assert_array_equal(arrays[name], value)
                benign_positive = arrays['benign_p'] >= .5
                malware_positive = arrays['original_malware_p'] >= .5
                accuracy = float(np.mean(np.r_[~benign_positive, malware_positive]))
                thresholds = {}
                for detector in result['methods']:
                    calibration = np.sort(arrays['calibration_' + detector])
                    tau = float(calibration[len(calibration) - int(len(calibration) * .01) - 1])
                    if tau != result['methods'][detector]['threshold']:
                        raise ValueError('Fixed Calibration threshold differs from the saved record')
                    thresholds[detector] = tau
                    alerts = arrays['trigger_' + detector] > tau
                    benign_alerts = arrays['benign_' + detector] > tau
                    screen = confirmation[endpoint['cell'], endpoint['label']]
                    rows.append(dict(dataset=endpoint['dataset'], seed=endpoint['seed'],
                        label=endpoint['label'], filter=method, detector=detector,
                        confirmation_pass=bool(screen['strong_and_stealth']),
                        asr=fraction((arrays['triggered_p'] < .5)[eligible]),
                        recall=fraction(alerts[successful]), fpr=fraction(benign_alerts),
                        post_asr=fraction(((arrays['triggered_p'] < .5) & ~alerts)[eligible]),
                        tp=int(alerts[successful].sum()), success_n=int(successful.sum()),
                        fp=int(benign_alerts.sum()), benign_n=len(benign_alerts),
                        accuracy=accuracy, classifier_tpr=fraction(malware_positive),
                        classifier_fpr=fraction(benign_positive), classifier_tp=int(malware_positive.sum()),
                        classifier_malware_n=len(malware_positive), classifier_fp=int(benign_positive.sum()),
                        classifier_benign_n=len(benign_positive), removed_count=removed_count,
                        poison_removed=poison_removed, unpoisoned_removed=unpoisoned_removed))
                if method == 'unfiltered' and endpoint['label'] in ('asr_only', 'vmc_aware', 'reduced_oracle'):
                    intersections[endpoint['cell'], endpoint['label']] = dict(
                        ids=arrays['malware_ids'].copy(), successful=successful.copy(),
                        scores={d: arrays['trigger_' + d].copy() for d in result['methods']},
                        thresholds=thresholds)
            score_variants += 1
    for cell in dict.fromkeys(e['cell'] for e in registry):
        for left, right in PAIRS:
            a = intersections.get((cell, left)); b = intersections.get((cell, right))
            if a is None or b is None:
                continue
            np.testing.assert_array_equal(a['ids'], b['ids'])
            mask = a['successful'] & b['successful']
            for detector in a['scores']:
                common.append(dict(cell=cell, left=left, right=right, method=detector, n=int(mask.sum()),
                    left_tp=int(((a['scores'][detector] > a['thresholds'][detector]) & mask).sum()),
                    right_tp=int(((b['scores'][detector] > b['thresholds'][detector]) & mask).sum())))
    keys = sorted(set((r['dataset'], r['label'], r['filter'], r['detector']) for r in rows))
    for key in keys:
        group = [r for r in rows if tuple(r[k] for k in ('dataset', 'label', 'filter', 'detector')) == key]
        entry = dict(zip(('dataset', 'label', 'filter', 'detector'), key))
        entry.update(completed_seeds=len(group),
                     confirmation_pass_seeds=sum(r['confirmation_pass'] for r in group),
                     aggregation_scope='all Search-selected logical endpoints; Confirmation failures retained')
        for metric in METRICS:
            values = [r[metric] for r in group if r[metric] is not None]
            entry[metric + '_mean'] = float(np.mean(values)) if values else None
            entry[metric + '_sample_sd'] = float(np.std(values, ddof=1)) if len(values) > 1 else None
            entry[metric + '_defined_seeds'] = len(values)
        summaries.append(entry)
    return rows, summaries, common, dict(score_variants=score_variants, filter_masks=filter_masks,
                                       input_sha256=inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path, default=Path(__file__).resolve().parents[2],
                        help='Five-seed artifact directory containing research/, data/ and outputs/')
    parser.add_argument('--output', type=Path, required=True, help='New analysis directory; must not exist')
    args = parser.parse_args()
    root = args.artifact_root.resolve(strict=True)
    output = args.output.resolve()
    base = root / 'outputs/jstis_self_service_2026_11_26/independent_completion'
    if output.exists() or output.is_relative_to(base):
        parser.error('Use a new output directory outside the immutable study namespace')
    rows, summary, common, provenance = analyze(root)
    output.mkdir(parents=True, exist_ok=False)
    for name, values in (('per_seed.csv', rows), ('summary.csv', summary), ('common_success.csv', common)):
        write_csv(output / name, values)
    provenance.update(analysis='Reaggregation of existing saved predictions and removal masks',
                      model_training=False, model_prediction=False, pe_execution=False,
                      metric_rows=len(rows), summary_groups=len(summary), common_success_rows=len(common),
                      script_sha256=sha(Path(__file__)),
                      files={name: sha(output / name) for name in ('per_seed.csv', 'summary.csv', 'common_success.csv')})
    (output / 'analysis.json').write_text(json.dumps(provenance, indent=2), encoding='utf8')
    print(json.dumps({k: provenance[k] for k in ('score_variants', 'filter_masks', 'metric_rows',
                                                 'summary_groups', 'common_success_rows')}))


if __name__ == '__main__':
    main()
