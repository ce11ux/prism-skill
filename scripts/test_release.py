import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import install_skill
import prism_plot


class ReleaseTests(unittest.TestCase):
    def test_native_csv_exactness_and_titles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'test.prism'
            with zipfile.ZipFile(p, 'w') as z:
                entries = {'document.json': {'sheets': {'data': ['s']}},
                           'data/sheets/s/sheet.json': {'table': {'uid': 't', 'format': 'column', 'dataFormat': 'y_single', 'dataSets': ['a']}},
                           'data/sets/a.json': {'title': {'string': 'A'}}}
                for n, obj in entries.items(): z.writestr(n, json.dumps(obj))
                z.writestr('data/tables/t/data.csv', '1.123456789012345\n')
            prism_plot.verify_native_column(p, ['A'], [['1.123456789012345']], 1)
            with self.assertRaises(RuntimeError): prism_plot.verify_native_column(p, ['A'], [['1.123456789012346']], 1)
            with self.assertRaises(RuntimeError): prism_plot.verify_native_column(p, ['B'], [['1.123456789012345']], 1)

    def test_installer_dry_run_and_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'skill'
            result = install_skill.install(p, True)
            self.assertEqual(result['status'], 'dry_run')
            self.assertFalse(p.exists())
            p.mkdir()
            with self.assertRaises(ValueError): install_skill.install(p)

    def test_public_whitelist(self):
        names = {p.relative_to(install_skill.ROOT).as_posix() for p in install_skill.public_files()}
        self.assertIn('SKILL.md', names)
        self.assertIn('LICENSE', names)
        self.assertNotIn('LOCAL_PATCHES.md', names)
        self.assertFalse(any('__pycache__' in n or n.endswith('.prism') for n in names))


if __name__ == '__main__': unittest.main()
