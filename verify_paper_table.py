"""Check Table III against saved fixed-threshold records; no models are run."""
from pathlib import Path
from statistics import mean
import csv
import json
import sys
import xml.etree.ElementTree as ET
import zipfile

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
with zipfile.ZipFile(root / 'paper/X_SENTINEL_paper.docx') as archive:
    document = ET.fromstring(archive.read('word/document.xml'))
ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
table = document.findall('w:body/w:tbl', ns)[12]
records = list(csv.DictReader((root / 'historical/analysis/fixed_threshold_per_run.csv').open(encoding='utf8')))
methods = {'VMC': 'M3_view_mass', 'Reduced': 'X_primary_reduced', 'Full': 'X_primary_full', 'TADR': 'TADR'}
cohort = None
checked = []
for row in table.findall('w:tr', ns)[1:]:
    cells = [''.join(t.text or '' for t in c.findall('.//w:t', ns)) for c in row.findall('w:tc', ns)]
    cohort = cells[0] or cohort
    dataset, label = cohort.split(' ', 1)
    subset = [r for r in records if r['dataset'] == dataset and r['method'] == methods[cells[1]]
              and r['confirmed'].lower() == 'true' and r['cohort'] == ('cross' if label == 'Cross' else 'restricted')]
    expected = [str(len(subset))] + [f'{100 * mean(float(r[k]) for r in subset):.2f}' for k in ('recall', 'fpr', 'post_asr')]
    assert cells[2:] == expected, (cohort, cells[1], cells[2:], expected)
    checked.append({'cohort': cohort, 'method': cells[1], 'runs': len(subset), 'values': expected[1:]})
assert len(checked) == 10
print(json.dumps({'status': 'PASS', 'table_rows_checked': len(checked), 'new_experiments': False, 'rows': checked}, indent=2))
