"""Exercise the normal quality gate against disposable, tracked fixtures."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class QualityGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='shelld-quality-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'scripts').mkdir()
        shutil.copy2(ROOT / 'Makefile', self.root / 'Makefile')
        shutil.copy2(ROOT / 'scripts/verify.py', self.root / 'scripts/verify.py')
        self.write_baseline({'exceptions': []})
        self.env = os.environ.copy()
        self.env.update(HOME=str(self.root), LC_ALL='C', GIT_CONFIG_NOSYSTEM='1')
        self.git('init', '-q')
        self.write('init.sh', '#!/bin/bash\nprintf "ok\\n"\n')
        self.write('bash/fixture.sh', '#!/bin/bash\nprintf "ok\\n"\n')
        self.write('common/fixture.sh', '#!/bin/bash\nprintf "ok\\n"\n')
        self.write('install/fixture.sh', '#!/bin/bash\nprintf "ok\\n"\n')
        self.write('zsh/fixture.sh', 'print -r -- "ok"\n')
        self.git('add', '.')

    def write_baseline(self, baseline):
        path = self.root / 'scripts/shellcheck-baseline.json'
        path.write_text(json.dumps(baseline))
        verifier = self.root / 'scripts/verify.py'
        source = verifier.read_text()
        lines = source.splitlines()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines = [f"BASELINE_SHA256 = '{digest}'" if line.startswith('BASELINE_SHA256 = ') else line for line in lines]
        verifier.write_text('\n'.join(lines) + '\n')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.root, env=self.env,
                       check=True, capture_output=True, timeout=10)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def verify(self, **env):
        return subprocess.run(['make', 'verify'], cwd=self.root,
                              env={**self.env, **env}, text=True,
                              capture_output=True, timeout=30)

    def test_valid_files_pass(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_bash_violation_fails_with_shellcheck_diagnostic(self):
        self.write('bash/fixture.sh', '#!/bin/bash\nif then\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SC107', result.stdout + result.stderr)

    def test_inline_suppression_fails(self):
        self.write('bash/fixture.sh', '#!/bin/bash\n# shellcheck disable=SC2199\nif [[ -n "${arr[@]}" ]]; then :; fi\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('inline ShellCheck suppression', result.stderr)

    def test_missing_shellcheck_fails(self):
        result = self.verify(SHELLCHECK=str(self.root / 'missing-shellcheck'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('shellcheck', (result.stdout + result.stderr).lower())

    def test_wrong_shellcheck_version_fails(self):
        fake = self.root / 'shellcheck-wrong-version'
        fake.write_text('#!/bin/sh\nprintf "ShellCheck - shell script analysis tool\\nversion: 0.10.0\\n"\n')
        fake.chmod(0o755)
        result = self.verify(SHELLCHECK=str(fake))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('0.11.0', result.stdout + result.stderr)

    def test_zsh_syntax_error_fails(self):
        self.write('zsh/fixture.sh', 'if then\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('fixture.sh', result.stdout + result.stderr)

    def test_missing_zsh_fails(self):
        result = self.verify(ZSH=str(self.root / 'missing-zsh'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('zsh', (result.stdout + result.stderr).lower())

    def test_baseline_expansion_fails(self):
        path = self.root / 'scripts/shellcheck-baseline.json'
        line = 'if [[ -n "${arr[@]}" ]]; then :; fi'
        self.write('bash/fixture.sh', '#!/bin/bash\n' + line + '\n')
        entry = {'file': 'bash/fixture.sh', 'code': 2199,
                 'line_sha256': hashlib.sha256(line.encode()).hexdigest(),
                 'owner': 'fixture', 'tracking': 'fixture',
                 'remove_when': 'fixed', 'reason': 'fixture'}
        path.write_text(json.dumps({'exceptions': [entry]}))
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('baseline changed', result.stderr)

    def test_baseline_matches_only_the_recorded_line_and_count(self):
        line = 'if [[ -n "${arr[@]}" ]]; then :; fi'
        entry = {'file': 'bash/fixture.sh', 'code': 2199,
                 'line_sha256': hashlib.sha256(line.encode()).hexdigest(),
                 'owner': 'fixture', 'tracking': 'fixture',
                 'remove_when': 'fixed', 'reason': 'fixture'}
        self.write_baseline({'exceptions': [entry]})
        self.write('bash/fixture.sh', '#!/bin/bash\n' + line + '\n')
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        self.write('bash/fixture.sh', '#!/bin/bash\n' + line + ' # changed\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unexpected SC2199', result.stderr)
        self.assertIn('stale baseline SC2199', result.stderr)

        self.write('bash/fixture.sh', '#!/bin/bash\n' + line + '\n' + line + '\n')
        result = self.verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unexpected SC2199', result.stderr)


if __name__ == '__main__':
    unittest.main()
