"""Necessary PE constraints on locked vector targets; never executes a PE.

Unspecified coordinates are unknown. Hash targets and coupled edits alone are
not impossibility proofs. Counts refer to conforming Windows images with
faithfully parsed raw section/file-size coordinates, not arbitrary parser output.
"""
import hashlib
import json
import math
from collections import Counter
import numpy as np
from xsentinel.schema import get_schema, V2_PRIMARY, V3_PRIMARY


def audit_trigger(trigger):
    schema = get_schema(trigger['schema_version'])
    if trigger.get('schema_sha256', schema.fingerprint) != schema.fingerprint:
        raise ValueError('Schema fingerprint mismatch')
    indices, values = trigger['indices'], trigger['values']
    if not indices or len(indices) != len(values):
        raise ValueError('Nonempty paired targets required')
    pairs = []
    for j, value in zip(indices, values):
        if isinstance(j, bool) or not isinstance(j, int) or not 0 <= j < schema.dim:
            raise ValueError('Invalid coordinate')
        if not math.isfinite(float(value)) or abs(float(value)) > np.finfo(np.float32).max:
            raise ValueError('Nonfinite or unrepresentable value')
        v = float(np.float32(value))
        pairs.append((j, 0.0 if v == 0 else v))
    if len({j for j, v in pairs}) != len(pairs):
        raise ValueError('Duplicate coordinate')
    pairs.sort()
    digest = hashlib.sha256(json.dumps([schema.fingerprint, pairs], separators=(',', ':')).encode()).hexdigest()
    targets = {schema.names[j]: v for j, v in pairs}
    rules = []
    assumptions = ('Conforming Windows PE image; targeted counts and file size '
                   'are faithfully parsed raw coordinates; untargeted fields unknown.')

    def record(rule, fields, status, reason):
        rules.append(dict(rule=rule, status=status, reason=reason,
                          evidence={k: targets[k] for k in fields if k in targets}))

    count_names = ['section.' + n for n in ('num_sections', 'num_zero_size_sections',
        'num_unnamed_sections', 'num_read_and_execute_sections', 'num_write_sections')]
    if schema.version == V3_PRIMARY:
        count_names.append('header.coff.number_of_sections')
    counts = {k: targets[k] for k in count_names if k in targets}
    # Counts relevant to <=96 are exactly representable in float32. Large
    # rounded timestamps and normalized/hash scalars are deliberately excluded.
    valid_counts = {k: v for k, v in counts.items() if v >= 0 and v.is_integer()}
    for k, v in counts.items():
        if k not in valid_counts:
            record('raw_section_count_encoding', [k], 'HARD_CONTRADICTION',
                   'Faithfully parsed section counts must be nonnegative integers')
    totals = {k: v for k, v in valid_counts.items() if k in
              ('section.num_sections', 'header.coff.number_of_sections')}
    for k, v in valid_counts.items():
        record('windows_section_cap', [k], 'HARD_CONTRADICTION' if v > 96 else 'NO_CONTRADICTION_FOUND',
               'A targeted total or subset above 96 exceeds the conforming Windows image section limit')
        for total, n in totals.items():
            if total != k:
                record('section_subset_le_total', [k, total],
                       'HARD_CONTRADICTION' if v > n else 'NO_CONTRADICTION_FOUND',
                       'Targeted section subset/alternate total cannot exceed the targeted total')
    if not counts:
        record('section_constraints', [], 'NOT_APPLICABLE', 'No raw section count targeted')
    size = targets.get('general.size')
    if size is not None and size < 0:
        record('nonnegative_file_size', ['general.size'], 'HARD_CONTRADICTION', 'Raw file size cannot be negative')
    if size is not None and valid_counts:
        # A rounded size is conservatively expanded by one float32 ULP. This
        # avoids false contradictions at a rounding boundary for large files.
        upper = float(np.nextafter(np.float32(size), np.float32(np.inf)))
        for k, n in valid_counts.items():
            record('section_table_floor', ['general.size', k],
                   'HARD_CONTRADICTION' if 40*n > upper else 'NO_CONTRADICTION_FOUND',
                   'Section headers alone require at least 40 bytes per required section; other headers omitted conservatively')
    else:
        record('section_table_floor', ['general.size'], 'NOT_APPLICABLE', 'Both size and section targets required')
    if targets.get('general.is_pe') == 0:
        for rule in rules:
            rule.update(status='NOT_APPLICABLE', reason='Target explicitly specifies is_pe=0; conforming-image assumptions not established')
        record('parse_status', ['general.is_pe'], 'UNRESOLVED_REALIZATION', 'Non-PE/failed-parse vectors require a separate parser-specific analysis')
    inverse = [schema.names[j] for j, v in pairs if schema.types[j] == 'hash_bucket'
               or schema.names[j].startswith(('histogram.', 'byteentropy.'))]
    if inverse:
        record('inverse_construction', inverse, 'UNRESOLVED_REALIZATION',
               'No binary construction supplied; a many-to-one representation does not prove impossibility')
    views = {schema.view_labels[j] for j, v in pairs}
    if len(views) > 1:
        record('cross_view_construction', list(targets), 'UNRESOLVED_REALIZATION',
               'Joint physical realization and collateral changes not established')
    statuses = {r['status'] for r in rules}
    status = ('HARD_CONTRADICTION' if 'HARD_CONTRADICTION' in statuses else
              'UNRESOLVED_REALIZATION' if 'UNRESOLVED_REALIZATION' in statuses else
              'NO_CONTRADICTION_FOUND')
    return dict(fingerprint=digest, schema=schema.version, schema_sha256=schema.fingerprint,
                status=status, assumptions=assumptions, targets=targets, rules=rules,
                interpretation='No-contradiction is not feasibility or functionality certification')


def inventory(root):
    """The archived 54 frozen + 36 static + 12 adaptive logical endpoints."""
    from pathlib import Path
    root = Path(root).resolve()
    def read(p):
        if not p.resolve().is_relative_to(root):
            raise ValueError('Input escapes artifact root')
        return json.loads(p.read_text(encoding='utf8'))
    rows = []
    for ds, version in [('EMBER2018', V2_PRIMARY), ('EMBER2024', V3_PRIMARY)]:
        paths = sorted((root/'outputs/primary'/ds/'protocol_v2').glob('seed_*/*/rate_*/attack.json'))
        if len(paths) != 27:
            raise ValueError(f'Expected 27 frozen endpoints for {ds}; found {len(paths)}')
        for p in paths:
            rows.append(dict(group='frozen', dataset=ds, endpoint=str(p.relative_to(root)), source=p, trigger=read(p)['trigger']))
        for seed in (17, 29, 43):
            cell = root/'outputs/jstis_revision_2026_11_09/attacks_v2'/ds/f'seed_{seed}'
            p = cell/'static_attempts.json'; statics = read(p)
            if len(statics) != 6:
                raise ValueError('Expected six static attempts per cell')
            for item in statics:
                rows.append(dict(group='static', dataset=ds, endpoint=f'{ds}/{seed}/{item["profile"]}/{item["selector"]}', source=p, trigger=item['trigger']))
            for arm in ('asr_only', 'vmc_aware'):
                p = cell/(arm+'.json'); selected = read(p)['selected']
                if selected is None:
                    raise ValueError('Archived inventory expected a selected adaptive winner')
                pairs = selected['trigger']
                rows.append(dict(group='adaptive', dataset=ds, endpoint=f'{ds}/{seed}/{arm}', source=p,
                                 trigger=dict(schema_version=version, indices=[x[0] for x in pairs], values=[x[1] for x in pairs])))
    return rows


def audit_inventory(rows):
    results = []; unique = {}; errors = []
    for row in rows:
        try:
            result = audit_trigger(row['trigger'])
            unique.setdefault(result['fingerprint'], result)
            results.append({k: row[k] for k in ('group', 'dataset', 'endpoint')} | result)
        except (KeyError, ValueError, TypeError) as exc:
            errors.append(dict(endpoint=row['endpoint'], error=str(exc)))
    def counts(items):
        return dict(Counter(x['status'] for x in items))
    flags=[{r['status'] for r in x['rules']} for x in unique.values()]
    overlap=dict(hard_and_unresolved=sum('HARD_CONTRADICTION' in f and 'UNRESOLVED_REALIZATION' in f for f in flags))
    return dict(status='PASS' if not errors else 'FAIL', scope='Static constraints under declared PE/extractor assumptions; no binary execution',
                endpoint_count=len(rows), unique_spec_count=len(unique),
                endpoint_status_counts=counts(results), unique_status_counts=counts(unique.values()),
                unique_category_overlap=overlap,
                rule_unique_counts={rule:sum(any(r['rule']==rule and r['status']=='HARD_CONTRADICTION' for r in x['rules']) for x in unique.values()) for rule in sorted({r['rule'] for x in unique.values() for r in x['rules']})},
                rule_status_counts=dict(Counter(r['status'] for x in unique.values() for r in x['rules'])),
                errors=errors, endpoints=results, unique_specs=list(unique.values()))
