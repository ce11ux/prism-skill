"""Regression tests for native analysis editing; no synthetic native-success claims."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import prism_analysis as analysis


class AnalysisTests(unittest.TestCase):
    def test_design_requires_explicit_pairing_and_variance(self):
        rows = [['1', '2'], ['3', '4']]
        with self.assertRaisesRegex(ValueError, 'paired-rows'):
            analysis.validate_design(rows, 'paired-t')
        with self.assertRaisesRegex(ValueError, 'equal-variance'):
            analysis.validate_design(rows, 'student-t')
        analysis.validate_design(rows, 'paired-t', paired_rows=True)
        analysis.validate_design(rows, 'student-t', equal_variance=True)

    def test_missing_rows_cannot_shift_pairs(self):
        rows = [['1', '2'], [None, '3'], ['4', '5']]
        with self.assertRaisesRegex(ValueError, 'pairing'):
            analysis.validate_design(rows, 'paired-t', paired_rows=True)
        analysis.validate_design(rows, 'welch-t')
        with self.assertRaisesRegex(ValueError, 'two observations'):
            analysis.validate_design([['1', '2']], 'welch-t')

    def test_archive_rewrite_does_not_mutate_source_offsets(self):
        with tempfile.TemporaryDirectory() as directory:
            src, dst = [Path(directory)/n for n in ('source.prism', 'copy.prism')]
            with zipfile.ZipFile(src, 'w', zipfile.ZIP_DEFLATED) as z:
                z.writestr('parameters.json', b'old')
                z.writestr('raw.csv', b'1,2\n3,4\n')
                z.writestr('graphs/data.bin', b'opaque')
            original = src.read_bytes()
            with zipfile.ZipFile(src) as z:
                offsets = [e.header_offset for e in z.infolist()]
                analysis.rewrite_archive(z, dst, {'parameters.json': b'much longer parameters'})
                self.assertEqual(z.read('raw.csv'), b'1,2\n3,4\n')
                self.assertEqual(offsets, [e.header_offset for e in z.infolist()])
            self.assertEqual(src.read_bytes(), original)
            with zipfile.ZipFile(dst) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read('graphs/data.bin'), b'opaque')

    def test_primary_p_is_not_pairing_correlation(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z:
            z.writestr('analyses/id/parameters.json', json.dumps({'content': {
                'experimentalDesign': 'PAIRED_T_TEST'}}))
            z.writestr('analyses/id/results.json', json.dumps({'content': {
                'status': {'error': 'VALID'}, 'pairedTTestModel': {
                    'pairedTTest': {'status': 'VALID', 'pValue': {'value': 0.01}},
                    'pearsonTest': {'pValue': {'value': 0.8}}}}}))
        with zipfile.ZipFile(buffer) as z:
            result = analysis.summary(z, 'id')
        self.assertEqual(result['primary_test']['pValue']['value'], 0.01)
        self.assertEqual(result['p_values'][1]['role'], 'pairing_correlation')


if __name__ == '__main__':
    unittest.main()
