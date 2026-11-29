"""Explicit saved-project workflows: result selection, mapped replacement and serial export.

Uses readable Prism JSON/CSV only; never edits binary graph configuration or results.
"""
import argparse
import copy
import csv
from decimal import Decimal, InvalidOperation
import io
import json
from pathlib import Path
import shutil
import sys
import uuid
import zipfile

import prism_plot as core
import prism_project as project
from prism_analysis import rewrite_archive


def read(z, name):
    return json.loads(z.read(name))


def select(entries, selector):
    """Exactly one selector: stable ID, exact title or one-based index."""
    if not isinstance(selector, dict) or len(selector) != 1:
        raise ValueError('Use exactly one of id/title/index')
    key, value = next(iter(selector.items()))
    if key not in ('id', 'title', 'index'):
        raise ValueError('Unknown selector')
    matches = [e for e in entries if e.get(key) == value]
    if len(matches) != 1:
        raise ValueError(f'Selector must resolve uniquely: {selector} ({len(matches)} matches)')
    return matches[0]


def catalog(z, kind):
    folder = {'data': 'data/sheets', 'graphs': 'graphs', 'analyses': 'analyses'}[kind]
    result = []
    for index, uid in enumerate(read(z, 'document.json')['sheets'].get(kind, []), 1):
        sheet = read(z, f'{folder}/{uid}/sheet.json')
        result.append({'id': uid, 'title': sheet.get('title', ''), 'index': index, 'sheet': sheet})
    return result


def result_page(z, selector, page):
    entry = select(catalog(z, 'analyses'), selector)
    pages = [{'id': p['uid'], 'title': p['title'], 'index': int(p['idx'])+1}
             for p in entry['sheet'].get('resultSheets', [])]
    chosen = select(pages, page)
    return {**entry, 'page': chosen}


def table_rows(z, entry):
    table = entry['sheet']['table']
    name = f'data/tables/{table["uid"]}/data.csv'
    return name, list(csv.reader(io.StringIO(z.read(name).decode('utf-8-sig'))))


def normalized(rows):
    """Exact decimal values; trailing all-empty rows have no data semantics."""
    result = [[None if v in ('', None) else Decimal(str(v)) for v in row] for row in rows]
    if any(v is not None and not v.is_finite() for row in result for v in row):
        raise ValueError('Nonfinite input')
    while result and all(v is None for v in result[-1]):
        result.pop()
    return result


def replace_tables(z, mappings, base):
    """Replace entire raw Column matrices, retaining identifiers and rich titles."""
    if not mappings:
        raise ValueError('At least one explicit table mapping is required')
    replacements, expected, changed_sets = {}, {}, set()
    seen = set()
    for mapping in mappings:
        entry = select(catalog(z, 'data'), mapping['table'])
        table = entry['sheet']['table']
        if entry['id'] in seen:
            raise ValueError('Duplicate table mapping')
        seen.add(entry['id'])
        if table.get('format') != 'column' or table.get('dataFormat') != 'y_single':
            raise ValueError('Mapped replacement supports raw single-Y Column tables only')
        ids = table['dataSets']
        titles = []
        for did in ids:
            ds = read(z, f'data/sets/{did}.json')
            title = ds.get('title', '')
            titles.append(title.get('string', '') if isinstance(title, dict) else title)
            if any(rep.get('cellAttributes') for rep in ds.get('replicates', [])):
                raise ValueError('Cell attributes/exclusions need native review before replacement')
        source = (base / mapping['input']).resolve()
        headers, rows = core.load_data(source, mapping.get('sheet'))
        if headers != titles or len(headers) != len(ids):
            raise ValueError('Column labels/order must exactly match the template; inspect first')
        if mapping.get('paired') and any(any(v is None for v in r) and not all(v is None for v in r) for r in rows):
            raise ValueError('Asymmetric missing values break the declared row pairing')
        name, old = table_rows(z, entry)
        if name in replacements:
            raise ValueError('Aliased data tables require a single mapping')
        offset = int(bool(table.get('rowTitlesDataSet')))
        if offset and any(r and r[0] for r in old):
            raise ValueError('Nonempty row labels require an explicit native import workflow')
        if any(len(r) != len(ids)+offset for r in old):
            raise ValueError('Unexpected native table width')
        # Pad to old capacity to erase stale rows. No change to rich title metadata.
        padded = ([['']*offset + [v if v is not None else '' for v in r] for r in rows]
                  + [['']*(len(ids)+offset) for _ in range(max(0, len(old)-len(rows)))])
        stream = io.StringIO(newline='')
        csv.writer(stream, lineterminator='\r\n').writerows(padded)
        replacements[name] = stream.getvalue().encode('utf-8')
        expected[name] = {'rows': rows, 'offset': offset, 'input': str(source),
                          'sha256': project.digest(source), 'table_id': entry['id']}
        changed_sets.update(ids)
    return replacements, expected, changed_sets


def verify_tables(z, expected):
    for name, check in expected.items():
        actual = list(csv.reader(io.StringIO(z.read(name).decode('utf-8-sig'))))
        if normalized([r[check['offset']:] for r in actual]) != normalized(check['rows']):
            raise RuntimeError(f'Native CSV differs from exact input: {name}')


def pointer(obj, path):
    if not path.startswith('/'):
        raise ValueError('JSON pointer must start with /')
    tokens = [p.replace('~1', '/').replace('~0', '~') for p in path[1:].split('/')]
    for token in tokens:
        obj = obj[int(token)] if isinstance(obj, list) else obj[token]
    return obj


def replace_text(old, text):
    if isinstance(old, str):
        return text
    if isinstance(old, dict) and isinstance(old.get('string'), str):
        value = copy.deepcopy(old)
        value['string'] = text
        # Mixed range styling cannot safely survive a changed text length.
        if value.get('formatting'):
            if len(value['formatting']) != 1:
                raise ValueError('Mixed rich-text formatting needs native UI review')
            value['formatting'][0]['range'] = f'0~{len(text)-1}' if len(text)>1 else '0'
        return value
    raise ValueError('Unsupported annotation text structure')


def annotation_updates(z, declarations):
    patches, receipt = {}, []
    for item in declarations:
        state = item.get('state', 'unknown')
        if state == 'unknown':
            raise ValueError('Unknown annotation linkage; review before exporting changed data')
        if state in ('none', 'linked'):
            receipt.append({'state': state, 'verification': 'user declaration; visual review required'})
            continue
        if state != 'fixed':
            raise ValueError('Annotation state must be none/linked/fixed/unknown')
        aid = select(catalog(z, 'analyses'), item['analysis'])['id']
        result = read(z, f'analyses/{aid}/results.json')
        if result.get('content', {}).get('status', {}).get('error') != 'VALID':
            raise ValueError('Cannot annotate invalid native results')
        p = Decimal(str(pointer(result, item['p_pointer'])))
        if not p.is_finite() or not 0 <= p <= 1:
            raise ValueError('Invalid P value')
        mode = item.get('display', 'p')
        if mode not in ('p', 'stars'):
            raise ValueError('Use display=p or stars')
        text = f'P = {p:.4g}' if mode == 'p' else ('****' if p < Decimal('.0001') else '***' if p < Decimal('.001') else '**' if p < Decimal('.01') else '*' if p < Decimal('.05') else 'ns')
        name = item['file']
        if not name.startswith('graphs/') or not name.endswith('.json') or name.endswith('sheet.json'):
            raise ValueError('Only explicit graph annotation JSON objects can be edited')
        obj = json.loads(patches[name]) if name in patches else read(z, name)
        key = item['text_key']
        if key not in ('text', 'title') or key not in obj:
            raise ValueError('Only an existing text/title field can be updated')
        obj[key] = replace_text(obj[key], text)
        patches[name] = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        receipt.append({'state': 'fixed', 'file': name, 'analysis_id': aid,
                        'p_pointer': item['p_pointer'], 'p': str(p), 'text': text,
                        'comparison': item['comparison'], 'correction_family': item['correction_family']})
    return patches, receipt


def execute(args, work, stem, lines):
    marker, script = work/f'{stem}.done', work/f'{stem}.pzc'
    core.write_script(script, ['CreateLog', *lines, 'Close', *core.completion_lines(marker)], args.script_encoding)
    return core.execute(core.find_prism(args.prism_exe), script, marker, args.timeout, backend=args.backend)


def workflow(args):
    specpath = Path(args.spec).resolve()
    spec = json.loads(specpath.read_text(encoding='utf-8-sig'))
    base = specpath.parent
    source = (base/spec['project']).resolve()
    core.validate_prism_project(source)
    root = Path(args.output).resolve()/('workflow-'+uuid.uuid4().hex[:12])
    work = root/'_work'; work.mkdir(parents=True)
    original = project.digest(source)
    snapshot = work/'source.prism'; shutil.copy2(source, snapshot)
    if project.digest(snapshot) != original:
        raise RuntimeError('Source changed during snapshot')
    manifest = {'status': 'preparing', 'source_sha256': original, 'operation': args.command,
                'spec': spec, 'executions': [], 'state': 'saved disk snapshot'}
    manifest_path = root/'manifest.json'
    try:
        with zipfile.ZipFile(snapshot) as z:
            graphs = [select(catalog(z, 'graphs'), g) for g in spec.get('graphs', [])]
            pages = [result_page(z, r['analysis'], r['page']) for r in spec.get('results', [])]
            patches, expected, sets = {}, {}, set()
            if args.command == 'replace':
                if not spec.get('experimental_unit') or not spec.get('annotations'):
                    raise ValueError('Replacement requires experimental_unit and explicit annotations declarations')
                if any(a.get('state', 'unknown') == 'unknown' for a in spec['annotations']):
                    raise ValueError('Unknown annotation linkage blocks replacement')
                if any(a.get('state') == 'fixed' for a in spec['annotations']) and spec.get('experimental_fixed_annotations') is not True:
                    raise ValueError('Fixed JSON annotation adapter is experimental; native object structures require independent validation. Set experimental_fixed_annotations=true only for a verified template')
                patches, expected, sets = replace_tables(z, spec['tables'], base)
                # A paired native design also requires an explicit paired input contract.
                paired_ids = {select(catalog(z, 'data'), m['table'])['id']
                              for m in spec['tables'] if m.get('paired') is True}
                for analysis in catalog(z, 'analyses'):
                    params_check = read(z, f'analyses/{analysis["id"]}/parameters.json')
                    if params_check.get('content', {}).get('experimentalDesign') == 'PAIRED_T_TEST':
                        bound = {b['uid'] for b in analysis['sheet'].get('inputDataSets', [])}
                        inputs = {b['uid'] for b in analysis['sheet'].get('inputSheets', [])}
                        if bound & sets and not inputs <= paired_ids:
                            raise ValueError('Native paired design requires paired=true for each mapped input table')
                # Every selected graph/analysis must consume only newly mapped inputs.
                for e in graphs + pages:
                    bound = e['sheet'].get('inputDataSets', [])
                    ids = {b['uid'] if isinstance(b, dict) else b for b in bound}
                    if not ids or not ids <= sets:
                        raise ValueError('Selected output has unmapped/derived inputs; map its raw table explicitly')
                manifest['inputs'] = expected
            params = {n: z.read(n) for n in z.namelist() if n.endswith('/parameters.json')}
            prepared = work/'prepared.prism'
            rewrite_archive(z, prepared, patches)
        if not graphs and not pages:
            raise ValueError('Provide an explicit graphs and/or results list')
        current = prepared
        if args.command == 'replace':
            current = work/'recalculated.prism'
            manifest['executions'].append(execute(args, work, 'recalculate', [f'Open {core.quoted(prepared)}', 'RecalcAll', f'Save {core.quoted(current)}']))
            core.validate_prism_project(current)
            with zipfile.ZipFile(current) as z:
                verify_tables(z, expected)
                if any(z.read(n) != value for n, value in params.items()):
                    raise RuntimeError('Analysis parameters changed')
                patches, receipt = annotation_updates(z, spec['annotations'])
                manifest['annotations'] = receipt
                annotated = work/'annotated.prism'
                rewrite_archive(z, annotated, patches)
            current = annotated
        lines = [f'Open {core.quoted(current)}']
        exports = []
        for i, graph in enumerate(graphs, 1):
            lines.append(f'GoTo G {graph["index"]}')
            for fmt in ('png', 'pdf'):
                out = root/f'graph-{i}.{fmt}'
                lines.append(f'{"ExportPNG" if fmt == "png" else "ExportPDF"} {core.quoted(out)} {"300" if fmt == "png" else "RGB"}')
                exports.append((out, fmt))
        for i, result in enumerate(pages, 1):
            out = root/f'result-{i}.txt'
            lines += [f'GoTo R {result["index"]} V{result["page"]["index"]}', f'ExportTable {core.quoted(out)}']
            exports.append((out, 'txt'))
        target = root/'project.prism'
        if args.command == 'replace':
            lines.append(f'Save {core.quoted(target)}')
        manifest['executions'].append(execute(args, work, 'export', lines))
        for out, fmt in exports:
            if fmt == 'txt':
                if not out.is_file() or not out.stat().st_size:
                    raise RuntimeError('Empty native result export')
            else:
                core.validate_export(out, fmt)
        if args.command == 'replace':
            with zipfile.ZipFile(target) as z:
                verify_tables(z, expected)
                if any(z.read(n) != value for n, value in params.items()):
                    raise RuntimeError('Final analysis parameters changed')
            manifest['deliverable_project'] = str(target)
        with zipfile.ZipFile(target if args.command == 'replace' else snapshot) as z:
            results = []
            for result in pages:
                aid = result['id']
                results.append({'analysis_id': aid, 'title': result['title'], 'page': result['page'],
                    'inputs': result['sheet'].get('inputDataSets'),
                    'parameters': read(z, f'analyses/{aid}/parameters.json'),
                    'native_result': read(z, f'analyses/{aid}/results.json')})
            core.save_manifest(root/'results.json', {'results': results, 'scope': 'Native cached JSON, not a universal statistical summary'})
        manifest['source_unchanged'] = project.digest(source) == original
        if not manifest['source_unchanged']:
            raise RuntimeError('Source changed concurrently')
        manifest.update(status='exported_preview_pending', exports=[str(p) for p, _ in exports])
    except Exception as error:
        manifest.update(status='failed', error=str(error))
        raise
    finally:
        core.save_manifest(manifest_path, manifest)
        print(json.dumps({'status': manifest['status'], 'manifest': str(manifest_path),
                          'error': manifest.get('error'), 'exports': manifest.get('exports'),
                          'cleanup': [e.get('cleanup', {}).get('status') for e in manifest['executions']]}, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['replace', 'export', 'batch'])
    p.add_argument('--spec', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--prism-exe')
    p.add_argument('--backend', choices=['cli', 'ole'], default='cli')
    p.add_argument('--script-encoding', choices=['utf-8', 'gb18030'], default='utf-8')
    p.add_argument('--timeout', type=float, default=90)
    args = p.parse_args()
    try:
        if args.timeout <= 0:
            raise ValueError('Timeout must be positive')
        if args.command == 'batch':
            batch = Path(args.spec).resolve()
            jobs = json.loads(batch.read_text(encoding='utf-8-sig'))
            if not isinstance(jobs, list) or not jobs:
                raise ValueError('Batch is a nonempty explicit list of export spec paths')
            for job in jobs:
                args.spec = str(batch.parent/job)
                args.command = 'export'
                workflow(args)  # Stop immediately on failure, including cleanup failures.
        else:
            workflow(args)
    except Exception as error:
        print(json.dumps({'status': 'failed', 'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
