"""Read-only audit of the text-only Phuc return against the sent v2 package.

Uses trusted local validation code. Never executes code or binaries from a ZIP.
"""
import argparse,collections,csv,hashlib,json,sys,zipfile
from pathlib import Path,PurePosixPath

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/scripts/phuc_vm_handoff'))
import handoff


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def csv_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def audit(archive,source):
    with zipfile.ZipFile(archive) as z:
        names=[i.filename for i in z.infolist()]
        if len(set(names))!=len(names):raise ValueError('Duplicate ZIP names')
        if z.testzip():raise ValueError('ZIP CRC failed')
        for item in z.infolist():
            path=PurePosixPath(item.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in item.filename or ':' in item.filename:raise ValueError('Unsafe ZIP path')
            if (item.external_attr>>16)&0o170000==0o120000:raise ValueError('ZIP symlink')
            if path.suffix not in ('.json','.csv','.txt','.log') or item.file_size>5_000_000:raise ValueError('Non-intake content')
            if z.read(item.filename)!=(source/item.filename).read_bytes():raise ValueError('Extracted bytes differ')
    manifest=read(source/'RETURN_MANIFEST.json');actual={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    if actual!=set(manifest['files'])|{'RETURN_MANIFEST.json'}:raise ValueError('Unlisted or missing return file')
    for name,h in manifest['files'].items():
        if sha(handoff.relative_file(source,name))!=h:raise ValueError('Return hash mismatch: '+name)
    expected=ROOT/'output/phuc_vm_handoff_2026_11_28/PHUC_M8_VM_HANDOFF_2026_11_28_v2/PACKAGE_MANIFEST.json'
    if expected.read_bytes()!=(source/'PACKAGE_SOURCE_MANIFEST.json').read_bytes():raise ValueError('Wrong sent-package provenance')
    receipt=read(source/'HANDOFF_RECEIPT.json')
    if sha(Path(handoff.__file__))!=receipt['script_sha256']:raise ValueError('Local validator differs from receipt')
    validation=handoff.validate(source)
    if validation!=read(source/'VALIDATION.json'):raise ValueError('Recomputed readiness differs')
    inventory=csv_rows(source/'binary_inventory.csv');cohort=csv_rows(source/'cohort.csv')
    mapping_path=ROOT/'research/M8_REVISED_AUDIT_RESPONSE_PACKAGE/BODMAS_16_PROVENANCE_MAPPING.csv'
    mapping={r['current_byte_sha256_disarmed']:r for r in csv_rows(mapping_path)}
    comparisons=[]
    for row in inventory:
        m=mapping.get(row['sha256'])
        if m is None:raise ValueError('Received-byte hash absent from revised historical mapping')
        comparison=dict(relative_path=row['relative_path'],received_byte_sha256=row['sha256'],
            historical_original_hash_in_filename=m['original_sha256_filename'],
            byte_size_matches=int(row['bytes'])==int(m['file_bytes']),machine_matches=row['machine']==m['machine_field'],
            filename_matches=Path(row['relative_path']).stem==m['original_sha256_filename'],
            received_bytes_are_original=False)
        if not all(comparison[k] for k in ('byte_size_matches','machine_matches','filename_matches')):raise ValueError('Inventory mapping mismatch')
        comparisons.append(comparison)
    return dict(status='PASS_INTEGRITY_'+validation['status'],archive_sha256=sha(archive),auditor_sha256=sha(Path(__file__)),
        return_manifest_hashes_checked=len(manifest['files']),return_manifest_all_match=True,package_source_matches_sent_v2=True,
        local_validator_matches_return=True,validation=validation,
        inventory=dict(records=len(inventory),unique_byte_hashes=len({r['sha256'] for r in inventory}),
            header_statuses=dict(collections.Counter(r['static_status'] for r in inventory)),machine_values=dict(collections.Counter(r['machine'] for r in inventory))),
        cohort=dict(records=len(cohort),states=dict(collections.Counter(r['data_state'] for r in cohort)),
            roles=dict(collections.Counter(r['split_role'] for r in cohort)),function_states=dict(collections.Counter(r['original_function_status'] for r in cohort)),
            oracle_evidence_paths=sum(bool(r['original_evidence_path']) for r in cohort)),
        mapping_matches=len(comparisons),mapping_checks=comparisons,
        field_semantics='cohort.original_sha256 stores the received DISARMED byte hash, not the original hash encoded in the filename',
        source_hashes={**{'return/'+n:sha(source/n) for n in sorted(actual)},'revised_historical_mapping':sha(mapping_path),'trusted_validator':sha(Path(handoff.__file__))},
        raw_original_bytes_verified=False,received_binary_bytes_rehashed_locally=False,family_labels_independently_verified=False,
        claimed_isolation_independently_verified=False,malware_samples_executed=False,
        m8_complete=False,binary_backdoor_asr=None,binary_detector_recall=None,
        accepted_use='Operator-reported corpus availability and blocker provenance; not a functionality or binary-backdoor result')


def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Fresh output required')
    result=audit(a.archive.resolve(),a.source.resolve());a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:result[k] for k in ('status','return_manifest_hashes_checked','mapping_matches','m8_complete')}))


if __name__=='__main__':main()
