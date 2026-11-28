#!/usr/bin/env python3
"""Run the repository's non-mutating shell quality checks from its root."""
import collections
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
VERSION = '0.11.0'
BASELINE_SHA256 = '812a0838ac9022338d64be09b87e1dbd62ab9bbeb9a39b6e72b1f13341c9e998'


def run(args):
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True)


def main():
    try:
        listing = run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'])
        if listing.returncode:
            raise ValueError('git ls-files failed: ' + listing.stderr.strip())
        paths = sorted(set(p for p in listing.stdout.split('\0') if p))
        shell_files = [p for p in paths if p.endswith('.sh')]
        bash_files = [p for p in shell_files if p == 'init.sh' or p.startswith(('common/', 'bash/', 'install/'))]
        zsh_files = [p for p in shell_files if p == 'init.sh' or p.startswith(('common/', 'zsh/'))]
        if not bash_files or not zsh_files:
            raise ValueError('shell source selection is empty')
        baseline_bytes = (ROOT / 'scripts/shellcheck-baseline.json').read_bytes()
        if hashlib.sha256(baseline_bytes).hexdigest() != BASELINE_SHA256:
            raise ValueError('ShellCheck baseline changed; review and update the pinned digest')
        baseline = json.loads(baseline_bytes)
        entries = baseline['exceptions']
        expected = collections.Counter()
        for entry in entries:
            if set(entry) != {'file', 'code', 'line_sha256', 'owner', 'tracking', 'remove_when', 'reason'} or not all(entry.values()):
                raise ValueError('invalid baseline entry')
            if entry['file'] not in bash_files or not isinstance(entry['code'], int):
                raise ValueError('baseline entry outside Bash scope')
            expected[(entry['file'], entry['code'], entry['line_sha256'])] += 1
        for path in bash_files:
            for number, line in enumerate((ROOT / path).read_text().splitlines(), 1):
                if re.search(r'#\s*shellcheck\s+.*\bdisable\s*=', line):
                    raise ValueError(f'{path}:{number}: inline ShellCheck suppression is not allowed')
        shellcheck = os.environ.get('SHELLCHECK', 'shellcheck')
        version = run([shellcheck, '--version'])
        if version.returncode or f'version: {VERSION}' not in version.stdout.splitlines():
            raise ValueError(f'ShellCheck {VERSION} is required')
        checked = run([shellcheck, '--norc', '-s', 'bash', '-S', 'error', '-f', 'json', *bash_files])
        if checked.returncode not in (0, 1):
            raise ValueError('ShellCheck failed: ' + checked.stderr.strip())
        actual = collections.Counter()
        diagnostics = json.loads(checked.stdout)
        for diagnostic in diagnostics:
            path = diagnostic['file']
            if path not in bash_files or diagnostic['level'] != 'error':
                raise ValueError('unexpected ShellCheck diagnostic')
            lines = (ROOT / path).read_text().splitlines()
            line = lines[diagnostic['line'] - 1]
            digest = hashlib.sha256(line.encode()).hexdigest()
            actual[(path, diagnostic['code'], digest)] += 1
        unexpected = actual - expected
        stale = expected - actual
        if unexpected or stale:
            for (path, code, _), count in sorted(unexpected.items()):
                print(f'{path}: unexpected SC{code} ({count})', file=sys.stderr)
            for (path, code, _), count in sorted(stale.items()):
                print(f'{path}: stale baseline SC{code} ({count})', file=sys.stderr)
            return 1
        zsh = os.environ.get('ZSH', 'zsh')
        for path in zsh_files:
            result = run([zsh, '-n', path])
            if result.returncode:
                print(f'Zsh syntax failed: {path}\n{result.stderr}', file=sys.stderr)
                return 1
        print(f'ShellCheck {VERSION}: {len(bash_files)} Bash files; Zsh syntax: {len(zsh_files)} files; {sum(expected.values())} known diagnostics')
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError, json.JSONDecodeError) as exc:
        print(f'verify: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
