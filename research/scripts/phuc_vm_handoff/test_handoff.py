"""Inert header tests only. No executable is ever launched."""
import csv
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
import handoff as h


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='phuc_handoff_');self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.samples=self.base/'samples';self.samples.mkdir()
        data=bytearray(512);data[:2]=b'MZ';struct.pack_into('<I',data,0x3c,128)
        data[128:132]=b'PE\0\0';struct.pack_into('<H',data,132,0x8664)
        struct.pack_into('<H',data,148,240);struct.pack_into('<H',data,152,0x20b)
        struct.pack_into('<I',data,260,16);(self.samples/'inert.exe').write_bytes(data)

    def report(self):
        out=self.base/'report space \u1eabu';h.init(self.samples,out);return out

    def update(self,out,changes):
        rows=h.read_csv(out/'cohort.csv');rows[0].update(changes)
        with (out/'cohort.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=h.FIELDS);w.writeheader();w.writerows(rows)
        return rows[0]

    def test_incomplete_return_and_manifest_hashes(self):
        out=self.report();self.assertEqual(h.validate(out)['status'],'RETURNABLE_INCOMPLETE')
        dest=self.base/'return.zip';h.pack(out,dest)
        with zipfile.ZipFile(dest) as z:
            m=json.loads(z.read('RETURN_MANIFEST.json'))
            for name,digest in m['files'].items():self.assertEqual(h.hashlib.sha256(z.read(name)).hexdigest(),digest)
            self.assertFalse(json.loads(z.read('VALIDATION.json'))['m8_complete'])
            self.assertFalse(any(n.endswith('.exe') for n in z.namelist()))
        with self.assertRaises(FileExistsError):h.pack(out,dest)

    def test_empty_and_corrupt_corpus_keeps_blockers(self):
        (self.samples/'inert.exe').unlink();out=self.report()
        self.assertEqual(h.validate(out)['inventory_rows'],0);h.pack(out,self.base/'empty.zip')
        (self.samples/'bad.exe').write_bytes(b'MZ');out2=self.base/'bad-report';h.init(self.samples,out2)
        r=h.validate(out2);self.assertEqual(r['inventory_rows'],1)
        self.assertTrue(any('static inventory error' in x for x in r['issues']))

    def test_path_and_unexpected_binary_guards(self):
        with self.assertRaises(ValueError):h.init(self.samples,self.samples/'output')
        out=self.report()
        with self.assertRaises(FileExistsError):h.init(self.samples,out)
        with self.assertRaises(ValueError):h.pack(out,out/'return.zip')
        (out/'hidden.exe').write_bytes(b'MZ')
        with self.assertRaises(ValueError):h.pack(out,self.base/'return.zip')

    def test_original_inventory_tampering_and_fake_pass(self):
        out=self.report();self.update(out,dict(original_function_status='PASS'))
        self.assertTrue(any('PASS lacks evidence' in x for x in h.validate(out)['issues']))
        with (out/'binary_inventory.csv').open('a',encoding='utf-8') as f:f.write('\n')
        self.assertTrue(any('inventory report changed' in x for x in h.validate(out)['issues']))
        with self.assertRaises(ValueError):h.pack(out,self.base/'tampered.zip')

    def test_package_hashes_unlisted_and_escape(self):
        root=self.base/'package';root.mkdir();(root/'README.txt').write_text('package',encoding='utf-8')
        manifest={'files':{'README.txt':h.sha(root/'README.txt')}};h.write_json(root/'PACKAGE_MANIFEST.json',manifest)
        h.verify_package(root);(root/'README.txt').write_text('tampered',encoding='utf-8')
        with self.assertRaises(ValueError):h.verify_package(root)
        manifest['files']['README.txt']=h.sha(root/'README.txt');h.write_json(root/'PACKAGE_MANIFEST.json',manifest)
        (root/'unlisted.txt').write_text('extra',encoding='utf-8')
        with self.assertRaises(ValueError):h.verify_package(root)
        manifest['files']={'../escape': '0'*64};h.write_json(root/'PACKAGE_MANIFEST.json',manifest)
        with self.assertRaises(ValueError):h.verify_package(root)

    def test_process_alive_is_not_functional_evidence_and_raw_log_tampering(self):
        out=self.report();row=self.update(out,dict(label='malware',label_source='operator supplied lab provenance',
            data_state='ORIGINAL_UNALTERED',split_role='development',oracle_id='oracle1',
            oracle_description='Check documented sample-specific observable effect',original_function_status='PASS',
            original_evidence_path='evidence/original.json'))
        log=out/'evidence/raw.txt';log.write_text('observed result: marker created',encoding='utf-8')
        e=dict(schema_version='phuc-original-function-v1',sample_id=row['sample_id'],
            original_sha256=row['original_sha256'],oracle_id='oracle1',oracle_version='1',
            oracle_rationale='Documented expected sample-specific behavior in the agreed fixture.',
            runtime=dict(os='test VM',engine='Windows',version='test'),
            checks=[dict(name='observed effect',criterion_kind='process_alive',expected=True,observed=True,passed=True)],
            raw_logs=[dict(path='evidence/raw.txt',sha256=h.sha(log))],
            claims_scope='sample-specific original functionality only')
        h.write_json(out/'evidence/original.json',e)
        r=h.validate(out);self.assertTrue(any('behavior criterion required' in x for x in r['issues']))
        e['checks'][0]['criterion_kind']='file_effect';h.write_json(out/'evidence/original.json',e)
        self.assertEqual(h.validate(out)['structurally_ready_rows'],1)
        # A failed observation and its own harness/logs remain returnable.
        self.update(out,dict(original_function_status='FAIL'))
        source=out/'evidence/oracle.py';source.write_text('# operator supplied oracle source\n',encoding='utf-8')
        e.update(oracle_source_path='evidence/oracle.py',oracle_source_sha256=h.sha(source))
        e['checks'][0].update(observed=False,passed=False);h.write_json(out/'evidence/original.json',e)
        (out/'evidence/self_test.log').write_text('software self test failed\n',encoding='utf-8')
        h.pack(out,self.base/'failed-observation.zip')
        with zipfile.ZipFile(self.base/'failed-observation.zip') as z:
            self.assertIn('evidence/raw.txt',z.namelist());self.assertIn('evidence/oracle.py',z.namelist())
            self.assertIn('evidence/self_test.log',z.namelist())
            self.assertFalse(json.loads(z.read('VALIDATION.json'))['m8_complete'])
        log.write_text('tampered',encoding='utf-8')
        self.assertTrue(any('raw log hash mismatch' in x for x in h.validate(out)['issues']))

    def test_symlink_refused_when_supported(self):
        out=self.report();link=out/'evidence/link.txt'
        try:link.symlink_to(out/'cohort.csv')
        except OSError:self.skipTest('Symlink privilege unavailable')
        with self.assertRaises(ValueError):h.pack(out,self.base/'return.zip')


if __name__=='__main__':unittest.main(verbosity=2)
