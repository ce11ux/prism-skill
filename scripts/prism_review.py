"""Read saved PDF/PDF-compatible AI metrics or make a bounded native-export preview.

Offline only: never use this to transform Computer Use screenshots. No Prism launch,
statistical analysis, source edits, automatic bar/axis detection or approval stamping.
Requires PyMuPDF (PDF/AI) and Pillow (PNG).
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys


def histogram(counter, field, scale):
    return [{field: value, 'at_placement_scale_pt': round(value * scale, 4), 'count': count}
            for value, count in sorted(counter.items())]


def review_vector(source, page_number, clip_values, scale, preview, max_px):
    import fitz

    with fitz.open(source) as doc:
        if not doc.is_pdf:
            raise ValueError('PDF or PDF-compatible AI required; do not convert the source in place')
        if not 1 <= page_number <= len(doc):
            raise ValueError('Page is outside the document; page numbers start at 1')
        page = doc[page_number - 1]
        region = fitz.Rect(clip_values) if clip_values else page.rect
        if region.is_empty or region.is_infinite or not page.rect.contains(region):
            raise ValueError('Clip must be a nonempty rectangle inside this page, in PDF points')
        spans = [span for block in page.get_text('dict', clip=region)['blocks']
                 for line in block.get('lines', []) for span in line['spans']
                 if span['text'].strip()]
        fonts = Counter((s['font'], round(s['size'], 3)) for s in spans)
        # Straight lines can have zero-area rectangles; Rect.intersects drops them.
        paths = [d for d in page.get_drawings()
                 if d['rect'].x0 <= region.x1 and d['rect'].x1 >= region.x0
                 and d['rect'].y0 <= region.y1 and d['rect'].y1 >= region.y0]
        black_strokes = Counter(round(d['width'], 4) for d in paths
                               if d.get('color') is not None and len(d['color']) == 3
                               and max(abs(c) for c in d['color']) < 1e-5
                               and d.get('width') is not None)
        report = {
            'kind': 'vector_document', 'page': page_number, 'page_count': len(doc),
            'page_size_pt': [round(page.rect.width, 3), round(page.rect.height, 3)],
            'region_pt': list(region), 'placement_scale': scale,
            'fonts': [{'font': font, 'size_pt': size,
                       'at_placement_scale_pt': round(size * scale, 4), 'span_count': count}
                      for (font, size), count in sorted(fonts.items())],
            'black_stroke_widths': histogram(black_strokes, 'width_pt', scale),
            'paths_intersecting_region': len(paths),
            'filled_paths_intersecting_region': sum(d.get('fill') is not None for d in paths),
            'page_raster_image_count': len(page.get_images()),
            'text_spans': [{'text': s['text'], 'font': s['font'], 'size_pt': s['size'],
                            'bbox': list(s['bbox']), 'flags': s['flags']} for s in spans],
            'limits': 'Font sizes describe saved spans. Stroke widths describe outlines; '
                      'filled-shape thickness is not inferred. Paths crossing the clip may '
                      'extend outside it. No bar/axis/annotation roles or visual approval inferred.'}
        if preview:
            # Leave two pixels for the outward rounding of a fractional clip.
            factor = min((max_px - 2) / region.width, (max_px - 2) / region.height)
            page.get_pixmap(matrix=fitz.Matrix(factor, factor), clip=region,
                            alpha=False).save(preview)
        return report


def review_png(source, preview, max_px):
    from PIL import Image

    with Image.open(source) as original:
        report = {'kind': 'raster_export', 'size_px': list(original.size),
                  'limits': 'A PNG does not supply reliable point sizes or vector stroke widths.'}
        if preview:
            image = original.copy()
            image.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
            image.save(preview, format='PNG')
    return report


def summarize(report):
    summary = {key: value for key, value in report.items() if key != 'text_spans'}
    for field in ('fonts', 'black_stroke_widths'):
        if field in summary:
            summary[field + '_omitted'] = max(0, len(summary[field]) - 16)
            summary[field] = summary[field][:16]
    if 'text_spans' in report:
        summary['text_span_count'] = len(report['text_spans'])
        summary['text_sample'] = [s['text'][:80] for s in report['text_spans'][:10]]
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, help='Saved .pdf, PDF-compatible .ai, or native-export .png')
    parser.add_argument('--page', type=int, default=1)
    parser.add_argument('--clip', type=float, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'))
    parser.add_argument('--placement-scale', type=float, default=1,
                        help='Explicit uniform final/source size ratio; never inferred from page margins')
    parser.add_argument('--preview', help='New PNG path; long edge bounded by --max-px')
    parser.add_argument('--max-px', type=int, default=1100)
    parser.add_argument('--report', help='New full JSON report; stdout stays compact')
    args = parser.parse_args()
    try:
        source = Path(args.source).resolve(strict=True)
        if source.suffix.lower() not in ('.pdf', '.ai', '.png'):
            raise ValueError('Supported saved artifacts: .pdf, PDF-compatible .ai, .png')
        if not math.isfinite(args.placement_scale) or args.placement_scale <= 0:
            raise ValueError('Placement scale must be finite and positive')
        if not 256 <= args.max_px <= 2400:
            raise ValueError('--max-px must be between 256 and 2400')
        if args.clip and not all(math.isfinite(v) for v in args.clip):
            raise ValueError('Clip coordinates must be finite')
        if source.suffix.lower() == '.png' and (args.clip or args.page != 1 or args.placement_scale != 1):
            raise ValueError('PNG supports bounded preview only; page/clip/placement metrics require PDF/AI')
        preview = Path(args.preview).resolve() if args.preview else None
        report_path = Path(args.report).resolve() if args.report else None
        outputs = [p for p in (preview, report_path) if p]
        if len(set(outputs)) != len(outputs) or source in outputs or any(p.exists() for p in outputs):
            raise ValueError('Outputs must be distinct new paths; source and existing files are protected')
        if preview and preview.suffix.lower() != '.png':
            raise ValueError('Preview path must end in .png')
        for path in outputs:
            path.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
            source_hash = digest.hexdigest()
        report = (review_png(source, preview, args.max_px) if source.suffix.lower() == '.png'
                  else review_vector(source, args.page, args.clip, args.placement_scale, preview, args.max_px))
        report.update(source=str(source), source_sha256=source_hash,
                      preview=str(preview) if preview else None,
                      report=str(report_path) if report_path else None,
                      status='measured_not_visually_reviewed')
        if report_path:
            with report_path.open('x', encoding='utf-8') as stream:
                json.dump(report, stream, ensure_ascii=False, indent=2)
        print(json.dumps(summarize(report), ensure_ascii=False))
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
