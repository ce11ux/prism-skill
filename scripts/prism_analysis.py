"""Change a supported native two-sample analysis, preserving its graph and raw data."""
import argparse
import copy
import csv
import io
import json
from pathlib import Path
import sys
import uuid
import zipfile
import prism_plot as core
import prism_project as project

METHODS = {'paired-t': 'PAIRED_T_TEST', 'welch-t': 'WELCH_T_TEST',
           'student-t': 'UNPAIRED_T_TEST'}
PRIMARY = {'PAIRED_T_TEST': ('pairedTTestModel', 'pairedTTest'),
           'WELCH_T_TEST': ('welchTTestModel', 'welchTTest'),
           'UNPAIRED_T_TEST': ('unpairedTTestModel', 'unpairedTTest')}


def read_json(z, name):
    return json.loads(z.read(name))


def rewrite_archive(source, target, replacements):
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as out:
        for entry in source.infolist():
            data = replacements.get(entry.filename)
            if data is None:
                data = source.read(entry.filename)
            # ZipFile writes mutate ZipInfo offsets; keep source entries intact.
            out.writestr(copy.copy(entry), data)


def raw_invariants(z):
    doc = read_json(z, 'document.json')
    result = {'data_sheet_ids': doc['sheets']['data']}
    for sid in doc['sheets']['data']:
        sheet = read_json(z, f'data/sheets/{sid}/sheet.json')
        table = sheet['table']
        result['table:'+sid] = table
        result['csv:'+sid] = z.read(f'data/tables/{table["uid"]}/data.csv')
        for did in table['dataSets']:
            result['set:'+did] = read_json(z, f'data/sets/{did}.json')
        if table.get('rowTitlesDataSet'):
            did = table['rowTitlesDataSet']
            result['set:'+did] = read_json(z, f'data/sets/{did}.json')
    return result


def inputs(z, uid):
    sheet = read_json(z, f'analyses/{uid}/sheet.json')
    if len(sheet.get('inputSheets', [])) != 1 or len(sheet.get('inputDataSets', [])) != 2:
        raise ValueError('Only two datasets from one raw Column table are supported')
    sid = sheet['inputSheets'][0]['uid']
    table = read_json(z, f'data/sheets/{sid}/sheet.json')['table']
    ids = table['dataSets']
    if table.get('format') != 'column' or table.get('dataFormat') != 'y_single' or len(ids) != 2:
        raise ValueError('Requires exactly two raw single-Y columns')
    if set(ids) != {d['uid'] for d in sheet['inputDataSets']}:
        raise ValueError('Analysis inputs do not match the raw columns')
    for did in ids:
        ds = read_json(z, f'data/sets/{did}.json')
        if any(rep.get('cellAttributes') for rep in ds.get('replicates', [])):
            raise ValueError('Cell annotations/exclusions require native UI review')
    rawname = f'data/tables/{table["uid"]}/data.csv'
    rows = list(csv.reader(io.StringIO(z.read(rawname).decode('utf-8-sig'))))
    offset = 1 if table.get('rowTitlesDataSet') else 0
    if any(len(row) != offset+2 for row in rows):
        raise ValueError('Unexpected native CSV shape')
    values = [[core.number(v, i+1, j+1) for j, v in enumerate(row[offset:])] for i,row in enumerate(rows)]
    return sheet, rawname, values


def validate_design(rows, method, paired_rows=False, equal_variance=False):
    if method == 'paired-t' and not paired_rows:
        raise ValueError('Paired t requires --paired-rows: each row must be the same experimental unit')
    if method == 'student-t' and not equal_variance:
        raise ValueError('Student t requires an explicit --equal-variance assumption')
    for j in range(2):
        if sum(row[j] is not None for row in rows) < 2:
            raise ValueError('Each column requires at least two observations')
    if method == 'paired-t' and any((r[0] is None) != (r[1] is None) for r in rows):
        raise ValueError('Asymmetric missing values would break pairing')


def summary(z, uid):
    params = read_json(z, f'analyses/{uid}/parameters.json')
    result = read_json(z, f'analyses/{uid}/results.json')
    found = []
    def walk(value, path):
        if isinstance(value, dict):
            for key, item in value.items():
                here = path+'/'+key
                if key == 'pValue':
                    role = ('variance_diagnostic' if 'variance' in here.lower() else
                            'pairing_correlation' if 'pearson' in here.lower() else 'analysis_result')
                    found.append({'native_path': here, 'native_value': item, 'role': role})
                else:
                    walk(item, here)
    walk(result.get('content', {}), 'content')
    model_key, test_key = PRIMARY[params['content']['experimentalDesign']]
    primary = result['content'][model_key][test_key]
    return {'analysis_id': uid, 'parameters': params['content'],
            'status': result.get('content', {}).get('status'), 'p_values': found,
            'primary_test': {'native_path': f'content/{model_key}/{test_key}', **primary},
            'descriptive_statistics': result['content'].get('descriptiveStatistics'),
            'native_result': result['content']}


def run(args):
    src = Path(args.project).resolve()
    source_hash = project.digest(src)
    with zipfile.ZipFile(src) as z:
        doc = read_json(z, 'document.json')
        aids = doc['sheets']['analyses']
        if not 1 <= args.analysis_index <= len(aids):
            raise ValueError('Analysis index out of range')
        uid = aids[args.analysis_index-1]
        if not 1 <= args.graph_index <= len(doc['sheets']['graphs']):
            raise ValueError('Graph index out of range')
        sheet, rawname, rows = inputs(z, uid)
        validate_design(rows, args.method, args.paired_rows, args.equal_variance)
        gid = doc['sheets']['graphs'][args.graph_index-1]
        graph = read_json(z, f'graphs/{gid}/sheet.json')
        if set(graph.get('inputDataSets', [])) != {d['uid'] for d in sheet['inputDataSets']}:
            raise ValueError('Selected graph must show exactly the two analysis input datasets')
        paramname = f'analyses/{uid}/parameters.json'
        params = read_json(z, paramname)
        if params.get('$id') != 'analyses/two_sample_tests/parameters.schema.json':
            raise ValueError('Unsupported analysis schema')
        if params['content'].get('experimentalDesign') not in METHODS.values():
            raise ValueError('Unsupported source analysis design')
        old = params['content']['experimentalDesign']
        params['content']['experimentalDesign'] = METHODS[args.method]
        params['content']['options']['pValueTailType'] = 'P_VALUE_TWO_TAILED'
        sheet['title'] = args.method + ' (two-sided)'
        root = Path(args.output).resolve()/('analysis-'+uuid.uuid4().hex[:12])
        work = root/'_work'; work.mkdir(parents=True)
        prepared = work/'prepared.prism'
        rewrite_archive(z, prepared, {paramname: json.dumps(params).encode('utf-8'),
                        f'analyses/{uid}/sheet.json': json.dumps(sheet).encode('utf-8')})
        raw_before = raw_invariants(z)
        other_params = {a: z.read(f'analyses/{a}/parameters.json') for a in aids if a != uid}
    target=root/'analysis.prism'; marker=work/'done.txt'; script=work/'analysis.pzc'
    manifest={'status':'preparing','source':str(src),'source_sha256':source_hash,
              'method':args.method,'previous_method':old,'experimental_unit':args.unit,
              'paired_rows':args.paired_rows,'equal_variance':args.equal_variance,
              'analysis_id':uid,'graph_id':gid,'annotation_verification':'preview_required',
              'analysis_index':args.analysis_index,'graph_index':args.graph_index}
    core.save_manifest(root/'manifest.json',manifest)
    lines=['CreateLog',f'Open {core.quoted(prepared)}','RecalcAll',
           f'GoTo R {args.analysis_index} V1',f'ExportTable {core.quoted(root/"statistics.txt")}',
           f'GoTo G {args.graph_index}',f'ExportPNG {core.quoted(root/"figure.png")} 300',
           f'ExportPDF {core.quoted(root/"figure.pdf")} RGB',f'Save {core.quoted(target)}',
           f'Save {core.quoted(root/"template.pzfx")}','Close',*core.completion_lines(marker)]
    core.write_script(script,lines,encoding=args.script_encoding)
    try:
        manifest['execution']=core.execute(core.find_prism(args.prism_exe),script,marker,args.timeout,backend=args.backend)
        core.validate_prism_project(target)
        with zipfile.ZipFile(target) as z:
            actual=read_json(z,paramname)
            if actual['content'] != params['content']: raise RuntimeError('Native analysis parameters did not match requested settings')
            if raw_invariants(z)!=raw_before: raise RuntimeError('Raw data or dataset metadata changed')
            for a,data in other_params.items():
                if z.read(f'analyses/{a}/parameters.json')!=data: raise RuntimeError('Another analysis changed')
            result=summary(z,uid)
            if (result['status'] or {}).get('error') != 'VALID': raise RuntimeError('Native analysis reported invalid results')
            if result['primary_test'].get('status') != 'VALID': raise RuntimeError('Primary test did not produce valid results')
        for fmt in ['png','pdf']: core.validate_export(root/f'figure.{fmt}',fmt)
        core.parse_template(root/'template.pzfx')
        if project.digest(src)!=source_hash: raise RuntimeError('Source changed concurrently')
        core.save_manifest(root/'results.json',result)
        manifest.update(status='exported_preview_pending',project=str(target),results=str(root/'results.json'),
                        template=str(root/'template.pzfx'),raw_data_unchanged=True,source_unchanged=True)
    except Exception as e:
        manifest.update(status='failed',error=str(e));raise
    finally:
        core.save_manifest(root/'manifest.json',manifest)
        print(json.dumps(core.output_summary(manifest, root/"manifest.json") if getattr(args,"compact",False) else manifest,ensure_ascii=False,indent=None if getattr(args,"compact",False) else 2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compact',action='store_true')
    p.add_argument('--project',required=True);p.add_argument('--output',required=True)
    p.add_argument('--method',choices=METHODS,required=True)
    p.add_argument('--unit',required=True,help='Independent experimental unit, not the graph dot label')
    p.add_argument('--paired-rows',action='store_true');p.add_argument('--equal-variance',action='store_true')
    p.add_argument('--analysis-index',type=int,default=1);p.add_argument('--graph-index',type=int,default=1)
    p.add_argument('--backend',choices=['cli','ole'],default='cli');p.add_argument('--prism-exe')
    p.add_argument('--script-encoding',choices=['utf-8','gb18030'],default='utf-8')
    p.add_argument('--timeout',type=float,default=60)
    a=p.parse_args()
    if not a.unit.strip() or a.timeout<=0:p.error('Unit must be nonempty and timeout positive')
    try:run(a)
    except Exception as e:print(str(e),file=sys.stderr);return 1
    return 0


if __name__=='__main__':sys.exit(main())
