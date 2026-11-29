import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import prism_review as review

try:
    import fitz
    from PIL import Image
except ImportError:
    fitz = Image = None


@unittest.skipIf(fitz is None, 'Optional PyMuPDF/Pillow are unavailable')
class OfflineReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'example.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=400, height=200)
            page.insert_text((30, 45), 'Response', fontsize=12)
            page.insert_text((300, 170), 'Outside', fontsize=20)
            page.draw_line((30, 80), (130, 80), color=(0, 0, 0), width=2.5)
            page.draw_rect((30, 95, 70, 140), color=(0, 0, 0), fill=(0, 0, 0), width=0.1)
            doc.save(self.source)

    def test_clip_scale_line_metrics_and_bounded_preview(self):
        before = hashlib.sha256(self.source.read_bytes()).hexdigest()
        preview = self.root / 'preview.png'
        report = review.review_vector(self.source, 1, [20.25, 10.5, 180.75, 150.25],
                                      0.5, preview, 800)
        self.assertEqual([s['text'] for s in report['text_spans']], ['Response'])
        self.assertEqual(report['fonts'][0]['at_placement_scale_pt'], 6)
        widths = {s['width_pt'] for s in report['black_stroke_widths']}
        self.assertEqual(widths, {0.1, 2.5})
        self.assertEqual(report['filled_paths_intersecting_region'], 1)
        with Image.open(preview) as image:
            self.assertLessEqual(max(image.size), 800)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), before)

    def test_invalid_page_or_clip_rejected(self):
        for page, clip in [(2, None), (1, [-1, 0, 100, 100]), (1, [100, 100, 90, 90])]:
            with self.subTest(page=page, clip=clip), self.assertRaises(ValueError):
                review.review_vector(self.source, page, clip, 1, None, 800)

    def test_cli_full_report_and_existing_output_protected(self):
        report_path = self.root / 'report.json'
        args = ['prism_review', '--source', str(self.source), '--report', str(report_path)]
        with patch('sys.argv', args), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(review.main(), 0)
        self.assertNotIn('text_spans', json.loads(output.getvalue()))
        self.assertIn('text_spans', json.loads(report_path.read_text(encoding='utf-8')))
        original = report_path.read_bytes()
        with patch('sys.argv', args), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(review.main(), 1)
        self.assertEqual(report_path.read_bytes(), original)

    def test_png_preview_retains_original_and_rejects_vector_flags(self):
        source = self.root / 'native_export.png'
        target = self.root / 'thumb.png'
        Image.new('RGB', (2000, 800), 'white').save(source)
        original = source.read_bytes()
        report = review.review_png(source, target, 600)
        self.assertEqual(report['size_px'], [2000, 800])
        with Image.open(target) as image:
            self.assertEqual(image.size, (600, 240))
        self.assertEqual(source.read_bytes(), original)
        with patch('sys.argv', ['review', '--source', str(source), '--placement-scale', '0.5']), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(review.main(), 1)


if __name__ == '__main__':
    unittest.main()
