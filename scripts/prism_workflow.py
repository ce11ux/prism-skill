"""Explicit saved-project workflows: result selection, mapped replacement and serial export.

Uses readable Prism JSON/CSV only; never edits binary graph configuration or results.
"""
import argparse
import copy
import csv
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import time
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
        source_hash = file_hash(source)
        headers, rows = core.load_data(source, mapping.get('sheet'))
        if file_hash(source) != source_hash:
            raise RuntimeError('Input changed while it was being read; retry after saving the file')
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
                          'sha256': source_hash, 'table_id': entry['id']}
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


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    """Publish complete checkpoints, including when a run is interrupted."""
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def check_output(path):
    current = path
    while not current.exists():
        current = current.parent
    if not current.is_dir() or not os.access(current, os.W_OK):
        raise ValueError(f'Choose a writable output folder: {path}')


def preflight(args, operation):
    """Resolve the job and its bindings without creating files or opening Prism."""
    if operation not in ('replace', 'export'):
        raise ValueError('Choose replace or export for the planned operation')
    specpath = Path(args.spec).resolve()
    spec_hash = file_hash(specpath)
    spec = json.loads(specpath.read_text(encoding='utf-8-sig'))
    base = specpath.parent
    source = (base / spec['project']).resolve()
    original = file_hash(source)
    core.validate_prism_project(source)
    with zipfile.ZipFile(source) as z:
        graphs = [select(catalog(z, 'graphs'), g) for g in spec.get('graphs', [])]
        pages = [result_page(z, r['analysis'], r['page']) for r in spec.get('results', [])]
        if not graphs and not pages:
            raise ValueError('Select at least one graph or result page')
        patches, expected = {}, {}
        if operation == 'replace':
            annotations = spec.get('annotations')
            if not spec.get('experimental_unit') or not annotations:
                raise ValueError('Add experimental_unit and the annotation state to the spec')
            if any(a.get('state', 'unknown') not in ('none', 'linked', 'fixed') for a in annotations):
                raise ValueError('Review each annotation and set its state to none, linked or fixed')
            if any(a['state'] == 'fixed' for a in annotations) and spec.get('experimental_fixed_annotations') is not True:
                raise ValueError('Fixed JSON annotations need a separately validated template and experimental_fixed_annotations=true')
            patches, expected, sets = replace_tables(z, spec['tables'], base)
            paired_ids = {select(catalog(z, 'data'), mapping['table'])['id']
                          for mapping in spec['tables'] if mapping.get('paired') is True}
            for analysis in catalog(z, 'analyses'):
                params = read(z, f'analyses/{analysis["id"]}/parameters.json')
                if params.get('content', {}).get('experimentalDesign') == 'PAIRED_T_TEST':
                    bound = {b['uid'] for b in analysis['sheet'].get('inputDataSets', [])}
                    inputs = {b['uid'] for b in analysis['sheet'].get('inputSheets', [])}
                    if bound & sets and not inputs <= paired_ids:
                        raise ValueError('Set paired=true for every mapped table used by the paired analysis')
            for entry in graphs + pages:
                ids = {b['uid'] if isinstance(b, dict) else b
                       for b in entry['sheet'].get('inputDataSets', [])}
                if not ids or not ids <= sets:
                    raise ValueError('Map every raw input table used by the selected graph or result')
            # Resolve fixed object references now; read the new P value after recalculation.
            for item in annotations:
                if item['state'] != 'fixed':
                    continue
                select(catalog(z, 'analyses'), item['analysis'])
                name = item['file']
                if (not name.startswith('graphs/') or not name.endswith('.json')
                        or name.endswith('sheet.json') or item['text_key'] not in ('text', 'title')):
                    raise ValueError('Choose an existing graph annotation text/title object')
                replace_text(read(z, name)[item['text_key']], 'ns')
                if (not item.get('comparison') or not item.get('correction_family')
                        or not item.get('p_pointer', '').startswith('/')
                        or item.get('display', 'p') not in ('p', 'stars')):
                    raise ValueError('Declare the comparison, correction family, P path and display mode')
        params = {n: z.read(n) for n in z.namelist() if n.endswith('/parameters.json')}
    prism = core.find_prism(args.prism_exe).resolve()
    options = {'prism_exe': str(prism), 'backend': args.backend,
               'script_encoding': args.script_encoding}
    modules = ['prism_workflow.py', 'prism_plot.py', 'prism_project.py',
               'prism_analysis.py', 'prism_runtime.py', 'prism_ole.ps1']
    files = {str(source): original, str(specpath): spec_hash, str(prism): file_hash(prism)}
    files.update({value['input']: value['sha256'] for value in expected.values()})
    module_hashes = {name: file_hash(Path(__file__).parent / name) for name in modules}
    fingerprint = {'operation': operation, 'files': files, 'runtime': options, 'modules': module_hashes}
    fingerprint_id = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode('utf-8')).hexdigest()
    output = Path(args.output or 'output').resolve()
    check_output(output)
    public = {'status': 'ready', 'operation': operation, 'source': str(source),
              'output': str(output), 'fingerprint': fingerprint_id,
              'tables': [{'id': value['table_id'], 'rows': len(value['rows']),
                          'columns': len(value['rows'][0]) if value['rows'] else 0,
                          'input': value['input']} for value in expected.values()],
              'graphs': [{k: entry[k] for k in ('id', 'title', 'index')} for entry in graphs],
              'results': [{**{k: entry[k] for k in ('id', 'title', 'index')}, 'page': entry['page']}
                          for entry in pages], 'runtime': options,
              'native_steps': ['recalculate', 'export'] if operation == 'replace' else ['export']}
    plan = dict(public=public, spec=spec, specpath=specpath, source=source, original=original,
                graphs=graphs, pages=pages, patches=patches, expected=expected, params=params,
                fingerprint=fingerprint, operation=operation, output=output, prism=prism)
    verify_inputs(plan)
    return plan


def verify_inputs(plan):
    for path, digest in plan['fingerprint']['files'].items():
        if not Path(path).is_file() or file_hash(path) != digest:
            raise RuntimeError(f'Input or runtime changed; start a new run after saving: {path}')
    for name, digest in plan['fingerprint']['modules'].items():
        if file_hash(Path(__file__).parent / name) != digest:
            raise RuntimeError('Workflow code changed; start a new run with the current version')


@contextmanager
def run_lock(root):
    # An OS lock releases after a crash; a stale lock-file name cannot block recovery.
    with (root / '_work/workflow.lock').open('a+b') as stream:
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b'0'); stream.flush()
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('This run is active; wait for it to finish before resuming') from error
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def checkpoint_ok(manifest, name, root):
    record = manifest['checkpoints'].get(name)
    if not record:
        return False
    missing = False
    for relative, digest in record['files'].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Checkpoint path is outside this run')
        if not path.is_file():
            missing = True
        elif file_hash(path) != digest:
            raise RuntimeError(f'A saved checkpoint was edited: {path}. Keep it and start a new run')
    if not missing:
        manifest['reused_stages'].append(name)
    return not missing


def checkpoint(manifest, name, paths, root):
    manifest['checkpoints'][name] = {'files': {p.relative_to(root).as_posix(): file_hash(p) for p in paths}}
    write_json(root / 'manifest.json', manifest)


def recover_execution(manifest, root):
    active = manifest.get('active_execution')
    if not active:
        return
    report = (root / active['runtime_report']).resolve()
    if not report.is_relative_to(root / '_work'):
        raise ValueError('Runtime report is outside this run')
    cleanup = json.loads(report.read_text(encoding='utf-8-sig')) if report.is_file() else {}
    if cleanup.get('status') != 'clean' or cleanup.get('native_exited') is not True:
        raise RuntimeError(f'Confirm the previous Prism worker has exited before resuming; inspect {report}')
    manifest['executions'].append({'stage': active['stage'], 'cleanup': cleanup,
                                   'recovered_report': str(report)})
    manifest['active_execution'] = None


def execute(args, work, stem, lines):
    marker, script = work / f'{stem}.done', work / f'{stem}.pzc'
    core.write_script(script, ['CreateLog', *lines, 'Close', *core.completion_lines(marker)], args.script_encoding)
    return core.execute(core.find_prism(args.prism_exe), script, marker, args.timeout, backend=args.backend)


def native_step(args, manifest, root, stage, lines):
    manifest['execution_serial'] += 1
    stem = f'{stage}-{manifest["execution_serial"]:04d}'
    runtime_report = root / '_work' / f'{stem}.runtime.json'
    manifest['active_execution'] = {'stage': stage, 'runtime_report': runtime_report.relative_to(root).as_posix()}
    write_json(root / 'manifest.json', manifest)
    try:
        execution = execute(args, root / '_work', stem, lines)
        cleanup = execution.get('cleanup', {})
        if cleanup.get('status') != 'clean' or cleanup.get('native_exited') is not True:
            raise RuntimeError('Prism worker exit is not confirmed; inspect its runtime report')
        manifest['executions'].append({**execution, 'stage': stage})
        manifest['active_execution'] = None
    except BaseException:
        # The executor writes its own cleanup evidence even when the command fails.
        if runtime_report.is_file():
            cleanup = json.loads(runtime_report.read_text(encoding='utf-8-sig'))
            if cleanup.get('status') == 'clean' and cleanup.get('native_exited') is True:
                manifest['executions'].append({'stage': stage, 'cleanup': cleanup, 'failed': True})
                manifest['active_execution'] = None
        raise
    finally:
        write_json(root / 'manifest.json', manifest)


def verify_native(path, plan):
    core.validate_prism_project(path)
    with zipfile.ZipFile(path) as z:
        verify_tables(z, plan['expected'])
        if any(z.read(name) != value for name, value in plan['params'].items()):
            raise RuntimeError('Analysis parameters changed')


def collect_results(path, pages):
    results = []
    with zipfile.ZipFile(path) as z:
        for result in pages:
            aid = result['id']
            native = read(z, f'analyses/{aid}/results.json')
            status = native.get('content', {}).get('status', {}).get('error')
            if status is not None and status != 'VALID':
                raise RuntimeError(f'Native analysis is not valid: {result["title"]} ({status})')
            results.append({'analysis_id': aid, 'title': result['title'], 'page': result['page'],
                            'inputs': result['sheet'].get('inputDataSets'),
                            'parameters': read(z, f'analyses/{aid}/parameters.json'), 'native_result': native})
    return {'results': results, 'scope': 'Native results with input bindings and parameters'}


def render(args, manifest, root, current, plan):
    stage = root / '_work' / ('render-' + uuid.uuid4().hex[:10])
    stage.mkdir()
    lines = [f'Open {core.quoted(current)}']
    outputs = []
    for i, graph in enumerate(plan['graphs'], 1):
        lines.append(f'GoTo G {graph["index"]}')
        for fmt in ('png', 'pdf'):
            out = stage / f'graph-{i}.{fmt}'
            lines.append(f'{"ExportPNG" if fmt == "png" else "ExportPDF"} {core.quoted(out)} {"300" if fmt == "png" else "RGB"}')
            outputs.append((out, fmt))
    for i, result in enumerate(plan['pages'], 1):
        out = stage / f'result-{i}.txt'
        lines += [f'GoTo R {result["index"]} V{result["page"]["index"]}', f'ExportTable {core.quoted(out)}']
        outputs.append((out, 'txt'))
    saved = stage / 'project.prism'
    if plan['operation'] == 'replace':
        if plan['graphs']:
            lines.append(f'GoTo G {plan["graphs"][0]["index"]}')
        lines.append(f'Save {core.quoted(saved)}')
    native_step(args, manifest, root, 'export', lines)
    for out, fmt in outputs:
        if fmt == 'txt':
            if not out.is_file() or not out.stat().st_size:
                raise RuntimeError('Native result export is empty')
        else:
            core.validate_export(out, fmt)
    if plan['operation'] == 'replace':
        verify_native(saved, plan)
        outputs.append((saved, 'prism'))
    result = stage / 'results.json'
    write_json(result, collect_results(saved if plan['operation'] == 'replace' else current, plan['pages']))
    outputs.append((result, 'json'))
    manifest['staged_exports'] = [{'path': out.relative_to(root).as_posix(), 'kind': fmt} for out, fmt in outputs]
    checkpoint(manifest, 'rendered', [out for out, _ in outputs], root)


def deliver(manifest, root):
    """Retry local copies from verified exports; leave the staged originals available."""
    targets = []
    owned = manifest.setdefault('owned_deliverables', {})
    for item in manifest['staged_exports']:
        source = (root / item['path']).resolve()
        if not source.is_relative_to(root / '_work'):
            raise ValueError('Staged export is outside this run')
        target = root / source.name
        digest = file_hash(source)
        if target.exists():
            actual = file_hash(target)
            if actual == digest:
                owned[target.name] = digest
                targets.append(target)
                continue
            previous = manifest['checkpoints'].get('delivered', {}).get('files', {}).get(target.name)
            if actual not in (owned.get(target.name), previous):
                raise RuntimeError(f'Output already exists with different contents: {target}')
        temporary = target.with_name('.' + target.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            shutil.copy2(source, temporary)
            if file_hash(temporary) != digest:
                raise RuntimeError('Export copy verification failed')
            # Record ownership before replacement so an interruption after rename is recoverable.
            owned[target.name] = digest
            write_json(root / 'manifest.json', manifest)
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()
        targets.append(target)
    checkpoint(manifest, 'delivered', targets, root)


def receipt(manifest, path, compact=False):
    result = {'status': manifest['status'], 'manifest': str(path), 'error': manifest.get('error'),
              'export_count': len(manifest.get('exports', [])),
              'native_calls_this_attempt': manifest.get('native_calls_this_attempt', 0),
              'reused_stages': manifest.get('reused_stages', []),
              'cleanup': [e.get('cleanup', {}).get('status') for e in manifest.get('executions', [])]}
    if not compact:
        result['exports'] = manifest.get('exports')
    if manifest.get('deliverable_project'):
        result['deliverable_project'] = manifest['deliverable_project']
    return result


def workflow(args):
    restoring = args.command == 'resume'
    if restoring:
        path = Path(args.manifest).resolve()
        manifest = json.loads(path.read_text(encoding='utf-8-sig'))
        if path.name != 'manifest.json' or manifest.get('schema_version') != 1:
            raise ValueError('Resume needs a manifest made by the checkpoint workflow')
        root = path.parent
        args.spec = manifest['spec_path']
        args.output = str(root.parent)
        operation = manifest['operation']
        for key, value in manifest['runtime_options'].items():
            if getattr(args, key, None) is None:
                setattr(args, key, value)
    else:
        operation = args.command
    args.backend = args.backend or 'cli'
    args.script_encoding = args.script_encoding or 'utf-8'
    args.timeout = args.timeout or 90
    plan = preflight(args, operation)
    if restoring:
        if manifest['fingerprint'] != plan['fingerprint']:
            raise RuntimeError('Inputs, options or runtime changed; use replace/export to start a new run')
    else:
        root = plan['output'] / ('workflow-' + uuid.uuid4().hex[:12])
        (root / '_work').mkdir(parents=True)
        path = root / 'manifest.json'
        manifest = {'schema_version': 1, 'status': 'preparing', 'source_sha256': plan['original'],
                    'operation': operation, 'spec': plan['spec'], 'spec_path': str(plan['specpath']),
                    'fingerprint': plan['fingerprint'], 'runtime_options': plan['public']['runtime'],
                    'executions': [], 'execution_serial': 0, 'checkpoints': {}, 'active_execution': None,
                    'state': 'saved disk snapshot', 'plan': plan['public']}
    with run_lock(root):
        if restoring:
            # Refresh after taking the job lock, then verify ownership evidence.
            manifest = json.loads(path.read_text(encoding='utf-8-sig'))
            if manifest['fingerprint'] != plan['fingerprint']:
                raise RuntimeError('The run changed while resume was waiting')
        start = time.monotonic()
        initial_serial = manifest['execution_serial']
        manifest.update(reused_stages=[], error=None, status='running')
        try:
            recover_execution(manifest, root)
            work = root / '_work'
            snapshot, prepared = work / 'source.prism', work / 'prepared.prism'
            if not checkpoint_ok(manifest, 'prepared', root):
                shutil.copy2(plan['source'], snapshot)
                if file_hash(snapshot) != plan['original']:
                    raise RuntimeError('Source changed during snapshot')
                with zipfile.ZipFile(snapshot) as z:
                    rewrite_archive(z, prepared, plan['patches'])
                manifest['inputs'] = plan['expected']
                checkpoint(manifest, 'prepared', [snapshot, prepared], root)
            current = prepared
            if operation == 'replace':
                current = work / 'recalculated.prism'
                if not checkpoint_ok(manifest, 'recalculated', root):
                    native_step(args, manifest, root, 'recalculate', [f'Open {core.quoted(prepared)}', 'RecalcAll', f'Save {core.quoted(current)}'])
                    verify_native(current, plan)
                    checkpoint(manifest, 'recalculated', [current], root)
                else:
                    verify_native(current, plan)
                annotated = work / 'annotated.prism'
                if not checkpoint_ok(manifest, 'annotated', root):
                    with zipfile.ZipFile(current) as z:
                        patches, updates = annotation_updates(z, plan['spec']['annotations'])
                        rewrite_archive(z, annotated, patches)
                    manifest['annotations'] = updates
                    checkpoint(manifest, 'annotated', [annotated], root)
                current = annotated
            if not checkpoint_ok(manifest, 'rendered', root):
                render(args, manifest, root, current, plan)
            verify_inputs(plan)
            if not checkpoint_ok(manifest, 'delivered', root):
                deliver(manifest, root)
            manifest['exports'] = [str(root / Path(item['path']).name) for item in manifest['staged_exports']
                                   if item['kind'] not in ('prism', 'json')]
            if operation == 'replace':
                manifest['deliverable_project'] = str(root / 'project.prism')
                verify_native(root / 'project.prism', plan)
            manifest.update(status='exported_preview_pending', source_unchanged=True)
        except BaseException as error:
            manifest.update(status='interrupted' if isinstance(error, KeyboardInterrupt) else 'failed',
                            error=str(error) or type(error).__name__)
            raise
        finally:
            manifest['native_calls_this_attempt'] = manifest['execution_serial'] - initial_serial
            manifest['attempt_seconds'] = round(time.monotonic() - start, 3)
            write_json(path, manifest)
            print(json.dumps(receipt(manifest, path, getattr(args, 'compact', False)), ensure_ascii=False))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'replace', 'export', 'batch', 'resume'])
    parser.add_argument('--spec', help='JSON job file; relative data paths start at this file')
    parser.add_argument('--output', help='Parent folder for a new run')
    parser.add_argument('--manifest', help='manifest.json of the run to resume')
    parser.add_argument('--operation', choices=['replace', 'export'], default='replace', help='Operation to check with plan')
    parser.add_argument('--report', help='Save the complete plan to a new JSON file')
    parser.add_argument('--prism-exe')
    parser.add_argument('--backend', choices=['cli', 'ole'])
    parser.add_argument('--script-encoding', choices=['utf-8', 'gb18030'])
    parser.add_argument('--timeout', type=float)
    parser.add_argument('--compact', action='store_true', help='Print counts and paths to reports instead of export lists')
    args = parser.parse_args()
    try:
        if args.timeout is not None and args.timeout <= 0:
            raise ValueError('Timeout must be positive')
        if args.command == 'resume':
            if not args.manifest:
                raise ValueError('Provide --manifest for resume')
            workflow(args)
        else:
            if not args.spec:
                raise ValueError('Provide --spec for this command')
            args.backend = args.backend or 'cli'
            args.script_encoding = args.script_encoding or 'utf-8'
            args.timeout = args.timeout or 90
            if args.command == 'plan':
                plan = preflight(args, args.operation)['public']
                if args.report:
                    target = Path(args.report).resolve()
                    with target.open('x', encoding='utf-8') as stream:
                        json.dump(plan, stream, ensure_ascii=False, indent=2)
                summary = ({'status': 'ready', 'operation': plan['operation'], 'tables': len(plan['tables']),
                            'graphs': len(plan['graphs']), 'results': len(plan['results']),
                            'native_steps': plan['native_steps'], 'report': args.report}
                           if args.compact else plan)
                print(json.dumps(summary, ensure_ascii=False))
            elif args.command == 'batch':
                if not args.output:
                    raise ValueError('Provide --output for batch')
                batch = Path(args.spec).resolve()
                jobs = json.loads(batch.read_text(encoding='utf-8-sig'))
                if not isinstance(jobs, list) or not jobs or not all(isinstance(j, str) for j in jobs):
                    raise ValueError('Batch is a nonempty list of export spec paths')
                specs = [str((batch.parent / job).resolve()) for job in jobs]
                args.command = 'export'
                for args.spec in specs:
                    preflight(args, 'export')
                for args.spec in specs:
                    workflow(args)
            else:
                if not args.output:
                    raise ValueError('Provide --output for replace/export')
                workflow(args)
    except KeyboardInterrupt:
        print(json.dumps({'status': 'interrupted', 'error': 'Run interrupted; use its manifest to resume'}, ensure_ascii=False), file=sys.stderr)
        return 130
    except Exception as error:
        print(json.dumps({'status': 'failed', 'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
