"""Install a whitelist copy without overwriting an existing skill. No registry changes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
TOP = {'SKILL.md', 'README.md', 'README_zh.md', 'LICENSE', 'NOTICE', 'CHANGELOG.md'}
FOLDERS = {'scripts', 'assets', 'references', 'agents', 'examples', 'docs'}
SUFFIXES = {'.py', '.ps1', '.md', '.json', '.yaml', '.pzfx', '.csv', '.png', '.pdf'}


def public_files(root=ROOT):
    for p in sorted(root.rglob('*')):
        relative = p.relative_to(root)
        if p.is_symlink():
            raise ValueError(f'Symlinks are not packaged: {relative}')
        if not p.is_file() or '__pycache__' in relative.parts:
            continue
        if relative.as_posix() in TOP or (relative.parts[0] in FOLDERS and p.suffix in SUFFIXES):
            yield p


def install(target, dry_run=False):
    target = target.expanduser().resolve()
    if target.exists() or target.is_relative_to(ROOT) or ROOT.is_relative_to(target):
        raise ValueError('Target exists or overlaps source; move the old installation to an external backup first')
    files = list(public_files())
    receipt = {'source': str(ROOT), 'target': str(target), 'utc': datetime.now(timezone.utc).isoformat(),
               'files': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    if dry_run:
        return {'status': 'dry_run', 'target': str(target), 'files': len(files)}
    target.mkdir(parents=True, exist_ok=False)
    for p in files:
        dest = target/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != receipt['files'][p.relative_to(ROOT).as_posix()]:
            raise RuntimeError('Installed hash mismatch; keep failed copy for inspection')
    receipt_path = target.parent.parent/('prism-skill-install-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.json')
    with receipt_path.open('x', encoding='utf-8') as stream:
        json.dump(receipt, stream, indent=2)
    return {'status': 'installed', 'target': str(target), 'files': len(files), 'receipt': str(receipt_path)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target', type=Path, default=Path.home()/'.codex/skills/prism-skill')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    try:
        print(json.dumps(install(args.target, args.dry_run)))
    except Exception as e:
        print(json.dumps({'status': 'failed', 'error': str(e)}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__': sys.exit(main())
