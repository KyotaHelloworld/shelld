"""Exercise shared loaders in real shells using only disposable files."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ZSH = Path(os.environ.get('ZSH', '/usr/bin/zsh'))


class LoadFunctionsTests(unittest.TestCase):
    def setUp(self):
        if not ZSH.is_absolute() or not ZSH.is_file() or not os.access(ZSH, os.X_OK):
            raise RuntimeError(f'ZSH must be an executable absolute path: {ZSH}')
        self.tmp = tempfile.TemporaryDirectory(prefix='shelld-load-')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.home = self.base / 'home'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': '/usr/bin', 'LANG': 'C',
                    'SHELLD_ZSH_MODULE_DIR': os.environ.get('ZSH_MODULE_DIR', '')}

    def run_loader(self, shell, function, directory, *excludes):
        flags = ['--noprofile', '--norc'] if shell == 'bash' else ['-f']
        result = subprocess.run(
            [str(ZSH) if shell == 'zsh' else '/usr/bin/bash', *flags, '-c',
             'if [ -n "${ZSH_VERSION-}" ] && [ -n "${SHELLD_ZSH_MODULE_DIR-}" ]; then module_path=("$SHELLD_ZSH_MODULE_DIR"); fi; source "$1"; function_name=$2; shift 2; "$function_name" "$@"',
             'fixture', str(ROOT / 'common/load_functions.sh'), function,
             str(directory), *excludes],
            env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_files_are_excluded_by_complete_name(self):
        files = self.base / 'files'
        files.mkdir()
        for name in ('init.sh', 'alpha.sh beta.sh', 'alpha.sh', 'beta.sh',
                     'literal[1].sh', 'literal1.sh', 'ordinary.sh'):
            (files / name).write_text("printf '%s\\n' '" + name + "'\n")
        expected = {'alpha.sh', 'beta.sh', 'literal1.sh', 'ordinary.sh'}
        for shell in ('bash', 'zsh'):
            with self.subTest(shell=shell):
                loaded = self.run_loader(shell, 'load_dir_files', files,
                                         'alpha.sh beta.sh', 'literal[1].sh')
                self.assertEqual(set(loaded), expected)
                self.assertEqual(len(loaded), len(expected))
                all_loaded = self.run_loader(shell, 'load_dir_files', files)
                self.assertEqual(set(all_loaded), expected | {'alpha.sh beta.sh', 'literal[1].sh'})

    def test_directories_are_excluded_by_complete_name(self):
        dirs = self.base / 'dirs'
        dirs.mkdir()
        for name in ('alpha beta', 'alpha', 'beta', 'literal[1]', 'literal1', 'ordinary'):
            (dirs / name).mkdir()
            (dirs / name / 'init.sh').write_text("printf '%s\\n' '" + name + "'\n")
        expected = {'alpha', 'beta', 'literal1', 'ordinary'}
        for shell in ('bash', 'zsh'):
            with self.subTest(shell=shell):
                loaded = self.run_loader(shell, 'load_dirs_init', dirs,
                                         'alpha beta', 'literal[1]')
                self.assertEqual(set(loaded), expected)
                self.assertEqual(len(loaded), len(expected))
                all_loaded = self.run_loader(shell, 'load_dirs_init', dirs)
                self.assertEqual(set(all_loaded), expected | {'alpha beta', 'literal[1]'})


if __name__ == '__main__':
    unittest.main()
