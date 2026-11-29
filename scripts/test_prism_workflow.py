import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import prism_workflow as w


class WorkflowTests(unittest.TestCase):
    def test_ambiguous_selector_is_rejected(self):
        entries = [{'id': 'a', 'title': 'Same', 'index': 1}, {'id': 'b', 'title': 'Same', 'index': 2}]
        with self.assertRaises(ValueError): w.select(entries, {'title': 'Same'})
        with self.assertRaises(ValueError): w.select(entries, {'id': 'a', 'index': 1})
        self.assertEqual(w.select(entries, {'id': 'b'})['index'], 2)

    def test_precision_no_float_tolerance(self):
        self.assertNotEqual(w.normalized([['9007199254740992']]), w.normalized([['9007199254740993']]))
        self.assertEqual(w.normalized([['1.000', ''], ['', '']]), w.normalized([['1', None]]))
        with self.assertRaises(ValueError): w.normalized([['NaN']])

    def test_text_structures(self):
        self.assertEqual(w.replace_text('***', 'ns'), 'ns')
        old = {'string': '***', 'formatting': [{'range': '0~2', 'attributes': {'font': 'Arial'}}]}
        new = w.replace_text(old, 'ns')
        self.assertEqual(new['formatting'][0]['range'], '0~1')
        self.assertEqual(old['string'], '***')
        with self.assertRaises(ValueError): w.replace_text({'string': 'x', 'formatting': [{}, {}]}, 'ns')
        with self.assertRaises(ValueError): w.replace_text([], 'ns')

    def archive(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            def put(n, v): z.writestr(n, json.dumps(v))
            put('document.json', {'sheets': {'data': ['d1', 'd2'], 'analyses': ['a']}})
            for i in (1, 2):
                put(f'data/sheets/d{i}/sheet.json', {'title': 'Table', 'table': {'uid': f't{i}', 'format': 'column', 'dataFormat': 'y_single', 'dataSets': [f'x{i}', f'y{i}']}})
                for did, title in [(f'x{i}', {'string': 'A', 'formatting': [{'range': '0', 'attributes': {'italic': True}}]}), (f'y{i}', 'B')]:
                    put(f'data/sets/{did}.json', {'title': title, 'replicates': [{}]})
                z.writestr(f'data/tables/t{i}/data.csv', '1,2\n3,4\n5,6\n')
            put('analyses/a/sheet.json', {'title': 'Test', 'resultSheets': [{'uid': 'p', 'title': 'Table', 'idx': '2'}]})
            put('analyses/a/results.json', {'content': {'status': {'error': 'VALID'}, 'p': 0.3}})
            put('graphs/g/objects/n.json', {'text': '***'})
        b.seek(0)
        return zipfile.ZipFile(b)

    def test_result_subpage_native_index(self):
        with self.archive() as z:
            self.assertEqual(w.result_page(z, {'id': 'a'}, {'id': 'p'})['page']['index'], 3)

    def test_multi_table_replace_erases_rows_preserves_titles_and_missingness(self):
        with tempfile.TemporaryDirectory() as tmp, self.archive() as z:
            base = Path(tmp); (base/'input.csv').write_text('A,B\n1.123456789012345,9\n,10\n')
            maps = [{'table': {'id': f'd{i}'}, 'input': 'input.csv'} for i in (1, 2)]
            patches, expected, sets = w.replace_tables(z, maps, base)
            self.assertEqual(len(patches), 2)
            self.assertEqual(len(sets), 4)
            self.assertTrue(patches['data/tables/t1/data.csv'].endswith(b',\r\n'))
            self.assertEqual(expected['data/tables/t1/data.csv']['rows'][1], [None, '10'])
            maps[0]['paired'] = True
            with self.assertRaises(ValueError): w.replace_tables(z, maps, base)

    def test_wrong_labels_and_duplicate_mapping_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, self.archive() as z:
            base = Path(tmp); p = base/'input.csv'; p.write_text('B,A\n1,2\n')
            m = {'table': {'id': 'd1'}, 'input': 'input.csv'}
            with self.assertRaises(ValueError): w.replace_tables(z, [m], base)
            p.write_text('A,B\n1,2\n')
            with self.assertRaises(ValueError): w.replace_tables(z, [m, m], base)

    def test_fixed_stale_annotation_updated_and_unknown_blocked(self):
        with self.archive() as z:
            with self.assertRaises(ValueError): w.annotation_updates(z, [{'state': 'unknown'}])
            patches, receipt = w.annotation_updates(z, [{'state': 'fixed', 'analysis': {'id': 'a'}, 'p_pointer': '/content/p', 'display': 'stars', 'file': 'graphs/g/objects/n.json', 'text_key': 'text', 'comparison': 'A vs B', 'correction_family': 'single planned comparison'}])
            self.assertEqual(json.loads(patches['graphs/g/objects/n.json'])['text'], 'ns')
            self.assertEqual(receipt[0]['p'], '0.3')


if __name__ == '__main__': unittest.main()
