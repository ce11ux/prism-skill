from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_docs
import prism_workflow


class DocumentationTests(unittest.TestCase):
    def test_public_examples_and_local_links(self):
        result = check_docs.check_documents(check_docs.DOCUMENTS)
        self.assertGreater(result['commands'], 5)

    def test_command_parsing_never_starts_a_job(self):
        with patch.object(prism_workflow, 'workflow', side_effect=AssertionError('job must not start')):
            check_docs.check_command('python scripts/prism_workflow.py replace --spec job.json --output output --compact')
        with self.assertRaises(ValueError):
            check_docs.check_command('python scripts/prism_workflow.py replace --unknown-option value')

    def test_broken_link_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'readme.md'
            p.write_text('[Guide](missing.md)', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Missing local link'):
                check_docs.check_documents([p])


if __name__ == '__main__':
    unittest.main()
