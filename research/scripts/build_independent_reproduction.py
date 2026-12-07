"""Allowlisted source package; final mode additionally requires audited evidence."""
import argparse,hashlib,json,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'research/src'))
from xsentinel.utils import read_json,write_json,sha256
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'
SCRIPTS=('run_independent_attacks.py','run_independent_matrix.py','run_independent_filters.py',
         'evaluate_independent_study.py','audit_independent_results.py','prepare_independent_study.py',
         'prepare_jstis_role_manifest.py','materialize_jstis_attacker.py','audit_research_release.py',
         'audit_independent_triggers.py','probe_benign_extractor_parity.py','prepare_independent_paper.py',
         'watch_independent_study.ps1','build_independent_reproduction.py','verify_independent_package.py',
         'assemble_independent_article.py','build_ieee_word.py','manuscript_math.py','manuscript_bibliography.py',
         'render_manuscript_word.py','export_manuscript_pdf.ps1','export_independent_details.py',
         'run_independent_evaluation_once.py','resume_independent_filters_when_ready.py',
         'qa_independent_reproduction.py','final_article_narrative.py','render_research_pdf.py')
TESTS=('test_independent_filters.py','test_independent_study.py','test_independent_pipeline.py',
       'test_independent_evaluation.py','test_trigger_invariants.py','test_article_release_guards.py')
README='''# Independent study reproduction package

This package preserves the workspace layout: `research/src`, `research/scripts`,
`research/tests` and scientific outputs under `outputs/`. Use the recorded
Python3.12scientific runtime, not the V3 platform environment. No PE is executed
by the software smoke tests. No database, web service or deployment is needed.

## Software smoke test

From the extracted root, verify every bundled manifest hash first:

```powershell
py -3.12 research/scripts/verify_independent_package.py --root .
```

For a FINAL_SAVED_EVIDENCE package, after installing the pinned scientific
dependencies, add `--scores` to independently recompute saved score counts,
pointwise intervals, strict Calibration thresholds and canonical CSV rates.
This requires no original corpus or model weights. It checks saved evidence
consistency, not independent model execution or training reproduction.

From the extracted package root, create an isolated environment with Python3.12,
then install the exact dependencies in `research/requirements-lock.txt`.
On Windows:

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r research/requirements-lock.txt
Set-Location research
../.venv/Scripts/python.exe -m pytest tests/test_independent_filters.py tests/test_independent_study.py tests/test_independent_pipeline.py tests/test_independent_evaluation.py tests/test_trigger_invariants.py tests/test_article_release_guards.py -q
```

On Linux the interpreter is `.venv/bin/python`; dependency availability remains
platform-specific. The original experiments ran on Windows; do not call the
Windows-only orchestration Linux-validated. Software tests use synthetic arrays,
inert headers and temporary paths; passing them is not an effectiveness result.

## Data and expensive scientific execution

This package does not bundle raw corpora, private malware, huge Fit feature
arrays or model weights. Stage1 metadata manifests/IDs and saved evidence hashes
identify inputs; acquire the public dataset version and reconstruct arrays with
the exact schema, order, labels, dtype and SHA256. Missing arrays must be restored
to their declared identities; do not substitute newly sampled data and call it a
reproduction. The Fit/Selection/Search pools are historically reused. Fresh roles
do not imply temporal/family independence. Seven-role metadata does not replace
the actual source arrays or prove functionality of malware.

First use `FORMAL_REGISTRY.json` and archived protocol locks to verify code/pool
identity. The historical exclusion ledger and source datasets are external
prerequisites for rerunning allocation from scratch. If unavailable, validation
scope is saved-evidence consistency plus software tests, not full scientific
reproduction. Manifests intentionally retain scientific source hashes; missing
external artifacts are not silently accepted as PASS.

The `*_STATUS.json` files are observations, not completion proof. Completion
requires seals and auditor evidence. The pipeline is serial: all attacks locked,
Confirmation without reselection, all filters/models locked, Final, audit.
Final evaluation must not be used to select models, masks or hyperparameters.
An original study namespace is immutable; a new independent reproduction needs
explicitly versioned roles/protocols rather than overwriting the supplied run.

## Package scope

Read `PACKAGE_SCOPE.json`: CODE_PREVIEW contains runnable software but is not the
final evidence release. FINAL_SAVED_EVIDENCE contains audited summaries/scores
and manifests but still requires separately obtained input arrays/model weights
for full training/prediction reruns. No journal submission/acceptance, author
consent, malware-functionality proof or population FPR certification is implied.

## What final evidence verification covers

Final mode bundles original protocol/seal receipts, attack trajectories and
candidate trigger/result records, filter masks/removal receipts, and all160
logical saved-score variants. The verifier recomputes saved counts, pointwise
intervals, strict thresholds, canonical CSV summaries and common-success
contrasts. It checks mask/source-ID/poison-recovery consistency.

`EXTERNAL_ARTIFACTS.json` lists files named by original scientific receipts but
not bundled, with expected SHA256. These omissions are intentional. The original
full seal validator/auditor cannot be rerun without restoring them. Model weights
and feature arrays are absent. Package checks are saved-evidence consistency,
not training/prediction execution or independent attestation. The original audit
wrote PASS before a Windows console-encoding error while printing its output
path; this package does not rewrite its original scientific artifacts.

Authoring helpers are source snapshots, not a self-contained Word renderer.
Canonical documents/templates and the Codex document runtime are external. Use
the separate publication-source package for the final paper. No identifying
operator VM reports, Phuc answers, executables or local session history are
included.
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--mode',choices=('code-preview','final'),required=True);a=p.parse_args()
    out=Path(a.output).resolve();allowed=(ROOT/'output/jstis_independent_completion_2026_11_29').resolve()
    if not out.is_relative_to(allowed) or out.exists() or out.with_suffix('.zip').exists():raise ValueError('Fresh package output required')
    if a.mode=='final':
        audit=read_json(BASE/'audit_final_v1/AUDIT.json')
        if audit['status']!='PASS' or not (BASE/'ALL_FILTERS_LOCKED.json').exists():raise ValueError('Final audit/seals required')
        for name,h in audit['files'].items():
            if sha256(BASE/'audit_final_v1'/name)!=h:raise ValueError('Audited canonical export changed: '+name)
        protocol=read_json(BASE/'EVALUATION_PROTOCOL.json')
        for name,h in protocol['code'].items():
            if sha256(ROOT/name)!=h:raise ValueError('Frozen evaluation source changed: '+name)
        if sha256(BASE/'ALL_FILTERS_LOCKED.json')!=protocol['filter_seal_sha256']:raise ValueError('Filter seal changed')
    out.mkdir(parents=True)
    def copy(src,rel):
        target=out/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
    for src in (ROOT/'research/src').rglob('*'):
        if src.is_file() and '__pycache__' not in src.parts and src.suffix not in ('.pyc','.pyo'):
            copy(src,src.relative_to(ROOT))
    for name in SCRIPTS:copy(ROOT/'research/scripts'/name,'research/scripts/'+name)
    for name in TESTS:copy(ROOT/'research/tests'/name,'research/tests/'+name)
    for name in ('pyproject.toml','requirements-lock.txt'):copy(ROOT/'research'/name,'research/'+name)
    copy(ROOT/'research/configs/primary_execution.json','research/configs/primary_execution.json')
    for name in ('FORMAL_REGISTRY.json','ENDPOINTS.json','ALL_ATTACKS_LOCKED.json','FILTER_PROTOCOL.json','CONFIRMATION_SCREENS.json'):
        if (BASE/name).exists():copy(BASE/name,'study_manifests/'+name)
    for name in ('EMBER2018.roles.json','EMBER2024.roles.json','COMPLETE.json'):
        copy(BASE/'metadata'/name,'study_manifests/metadata/'+name)
    for ds in ('EMBER2018','EMBER2024'):
        source=ROOT/'data/jstis_revision_2026_11_09'/ds/'attacker'
        copy(source/'COMPLETE.json','study_manifests/'+ds+'/attacker_COMPLETE.json')
        for role in ('fit','selection','development'):
            for kind in ('ids','y'):copy(source/(role+'.'+kind+'.npy'),'study_manifests/'+ds+'/'+role+'.'+kind+'.npy')
    if a.mode=='final':
        for src in (BASE/'audit_final_v1').iterdir():
            if src.is_file():
                copy(src,'audited_export/'+src.name)
                copy(src,src.relative_to(ROOT))
        for src in (BASE/'evaluations').rglob('*'):
            if src.is_file() and src.name in ('RESULTS.json','scores.npz','score.lock.json','NO_VALID_ATTACK.json','REUSED_FROM.json'):
                copy(src,src.relative_to(ROOT))
        for name in ('ALL_FILTERS_LOCKED.json','EVALUATION_PROTOCOL.json'):copy(BASE/name,'study_manifests/'+name)
        # Preserve original scientific paths, while explicitly listing omitted
        # models/feature arrays rather than silently validating partial seals.
        for name in ('FORMAL_REGISTRY.json','ENDPOINTS.json','ALL_ATTACKS_LOCKED.json','FILTER_PROTOCOL.json',
                     'CONFIRMATION_SCREENS.json','ALL_FILTERS_LOCKED.json','EVALUATION_PROTOCOL.json','EVALUATION_LAUNCH_CODE.json'):
            copy(BASE/name,(BASE/name).relative_to(ROOT))
        for name in ('COMPLETE.json','EMBER2018.roles.json','EMBER2024.roles.json'):
            src=BASE/'metadata'/name;copy(src,src.relative_to(ROOT))
        for src in (BASE/'attacks').rglob('*'):
            if src.is_file() and src.name in ('protocol.lock.json','ATTACKS_LOCKED.json','static_control.json',
                'asr_only.json','vmc_aware.json','reduced_oracle.json','asr_only.trajectory.jsonl',
                'vmc_aware.trajectory.jsonl','reduced_oracle.trajectory.jsonl','poison_source_ids.npy',
                'objective_ids.npy','result.json','trigger.json','poisoned.training.json','clean.training.json','behavioral.training.json'):
                copy(src,src.relative_to(ROOT))
        for src in (BASE/'filters').rglob('*'):
            if src.is_file() and src.name in ('RESULT.json','keep.npy','removed_ids.npy','mask.lock.json',
                'training_data.lock.json','model.training.json','selection.npz','endpoint.lock.json','RESOURCE_PROFILE.json'):
                copy(src,src.relative_to(ROOT))
        for ds in ('EMBER2018','EMBER2024'):
            attacker=ROOT/'data/jstis_revision_2026_11_09'/ds/'attacker'
            copy(attacker/'COMPLETE.json',(attacker/'COMPLETE.json').relative_to(ROOT))
            for role in ('fit','selection','development'):
                for kind in ('ids','y'):
                    src=attacker/(role+'.'+kind+'.npy');copy(src,src.relative_to(ROOT))
            for phase in ('oracle','confirmation','final'):
                for src in (BASE/'data'/ds/phase).iterdir():
                    if src.is_file() and (src.name in ('COMPLETE.json','materializer_source.py') or src.name.endswith(('.ids.npy','.y.npy'))):
                        copy(src,src.relative_to(ROOT))
        external={}
        for name,h in read_json(BASE/'metadata/COMPLETE.json')['files'].items():
            rel=(BASE/'metadata'/name).relative_to(ROOT)
            if not (out/rel).is_file():external[rel.as_posix()]=h
        for seal in ('ALL_ATTACKS_LOCKED.json','ALL_FILTERS_LOCKED.json'):
            for name,h in read_json(BASE/seal)['files'].items():
                rel=(BASE/name).relative_to(ROOT)
                if not (out/rel).is_file():external[rel.as_posix()]=h
        for ds in ('EMBER2018','EMBER2024'):
            attacker=ROOT/'data/jstis_revision_2026_11_09'/ds/'attacker'
            for name,h in read_json(attacker/'COMPLETE.json')['array_sha256'].items():
                rel=(attacker/name).relative_to(ROOT)
                if not (out/rel).is_file():external[rel.as_posix()]=h
            for phase in ('oracle','confirmation','final'):
                directory=BASE/'data'/ds/phase
                for name,h in read_json(directory/'COMPLETE.json')['files'].items():
                    rel=(directory/name).relative_to(ROOT)
                    if not (out/rel).is_file():external[rel.as_posix()]=h
        write_json(out/'EXTERNAL_ARTIFACTS.json',dict(scope='Expected identities from original receipts; omitted files were not independently executed by package QA',files=external))
    (out/'README.md').write_text(README,encoding='utf8')
    write_json(out/'PACKAGE_SCOPE.json',dict(status='CODE_PREVIEW' if a.mode=='code-preview' else 'FINAL_SAVED_EVIDENCE',
        full_training_data_bundled=False,model_weights_bundled=False,
        full_scientific_reproduction_validated=False,software_smoke_test='Run on extracted copy; see external QA receipt',
        exclusions=['Raw corpus','PE executables','credentials','database dumps','scratch arrays','Git history','Operator-identifying VM reports']))
    files={src.relative_to(out).as_posix():sha256(src) for src in out.rglob('*') if src.is_file()}
    write_json(out/'PACKAGE_MANIFEST.json',dict(files=files,builder_sha256=sha256(__file__),mode=a.mode))
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for src in out.rglob('*'):
            if src.is_file():z.write(src,out.name+'/'+src.relative_to(out).as_posix())
    archive.with_suffix('.zip.sha256').write_text(sha256(archive)+'  '+archive.name+'\n',encoding='utf8')
    print(json.dumps(dict(status='BUILT',mode=a.mode,files=len(files),bytes=archive.stat().st_size,sha256=sha256(archive))))


if __name__=='__main__':main()
