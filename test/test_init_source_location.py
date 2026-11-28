import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ZSH = Path(os.environ.get('ZSH', '/usr/bin/zsh'))
TARGETS = (
    'init.sh', 'common/init.sh', 'common/ls_color/init.sh',
    'common/input_method/init.sh', 'common/golang/init.sh',
    'common/environment/init.sh', 'common/aliases/init.sh',
    'bash/init.sh', 'bash/history/init.sh',
)


class InitSourceLocationTests(unittest.TestCase):
    def test_nested_source_resolves_each_init_directory(self):
        if not ZSH.is_absolute() or not ZSH.is_file() or not os.access(ZSH, os.X_OK):
            raise RuntimeError(f'ZSH must be an executable absolute path: {ZSH}')
        for shell in ('bash', 'zsh'):
            for target in TARGETS:
                for relative in (False, True):
                    with self.subTest(shell=shell, target=target, relative=relative):
                        self.check_location(shell, target, relative)

    def check_location(self, shell, target, relative):
        with tempfile.TemporaryDirectory(prefix='shelld source : ') as temp:
            base = Path(temp)
            tree = base / 'fixture tree:one'
            work = base / 'external cwd'
            work.mkdir()
            init = tree / target
            init.parent.mkdir(parents=True, exist_ok=True)
            init.write_text((ROOT / target).read_text())

            if target == 'init.sh':
                for name in ('common/init.sh', 'bash/init.sh', 'zsh/init.sh'):
                    stub = tree / name
                    stub.parent.mkdir(parents=True, exist_ok=True)
                    stub.write_text('printf "loaded=%s\\n" "$TEST_SOURCE_DIR/' + name + '"\n')
            elif target == 'common/init.sh':
                (init.parent / 'load_functions.sh').write_text(
                    'printf "loaded=%s\\n" "$TEST_SOURCE_DIR/load_functions.sh"\n')

            wrapper = base / 'nested wrapper.sh'
            wrapper.write_text('source "$1"\n')
            source_path = os.path.relpath(init, work) if relative else str(init)
            expected_dir = os.path.dirname(source_path)
            setup = '''
                if [ -n "${ZSH_VERSION-}" ] && [ -n "${SHELLD_ZSH_MODULE_DIR-}" ]; then
                    module_path=("$SHELLD_ZSH_MODULE_DIR")
                fi
                dirname() { printf '%s\\n' "${1%/*}"; }
                uname() { printf '%s\\n' Linux; }
                load_dir_files() { printf 'dir=%s\\n' "$1"; }
                load_dirs_init() { printf 'dir=%s\\n' "$1"; }
                unset_load_functions() { :; }
                TEST_SOURCE_DIR=$3
                source "$1" "$2"
            '''
            command = ['/usr/bin/bash', '--noprofile', '--norc'] if shell == 'bash' else [str(ZSH), '-f']
            result = subprocess.run(
                [*command, '-c', setup, shell, str(wrapper), source_path, expected_dir],
                cwd=work, env={'HOME': str(base), 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
                               'SHELLD_ZSH_MODULE_DIR': os.environ.get('ZSH_MODULE_DIR', '')},
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            if target == 'init.sh':
                expected = [f'loaded={expected_dir}/common/init.sh',
                            f'loaded={expected_dir}/{shell}/init.sh']
            elif target == 'common/init.sh':
                expected = [f'loaded={expected_dir}/load_functions.sh', f'dir={expected_dir}']
            else:
                expected = [f'dir={expected_dir}']
            self.assertEqual(result.stdout.splitlines(), expected, result.stderr)


if __name__ == '__main__':
    unittest.main()
