"""Check local documentation links and parse example commands without running jobs."""
import argparse
import contextlib
import io
from pathlib import Path
import re
import runpy
import shlex
import sys
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CLI = {'install_skill.py', 'prism_plot.py', 'prism_project.py', 'prism_workflow.py',
       'prism_analysis.py', 'prism_review.py', 'native_smoke.py', 'check_docs.py'}
DOCUMENTS = [ROOT / name for name in ('README.md', 'README_zh.md', 'references/workflows.md',
             'references/workflows.en.md', 'references/capabilities.md', 'references/capabilities.en.md',
             'references/migration.md', 'references/migration.en.md')]


class ParsedCommand(BaseException):
    pass


def check_command(command):
    tokens = shlex.split(command)
    relative = Path(tokens[1])
    if relative.parent.as_posix() != 'scripts' or relative.name not in CLI:
        raise ValueError('Example command must name a supported scripts/ entry point')
    script = ROOT / relative
    if not script.is_file():
        raise ValueError(f'Example script does not exist: {relative}')
    original = argparse.ArgumentParser.parse_args
    def parse_only(parser, args=None, namespace=None):
        original(parser, args, namespace)
        raise ParsedCommand()
    previous_path = list(sys.path)
    try:
        sys.path.insert(0, str(ROOT / 'scripts'))
        with patch.object(sys, 'argv', [str(script), *tokens[2:]]), \
             patch.object(argparse.ArgumentParser, 'parse_args', parse_only), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                runpy.run_path(str(script), run_name='__main__')
            except ParsedCommand:
                return
            except SystemExit as error:
                raise ValueError(f'Example arguments are invalid: {command}') from error
        raise ValueError(f'Example entry point did not parse arguments: {relative}')
    finally:
        sys.path[:] = previous_path


def check_documents(paths):
    counts = {'documents': 0, 'links': 0, 'commands': 0}
    for path in paths:
        path = Path(path).resolve()
        text = path.read_text(encoding='utf-8-sig')
        counts['documents'] += 1
        targets = re.findall(r'!?\[[^\]]*\]\(([^\s)]+)\)', text)
        targets += re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', text)
        for target in targets:
            target = target.strip('<>')
            url = urlsplit(target)
            if url.scheme or not url.path:
                continue
            linked = (path.parent / unquote(url.path)).resolve()
            if not linked.exists():
                raise ValueError(f'Missing local link in {path.name}: {target}')
            counts['links'] += 1
        for line in text.splitlines():
            if re.match(r'^python\s+scripts/[\w-]+\.py(?:\s|$)', line):
                check_command(line)
                counts['commands'] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='*', help='Markdown files; defaults to both READMEs and bilingual workflow, capability and migration guides')
    args = parser.parse_args()
    try:
        paths = args.paths or DOCUMENTS
        result = check_documents(paths)
        print(__import__('json').dumps({'status': 'passed', **result}))
    except (OSError, ValueError) as error:
        print(__import__('json').dumps({'status': 'failed', 'error': str(error)}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
