"""Inspect saved Prism projects and export/edit a private native working copy."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import time
import uuid
import zipfile

import prism_plot as core


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(path, compact=False):
    if path.suffix.lower() != '.prism':
        return {'path': str(path), 'data_tables': core.inspect_template(path),
                'scope': 'XML data only; graph/analysis configuration is opaque'}
    core.validate_prism_project(path)
    with zipfile.ZipFile(path) as z:
        doc = json.loads(z.read('document.json'))
        inventory = {}
        for kind, folder in [('data', 'data/sheets'), ('graphs', 'graphs'), ('analyses', 'analyses')]:
            inventory[kind] = []
            for index, uid in enumerate(doc['sheets'].get(kind, []), 1):
                entry = {'index': index, 'id': uid,
                         'sheet': json.loads(z.read(f'{folder}/{uid}/sheet.json'))}
                if compact:
                    sheet = entry.pop('sheet')
                    entry['title'] = sheet.get('title', '')
                    if kind == 'data':
                        entry['format'] = sheet.get('table', {}).get('format')
                    if kind == 'analyses':
                        entry['analysis_class'] = sheet.get('analysisClass')
                elif kind == 'analyses':
                    entry['parameters'] = json.loads(z.read(f'{folder}/{uid}/parameters.json'))
                inventory[kind].append(entry)
    return {'path': str(path), 'sha256': digest(path), 'sheets': inventory,
            'scope': 'Saved state only; no claim about unsaved UI state or opaque graph links'}


def invariants(path, include_results=False):
    with zipfile.ZipFile(path) as z:
        result = {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()
                  if n.endswith('.csv') or n.endswith('/parameters.json')
                  or include_results and n.endswith('/results.json')}
        doc = json.loads(z.read('document.json'))
        result['data_sheet_ids'] = doc['sheets']['data']
        result['analysis_ids'] = doc['sheets'].get('analyses', [])
        for uid in doc['sheets']['data']:
            sheet = json.loads(z.read(f'data/sheets/{uid}/sheet.json'))
            result['table:'+uid] = sheet.get('table')
        if include_results:
            # Public input bindings are readable; opaque graph binary links are not.
            result['graph_ids'] = doc['sheets'].get('graphs', [])
            for kind, folder in [('graphs', 'graphs'), ('analyses', 'analyses')]:
                for uid in doc['sheets'].get(kind, []):
                    sheet = json.loads(z.read(f'{folder}/{uid}/sheet.json'))
                    result[f'{kind}_inputs:{uid}'] = sheet.get('inputDataSets')
        return result


def assert_preserved(before, after):
    # Prism may materialize additional derived tables on Save. Existing data,
    # raw table bindings and analysis parameters must still match exactly.
    if any(key not in after or after[key] != value for key, value in before.items()):
        raise RuntimeError('Data or analysis parameters changed; review native project before delivery')


def verify(before, after):
    """Read-only cosmetic-edit guard, including existing native result caches."""
    for path in (before, after):
        core.validate_prism_project(path)
    original = invariants(before, include_results=True)
    current = invariants(after, include_results=True)
    changed = sorted(key for key, value in original.items()
                     if key not in current or current[key] != value)
    added = sorted(set(current) - set(original))
    return {'status': 'failed' if changed else 'preserved',
            'before': str(before), 'after': str(after),
            'before_sha256': digest(before), 'after_sha256': digest(after),
            'checked_entries': len(original), 'changed_or_missing': changed,
            'added_entries': added,
            'scope': 'Existing CSV, table identities, analysis parameters/results, '
                     'sheet identities and readable inputDataSets; not visual review, '
                     'statistical validity or opaque graph/annotation links'}


def compact_execution(manifest, manifest_path):
    execution = manifest.get('execution', {})
    return {**{key: manifest[key] for key in
               ('status', 'error', 'deliverable_project', 'exports', 'source_unchanged')
               if key in manifest},
            'manifest': str(manifest_path), 'cleanup': execution.get('cleanup'),
            'seconds': manifest.get('total_execution_seconds')}


def axis_commands(args):
    commands = []
    for axis in ('x', 'y'):
        values = {k: getattr(args, f'{axis}_{k}', None) for k in ('min', 'max', 'interval')}
        if any(v is not None and not math.isfinite(v) for v in values.values()):
            raise ValueError('Axis settings must be finite')
        if values['min'] is not None and values['max'] is not None and values['min'] >= values['max']:
            raise ValueError('Axis minimum must be below maximum')
        if values['interval'] is not None and values['interval'] <= 0:
            raise ValueError('Axis interval must be positive')
        for key, native in [('min', 'bottom'), ('max', 'top'), ('interval', 'Interval')]:
            if values[key] is not None:
                commands.append(f'SetAxisLimits {axis.upper()} {native} {values[key]:g}')
    return commands


def run(args):
    if args.command == 'verify':
        report = verify(Path(args.before).resolve(), Path(args.after).resolve())
        if args.report:
            report_path = Path(args.report).resolve()
            report_path.parent.mkdir(parents=True, exist_ok=True)
            with report_path.open('x', encoding='utf-8') as stream:
                json.dump(report, stream, ensure_ascii=False, indent=2)
        print(json.dumps(report, ensure_ascii=False, indent=None if args.compact else 2))
        if report['status'] != 'preserved':
            raise RuntimeError('Preservation check failed; see changed_or_missing')
        return
    source = Path(args.project).resolve()
    inventory = inspect(source, compact=args.compact)
    if args.command == 'inspect':
        print(json.dumps(inventory, ensure_ascii=False, indent=2))
        return
    if source.suffix.lower() != '.prism':
        raise ValueError('Existing-project operations currently require a native .prism file')
    if args.timeout <= 0 or not 1 <= args.graph_index <= len(inventory['sheets']['graphs']):
        raise ValueError('Invalid timeout or graph index; inspect project first')
    axis_lines = axis_commands(args)
    changes = bool(axis_lines) or any(v is not None for v in
              (args.title, args.x_title, args.y_title, args.color_scheme))
    if args.command == 'export' and changes:
        raise ValueError('Use edit for style changes')
    if args.command == 'edit' and not changes:
        raise ValueError('Edit requires at least one supported style change')
    root = Path(args.output).resolve() / ('project-' + uuid.uuid4().hex[:12])
    work = root / '_work'
    work.mkdir(parents=True)
    snapshot = work / 'source.prism'
    shutil.copy2(source, snapshot)
    original_hash = digest(source)
    if digest(snapshot) != original_hash:
        raise RuntimeError('Source changed while taking snapshot; save stable source and retry')
    manifest = {'status': 'preparing', 'operation': args.command, 'source': str(source),
                'source_sha256': original_hash, 'graph_index': args.graph_index,
                'state': 'saved disk snapshot', 'recalculation_requested': False}
    manifest_path = root / 'manifest.json'
    core.save_manifest(manifest_path, manifest)
    lines = ['CreateLog', f'Open {core.quoted(snapshot)}', f'GoTo G {args.graph_index}']
    for command, value in [('SetGraphTitle', args.title), ('SetAxisTitle X', args.x_title),
                           ('SetAxisTitle Y', args.y_title), ('ApplyColorScheme', args.color_scheme)]:
        if value is not None:
            lines.append(f'{command} {core.quoted(value)}')
    lines.extend(axis_lines)
    exports = []
    for fmt in args.formats:
        output = root / f'figure.{fmt}'
        lines.append(f'{"ExportPDF" if fmt == "pdf" else "ExportPNG"} {core.quoted(output)} {"RGB" if fmt == "pdf" else args.dpi}')
        exports.append((output, fmt))
    target = root / 'edited.prism'
    if args.command == 'edit':
        lines.append(f'Save {core.quoted(target)}')
    marker = work / 'finished.txt'
    lines += ['Close', *core.completion_lines(marker)]
    script = work / 'operation.pzc'
    core.write_script(script, lines, encoding=args.script_encoding)
    try:
        started = time.monotonic()
        manifest['execution'] = core.execute(core.find_prism(args.prism_exe), script, marker, args.timeout, backend=args.backend)
        for output, fmt in exports:
            core.validate_export(output, fmt)
        if args.command == 'edit':
            core.validate_prism_project(target)
            assert_preserved(invariants(snapshot, include_results=True), invariants(target, include_results=True))
            manifest['deliverable_project'] = str(target)
        manifest['source_unchanged'] = digest(source) == original_hash
        if not manifest['source_unchanged']:
            raise RuntimeError('Source changed during operation; possible concurrent user edit')
        manifest.update(status='exported_preview_pending', exports=[str(p) for p, _ in exports],
                        total_execution_seconds=round(time.monotonic()-started, 3))
    except Exception as error:
        manifest.update(status='failed', error=str(error))
        raise
    finally:
        core.save_manifest(manifest_path, manifest)
        print(json.dumps(compact_execution(manifest, manifest_path) if args.compact else manifest,
                         ensure_ascii=False, indent=None if args.compact else 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['inspect', 'export', 'edit', 'verify'])
    parser.add_argument('--project')
    parser.add_argument('--compact', action='store_true', help='Bound inspection/execution output; full execution manifest stays on disk')
    parser.add_argument('--before', help='Original .prism for read-only verify')
    parser.add_argument('--after', help='Edited .prism for read-only verify')
    parser.add_argument('--report', help='Write verification JSON to a new file; never overwrite')
    parser.add_argument('--output')
    parser.add_argument('--graph-index', type=int, default=1)
    parser.add_argument('--prism-exe')
    parser.add_argument('--backend', choices=['cli', 'ole'], default='cli')
    parser.add_argument('--script-encoding', choices=['utf-8', 'gb18030'], default='utf-8')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--formats', nargs='+', choices=['pdf', 'png'], default=['pdf', 'png'])
    parser.add_argument('--dpi', type=int, choices=[100, 300, 600, 1200], default=300)
    for flag in ['title', 'x-title', 'y-title', 'color-scheme']:
        parser.add_argument('--'+flag)
    for axis in ('x', 'y'):
        for bound in ('min', 'max', 'interval'):
            parser.add_argument(f'--{axis}-{bound}', type=float)
    args = parser.parse_args()
    if args.command == 'verify':
        if not args.before or not args.after:
            parser.error('verify requires --before and --after')
        if args.project or args.output:
            parser.error('verify uses --before/--after, not --project/--output')
    elif not args.project:
        parser.error('--project is required for inspect/export/edit')
    elif args.before or args.after or args.report:
        parser.error('--before/--after/--report are only available for verify')
    if args.command in ('export', 'edit') and not args.output:
        parser.error('--output is required for export/edit')
    try:
        run(args)
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
