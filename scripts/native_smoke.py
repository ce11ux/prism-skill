"""Opt-in Windows native lifecycle checks; use a synthetic project, never research data."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import uuid
from unittest.mock import patch
import prism_plot as core
import prism_project as project


def processes():
    raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
        "@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^Prism.*\\.exe$' } | Select-Object ProcessId,CreationDate) | ConvertTo-Json -Compress"],
        text=True, encoding='utf-8')
    value = json.loads(raw or '[]')
    return sorted(value if isinstance(value, list) else [value], key=lambda x: x['ProcessId'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', required=True, type=Path)
    p.add_argument('--prism-exe', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    source = args.project.resolve(); before_hash = project.digest(source)
    root = args.output.resolve()/('lifecycle-'+uuid.uuid4().hex[:10]); root.mkdir(parents=True)
    baseline = processes(); results = []
    for case in ('success', 'error', 'timeout', 'interrupt'):
        marker, script = root/f'{case}.done', root/f'{case}.pzc'
        lines = ['CreateLog', f'Open {core.quoted(source)}']
        if case == 'success':
            lines += ['GoTo G 1', f'ExportPNG {core.quoted(root/"figure.png")} 100', 'Close', *core.completion_lines(marker)]
        elif case == 'error':
            lines += [f'Save {core.quoted(root/"missing"/"cannot-save.prism")}']
        # Timeout deliberately omits the completion marker.
        core.write_script(script, lines, 'gb18030')
        fired = False; sleep = time.sleep
        def interrupt_once(seconds):
            nonlocal fired
            if not fired and seconds == 0.25:
                fired = True
                raise KeyboardInterrupt('Synthetic interrupt after native launch')
            sleep(seconds)
        result = {'case': case}
        try:
            if case == 'interrupt':
                with patch.object(core.time, 'sleep', side_effect=interrupt_once):
                    execution = core.execute(args.prism_exe, script, marker, 30, backend='ole')
            else:
                execution = core.execute(args.prism_exe, script, marker, 8 if case == 'timeout' else 35, backend='ole')
            result.update(completed=True, execution=execution)
        except (Exception, KeyboardInterrupt) as e:
            result.update(completed=False, error=str(e), error_type=type(e).__name__)
        after = processes()
        runtime = script.with_suffix('.runtime.json')
        result['runtime'] = json.loads(runtime.read_text(encoding='utf-8-sig')) if runtime.exists() else None
        result['baseline_restored'] = after == baseline
        result['source_unchanged'] = project.digest(source) == before_hash
        results.append(result)
        core.save_manifest(root/'results.json', {'baseline': baseline, 'results': results})
        print(json.dumps({k: result[k] for k in ('case', 'completed', 'baseline_restored', 'source_unchanged')}, ensure_ascii=False), flush=True)
        if not result['baseline_restored'] or not result['source_unchanged']:
            raise RuntimeError('Native baseline/source changed; stop')
        if result['completed'] != (case == 'success'):
            raise RuntimeError('Unexpected native outcome')
        if not result['runtime'] or result['runtime']['status'] != 'clean':
            raise RuntimeError('Cleanup not verified')
    print(str(root/'results.json'))


if __name__ == '__main__': main()
