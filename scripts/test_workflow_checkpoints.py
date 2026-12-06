import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import prism_workflow as w
import test_prism_workflow as baseline


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source.prism'
        with baseline.WorkflowTests().archive() as old:
            entries = {name: old.read(name) for name in old.namelist()}
        doc = json.loads(entries['document.json'])
        doc['sheets']['graphs'] = ['g']
        entries['document.json'] = json.dumps(doc).encode()
        entries['graphs/g/sheet.json'] = json.dumps({'title': 'Graph', 'inputDataSets': [{'uid': 'x1'}, {'uid': 'y1'}]}).encode()
        entries['graphs/g/data.bin'] = b'opaque configuration preserved'
        analysis = json.loads(entries['analyses/a/sheet.json'])
        analysis.update(inputDataSets=[{'uid': 'x1'}, {'uid': 'y1'}], inputSheets=[{'uid': 'd1'}])
        entries['analyses/a/sheet.json'] = json.dumps(analysis).encode()
        entries['analyses/a/parameters.json'] = json.dumps({'content': {'experimentalDesign': 'UNPAIRED_T_TEST'}}).encode()
        with zipfile.ZipFile(self.source, 'w') as z:
            for name, value in entries.items():
                z.writestr(name, value)
        self.csv = self.root / 'input.csv'
        self.csv.write_text('A,B\n1.123456789012345,9\n2,10\n', encoding='utf-8')
        self.spec = self.root / 'job.json'
        self.spec.write_text(json.dumps({'project': 'source.prism',
            'tables': [{'table': {'id': 'd1'}, 'input': 'input.csv', 'paired': False}],
            'graphs': [{'id': 'g'}], 'results': [{'analysis': {'id': 'a'}, 'page': {'id': 'p'}}],
            'experimental_unit': 'synthetic observation', 'annotations': [{'state': 'linked'}]}), encoding='utf-8')
        self.prism = self.root / 'prism.exe'
        self.prism.write_bytes(b'unit-test-runtime')
        self.calls = []
        self.source_hash = w.file_hash(self.source)

    def args(self, command='replace', manifest=None):
        return SimpleNamespace(command=command, spec=str(self.spec), output=str(self.root / 'out'),
            manifest=str(manifest) if manifest else None, backend='ole', script_encoding='utf-8',
            prism_exe=str(self.prism), timeout=90, compact=True)

    def native(self, args, work, stem, lines):
        self.calls.append(stem)
        opened = None
        for line in lines:
            match = re.match(r'(Open|Save|ExportPNG|ExportPDF|ExportTable) "([^"]+)"', line)
            if not match:
                continue
            command, name = match.groups()
            path = Path(name)
            if command == 'Open':
                opened = path
            elif command == 'Save':
                shutil.copy2(opened, path)
            elif command == 'ExportPNG':
                path.write_bytes(b'\x89PNG\r\n\x1a\nunit test')
            elif command == 'ExportPDF':
                path.write_bytes(b'%PDF-1.7\nunit test')
            else:
                path.write_text('Value\tP\nTest\t0.3\n')
        cleanup = {'status': 'clean', 'native_exited': True, 'run_succeeded': True}
        (work / (stem + '.runtime.json')).write_text(json.dumps(cleanup))
        return {'cleanup': cleanup, 'backend': args.backend}

    def run_job(self, args=None):
        with patch.object(w, 'execute', side_effect=self.native), contextlib.redirect_stdout(io.StringIO()):
            return w.workflow(args or self.args())

    def manifest(self):
        paths = list((self.root / 'out').glob('*/manifest.json'))
        self.assertEqual(len(paths), 1)
        return paths[0]

    def test_preflight_resolves_job_without_creating_output_or_native_calls(self):
        with patch.object(w, 'execute') as execute:
            plan = w.preflight(self.args(), 'replace')
        execute.assert_not_called()
        self.assertEqual(plan['public']['native_steps'], ['recalculate', 'export'])
        self.assertEqual(plan['public']['tables'][0]['rows'], 2)
        self.assertEqual(plan['pages'][0]['page']['index'], 3)
        self.assertFalse((self.root / 'out').exists())
        self.csv.write_text('B,A\n1,2\n')
        with patch.object(w, 'execute') as execute, self.assertRaises(ValueError):
            w.preflight(self.args(), 'replace')
        execute.assert_not_called()

    def test_completed_resume_uses_exact_exports_without_native_calls(self):
        path = self.run_job()
        self.assertEqual(len(self.calls), 2)
        result = json.loads(path.read_text())
        self.assertEqual(result['status'], 'exported_preview_pending')
        self.assertEqual(result['native_calls_this_attempt'], 2)
        self.assertEqual(w.file_hash(self.source), self.source_hash)
        with zipfile.ZipFile(path.parent / 'project.prism') as z:
            self.assertEqual(z.read('graphs/g/data.bin'), b'opaque configuration preserved')
            self.assertEqual(w.normalized(list(__import__('csv').reader(io.StringIO(z.read('data/tables/t1/data.csv').decode())))),
                             w.normalized([['1.123456789012345', '9'], ['2', '10']]))
        self.calls.clear()
        self.run_job(self.args('resume', path))
        result = json.loads(path.read_text())
        self.assertEqual(self.calls, [])
        self.assertEqual(result['native_calls_this_attempt'], 0)
        self.assertEqual(len(result['reused_stages']), 5)

    def test_delivery_error_resumes_copy_without_recalculating_or_exporting(self):
        replace = w.os.replace
        def fail_pdf(source, target):
            if Path(target).name == 'graph-1.pdf':
                raise PermissionError('file is open')
            return replace(source, target)
        with patch.object(w.os, 'replace', side_effect=fail_pdf), self.assertRaises(PermissionError):
            self.run_job()
        path = self.manifest()
        failed = json.loads(path.read_text())
        self.assertIn('rendered', failed['checkpoints'])
        self.assertNotIn('delivered', failed['checkpoints'])
        self.assertTrue((path.parent / 'graph-1.png').exists())
        self.calls.clear()
        self.run_job(self.args('resume', path))
        self.assertEqual(self.calls, [])
        self.assertTrue((path.parent / 'graph-1.pdf').exists())

    def test_failed_native_export_resumes_after_recalculation(self):
        native = self.native
        def fail_export(args, work, stem, lines):
            if stem.startswith('export'):
                (work / (stem + '.runtime.json')).write_text(json.dumps({'status': 'clean', 'native_exited': True}))
                raise RuntimeError('native export failed')
            return native(args, work, stem, lines)
        with patch.object(w, 'execute', side_effect=fail_export), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
            w.workflow(self.args())
        path = self.manifest()
        self.calls.clear()
        self.run_job(self.args('resume', path))
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0].startswith('export'))
        self.assertIn('recalculated', json.loads(path.read_text())['reused_stages'])

    def test_changed_input_or_runtime_blocks_resume_before_native_launch(self):
        path = self.run_job()
        for target in [self.csv, self.prism]:
            original = target.read_bytes()
            target.write_bytes(original + b'\n')
            self.calls.clear()
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                self.run_job(self.args('resume', path))
            self.assertEqual(self.calls, [])
            target.write_bytes(original)

    def test_edited_checkpoint_is_preserved_and_reported(self):
        path = self.run_job()
        cached = path.parent / '_work/recalculated.prism'
        cached.write_bytes(cached.read_bytes() + b'edited')
        changed = w.file_hash(cached)
        self.calls.clear()
        with self.assertRaisesRegex(RuntimeError, 'edited'):
            self.run_job(self.args('resume', path))
        self.assertEqual(self.calls, [])
        self.assertEqual(w.file_hash(cached), changed)

    def test_missing_delivery_is_restored_from_staging(self):
        path = self.run_job()
        pdf = path.parent / 'graph-1.pdf'
        original = w.file_hash(pdf)
        pdf.unlink()
        self.calls.clear()
        self.run_job(self.args('resume', path))
        self.assertEqual(self.calls, [])
        self.assertEqual(w.file_hash(pdf), original)

    def test_unconfirmed_worker_exit_blocks_resume(self):
        native = self.native
        def fail_unclean(args, work, stem, lines):
            if stem.startswith('export'):
                (work / (stem + '.runtime.json')).write_text(json.dumps({'status': 'cleanup_failed', 'native_exited': False}))
                raise RuntimeError('worker exit unknown')
            return native(args, work, stem, lines)
        with patch.object(w, 'execute', side_effect=fail_unclean), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
            w.workflow(self.args())
        self.calls.clear()
        with self.assertRaisesRegex(RuntimeError, 'previous Prism worker'):
            self.run_job(self.args('resume', self.manifest()))
        self.assertEqual(self.calls, [])

    def test_one_job_cannot_be_resumed_twice_at_once(self):
        path = self.run_job()
        with w.run_lock(path.parent), self.assertRaisesRegex(RuntimeError, 'active'):
            self.run_job(self.args('resume', path))

    def test_interrupted_export_keeps_recalculation_checkpoint(self):
        native = self.native
        def interrupt(args, work, stem, lines):
            if stem.startswith('export'):
                (work / (stem + '.runtime.json')).write_text(json.dumps({'status': 'clean', 'native_exited': True}))
                raise KeyboardInterrupt()
            return native(args, work, stem, lines)
        with patch.object(w, 'execute', side_effect=interrupt), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt):
            w.workflow(self.args())
        path = self.manifest()
        self.assertEqual(json.loads(path.read_text())['status'], 'interrupted')
        self.calls.clear()
        self.run_job(self.args('resume', path))
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0].startswith('export'))

    def test_batch_checks_later_specs_before_starting_first_job(self):
        batch = self.root / 'batch.json'
        batch.write_text(json.dumps(['job.json', 'missing-job.json']))
        argv = ['prism_workflow.py', 'batch', '--spec', str(batch), '--output', str(self.root / 'out'),
                '--prism-exe', str(self.prism), '--backend', 'ole']
        with patch.object(w.sys, 'argv', argv), patch.object(w, 'execute') as execute, \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(w.main(), 1)
        execute.assert_not_called()
        self.assertFalse((self.root / 'out').exists())


if __name__ == '__main__':
    unittest.main()
