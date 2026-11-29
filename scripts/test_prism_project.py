import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import prism_project as project


class PreservationTests(unittest.TestCase):
    def test_native_derived_tables_can_be_added(self):
        project.assert_preserved({'raw.csv': 'a', 'table:id': {'uid': 'x'}},
                                 {'raw.csv': 'a', 'table:id': {'uid': 'x'}, 'derived.csv': 'b'})

    def test_changed_or_removed_data_is_rejected(self):
        for after in ({}, {'raw.csv': 'b'}):
            with self.assertRaises(RuntimeError):
                project.assert_preserved({'raw.csv': 'a'}, after)

    def test_rebound_table_or_changed_analysis_is_rejected(self):
        for key in ('table:id', 'analysis/parameters.json', 'analysis_ids'):
            with self.assertRaises(RuntimeError):
                project.assert_preserved({key: 'old'}, {key: 'new'})


class SavedProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.before = self.root / 'before.prism'
        self.after = self.root / 'after.prism'
        self.entries = {
            'document.json': {'sheets': {'data': ['d'], 'graphs': ['g'], 'analyses': ['a']}},
            'data/sheets/d/sheet.json': {'title': 'Values', 'table': {'uid': 't', 'format': 'column'}},
            'data/t.csv': '1,2\n3,4\n',
            'graphs/g/sheet.json': {'title': 'Response', 'inputDataSets': ['x', 'y']},
            'graphs/g/data.bin': 'opaque configuration',
            'analyses/a/sheet.json': {'title': 'Test', 'analysisClass': 'TEST', 'inputDataSets': ['x', 'y']},
            'analyses/a/parameters.json': {'method': 'original'},
            'analyses/a/results.json': {'p': 0.04}}
        self.save(self.before)

    def save(self, target):
        with zipfile.ZipFile(target, 'w') as archive:
            for key, value in self.entries.items():
                archive.writestr(key, json.dumps(value) if isinstance(value, dict) else value)

    def test_cosmetic_change_and_extra_derived_csv_are_allowed(self):
        self.entries['graphs/g/data.bin'] = 'new opaque configuration'
        self.entries['derived/new.csv'] = '9\n'
        self.save(self.after)
        result = project.verify(self.before, self.after)
        self.assertEqual(result['status'], 'preserved')
        self.assertEqual(result['added_entries'], ['derived/new.csv'])

    def test_changed_data_parameters_results_and_inputs_fail(self):
        for key, replacement in [
            ('data/t.csv', '5,6\n'),
            ('analyses/a/parameters.json', {'method': 'other'}),
            ('analyses/a/results.json', {'p': 0.001}),
            ('graphs/g/sheet.json', {'inputDataSets': ['other']}),
            ('analyses/a/sheet.json', {'inputDataSets': ['other']})]:
            with self.subTest(key=key):
                original = self.entries[key]
                self.entries[key] = replacement
                self.save(self.after)
                result = project.verify(self.before, self.after)
                self.assertEqual(result['status'], 'failed')
                self.assertTrue(result['changed_or_missing'])
                self.entries[key] = original

    def test_compact_inspection_omits_full_parameters(self):
        compact = project.inspect(self.before, compact=True)
        full = project.inspect(self.before)
        self.assertEqual(compact['sheets']['graphs'][0]['title'], 'Response')
        self.assertNotIn('parameters', compact['sheets']['analyses'][0])
        self.assertEqual(full['sheets']['analyses'][0]['parameters'], {'method': 'original'})
        self.assertEqual(compact['sha256'], full['sha256'])

    def test_existing_invariants_default_is_compatible(self):
        self.entries['analyses/a/results.json'] = {'p': 0.001}
        self.save(self.after)
        project.assert_preserved(project.invariants(self.before), project.invariants(self.after))
        self.assertEqual(project.verify(self.before, self.after)['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
