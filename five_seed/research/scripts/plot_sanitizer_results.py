"""Draw the paper's sanitizer dot plot from existing per-seed results.

Only result visualization is performed; no manuscript, model or PE is created.
"""
import argparse
import csv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path, default=Path(__file__).resolve().parents[2],
                        help='Five-seed artifact directory containing outputs/')
    parser.add_argument('--output', type=Path, required=True, help='New plot directory; must not exist')
    args = parser.parse_args()
    root = args.artifact_root.resolve(strict=True)
    output = args.output.resolve()
    base = root / 'outputs/jstis_self_service_2026_11_26/independent_completion'
    if output.exists() or output.is_relative_to(base):
        parser.error('Use a new output directory outside the immutable study namespace')
    source = root / 'outputs/jstis_self_service_2026_11_26/independent_completion/audit_final_v1/per_seed.csv'
    with source.open(encoding='utf8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    filters = ['unfiltered', 'random', 'if32', 'spectral_shap', 'spectral_leaf', 'ac_shap', 'ac_leaf']
    seeds = [17, 29, 43, 59, 71]
    labels = ['None', 'Random', 'IF32', 'Spectral\nSHAP', 'Spectral\nleaf', 'AC\nSHAP', 'AC\nleaf']
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True, sharey=True)
    display = []
    for i, dataset in enumerate(['EMBER2018', 'EMBER2024']):
        for j, arm in enumerate(['static', 'reduced_oracle']):
            ax = axes[i, j]
            ax.axvspan(4.5, 6.5, color='.94', zorder=0)
            for k, seed in enumerate(seeds):
                group = {r['filter']: r for r in rows if r['dataset'] == dataset and r['label'] == arm
                         and int(r['seed']) == seed and r['detector'] == 'X_primary_reduced'}
                if set(group) != set(filters):
                    raise ValueError('Missing or unexpected sanitizer configuration')
                ax.scatter(np.arange(7) + (k - 2) * .075,
                           [100 * float(group[f]['asr']) for f in filters],
                           s=18, label=str(seed), zorder=3)
                display.extend(group.values())
            ax.set_title(dataset + ' / ' + ('Static initializer' if arm == 'static' else 'Reduced-oracle'), fontsize=10)
            ax.set_ylim(-3, 103)
            ax.set_xticks(range(7), labels, fontsize=8)
            ax.grid(axis='y', alpha=.2)
            if j == 0:
                ax.set_ylabel('Classifier ASR (%)')
    axes[0, 1].legend(title='Seed', fontsize=7, title_fontsize=8)
    fig.suptitle('Sanitizer outcomes by seed; shaded AC columns use variable removal budgets', fontsize=10)
    fig.tight_layout()
    output.mkdir(parents=True, exist_ok=False)
    fig.savefig(output / 'Fig2_sanitizer_dotplot.png', dpi=220)
    plt.close(fig)
    with (output / 'Fig2_source.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=display[0].keys())
        writer.writeheader()
        writer.writerows(display)
    print('Wrote Fig2_sanitizer_dotplot.png and Fig2_source.csv')


if __name__ == '__main__':
    main()
