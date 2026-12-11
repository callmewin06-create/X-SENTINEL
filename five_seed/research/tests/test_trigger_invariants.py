import importlib.util
from pathlib import Path
import pytest
from xsentinel.schema import get_schema,V2_PRIMARY,V3_PRIMARY
from xsentinel.revision.trigger_invariants import audit_trigger,audit_inventory


def trigger(version=V2_PRIMARY, **targets):
    s=get_schema(version)
    return dict(schema_version=version,schema_sha256=s.fingerprint,
                indices=[s.names.index(k) for k in targets],values=list(targets.values()))


@pytest.mark.parametrize('version',[V2_PRIMARY,V3_PRIMARY])
def test_targeted_size_and_section_contradiction(version):
    t=trigger(version, **{'general.size':2495,'section.num_zero_size_sections':82})
    r=audit_trigger(t)
    assert r['status']=='HARD_CONTRADICTION'
    assert any(x['rule']=='section_table_floor' and x['status']=='HARD_CONTRADICTION' for x in r['rules'])


def test_absent_total_is_not_invented_and_hash_is_not_impossibility():
    s=get_schema(V2_PRIMARY);j=next(i for i,v in enumerate(s.types) if v=='hash_bucket')
    r=audit_trigger(dict(schema_version=V2_PRIMARY,indices=[j],values=[-1.0]))
    assert r['status']=='UNRESOLVED_REALIZATION'
    assert not any(x['status']=='HARD_CONTRADICTION' for x in r['rules'])
    assert any(x['status']=='NOT_APPLICABLE' for x in r['rules'])


def test_consistent_target_is_not_feasibility_certificate():
    r=audit_trigger(trigger(**{'general.size':4096,'section.num_sections':12,'section.num_zero_size_sections':2}))
    assert r['status']=='NO_CONTRADICTION_FOUND'
    assert 'not feasibility' in r['interpretation']


def test_subset_over_total_and_loader_limit():
    assert audit_trigger(trigger(**{'section.num_sections':3,'section.num_write_sections':5}))['status']=='HARD_CONTRADICTION'
    assert audit_trigger(trigger(V3_PRIMARY,**{'header.coff.number_of_sections':117}))['status']=='HARD_CONTRADICTION'


def test_canonicalization_and_union_count():
    t=trigger(**{'general.size':4096,'section.num_sections':2})
    reverse=t|dict(indices=t['indices'][::-1],values=t['values'][::-1])
    assert audit_trigger(t)['fingerprint']==audit_trigger(reverse)['fingerprint']
    rows=[dict(group='test',dataset='EMBER2018',endpoint=str(i),trigger=x) for i,x in enumerate([t,reverse])]
    r=audit_inventory(rows)
    assert r['endpoint_count']==2 and r['unique_spec_count']==1


def test_invalid_targets_fail_closed():
    t=trigger(**{'general.size':100})
    for invalid in [t|dict(indices=[616,616],values=[1,2]),t|dict(schema_sha256='bad'),
                    t|dict(values=[float('nan')]),t|dict(indices=[-1])]:
        with pytest.raises(ValueError):audit_trigger(invalid)


def test_rounded_timestamp_is_not_integer_range_failure():
    r=audit_trigger(trigger(**{'header.coff.timestamp':4294967295}))
    assert r['status']!='HARD_CONTRADICTION'


def test_explicit_failed_parse_does_not_get_image_contradiction():
    r=audit_trigger(trigger(V3_PRIMARY,**{'general.is_pe':0,'section.num_sections':200}))
    assert r['status']=='UNRESOLVED_REALIZATION'
    assert not any(x['status']=='HARD_CONTRADICTION' for x in r['rules'])


def load_cli():
    p=Path(__file__).resolve().parents[1]/'scripts/audit_research_release.py'
    spec=importlib.util.spec_from_file_location('audit_cli',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m


def test_output_collision_and_escape_protection(tmp_path):
    cli=load_cli();s=tmp_path/'research';s.mkdir();a=tmp_path
    with pytest.raises(ValueError):cli.output_path(s/'bad',s,a)
    with pytest.raises(ValueError):cli.output_path(a/'data'/'bad',s,a)
    existing=a/'existing';existing.mkdir()
    with pytest.raises(FileExistsError):cli.output_path(existing,s,a)


def test_missing_input_does_not_pass_preflight(tmp_path):
    report=load_cli().preflight(tmp_path,tmp_path)
    assert report['status']=='FAIL'
    assert any('Missing required input' in e for e in report['errors'])


def test_partial_inventory_emits_fail_report(tmp_path,monkeypatch):
    import json
    cli=load_cli();source=Path(__file__).resolve().parents[1]
    monkeypatch.setattr(cli,'preflight',lambda *a:dict(status='PASS'))
    out=tmp_path/'new_report'
    assert cli.main(['--source-root',str(source),'--artifact-root',str(tmp_path),
                     '--output',str(out),'--mode','trigger-invariants'])==1
    assert json.loads((out/'REPORT.json').read_text())['status']=='FAIL'


def test_manifest_escape_is_rejected(tmp_path):
    from xsentinel.revision.saved_evidence_audit import verify_saved
    import json
    base=tmp_path/'outputs/jstis_revision_2026_11_09/followup';base.mkdir(parents=True)
    # Early fail: missing global lock must never yield a PASS report.
    with pytest.raises(FileNotFoundError):verify_saved(tmp_path,tmp_path)
    (base/'GLOBAL_ATTACKS_LOCK.json').write_text(json.dumps(dict(status='ALL_ATTACKS_LOCKED_BEFORE_HELDOUT')))
    (base/'summary').mkdir();(base/'summary/all_attempts.csv').write_text('dataset,seed,kind,label\n')
    parent=base.parent
    (parent/'completed_audit').mkdir();(parent/'completed_audit/VERIFIED_RESULTS.json').write_text('{}')
    (parent/'cache_audit').mkdir()
    (parent/'cache_audit/PRIMARY_BEFORE.json').write_text(json.dumps([dict(path='../outside',sha256='bad')]))
    with pytest.raises(ValueError,match='escapes'):
        verify_saved(tmp_path,tmp_path)
