import json
import builtins
from pathlib import Path
import platform
import os
import subprocess
import sys
import tempfile
import unittest
import venv
import zipfile
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import setup_simulator


class SimulatorSetupSafety(unittest.TestCase):
    def test_pip_install_ignores_inherited_remote_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probe_venv = root/'probe-venv'
            venv.EnvBuilder(with_pip=True).create(probe_venv)
            site_remote = 'https://invalid.example.invalid/site-wheels'
            env_remote = 'https://invalid.example.invalid/env-wheels'
            (probe_venv/'pip.conf').write_text(f'[global]\nfind-links = {site_remote}\n')
            config = root/'inherited-pip.conf'
            config.write_text(f'[global]\nfind-links = {env_remote}\n')
            inherited = os.environ.copy()
            inherited['PIP_CONFIG_FILE'] = str(config)
            with patch.dict(os.environ, inherited, clear=True):
                environment = setup_simulator._pip_install_environment()
            self.assertEqual(environment['PIP_CONFIG_FILE'], os.devnull)
            self.assertEqual(environment.get('HOME'), inherited.get('HOME'))
            self.assertEqual(environment.get('PATH'), inherited.get('PATH'))

            command = [str(probe_venv/'bin/python'), '-I', '-m', 'pip', '--isolated',
                       'config', 'debug']
            configured = subprocess.run(command, env=inherited, capture_output=True, text=True)
            self.assertEqual(configured.returncode, 0, configured.stderr)
            self.assertIn(site_remote, configured.stdout)
            self.assertIn(env_remote, configured.stdout)

            ignored = subprocess.run(command, env=environment, capture_output=True, text=True)
            self.assertEqual(ignored.returncode, 0, ignored.stderr)
            self.assertNotIn(site_remote, ignored.stdout+ignored.stderr)
            self.assertNotIn(env_remote, ignored.stdout+ignored.stderr)

    @unittest.skipUnless(platform.system() == 'Darwin' and platform.machine() == 'arm64' and sys.version_info[:2] == (3, 14), 'Pinned wheel set targets supported host')
    def test_missing_wheel_is_named_before_environment_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);wheels=root/'wheels';wheels.mkdir();output=root/'venv'
            with self.assertRaisesRegex(ValueError,'Missing pinned wheel:'):
                setup_simulator.setup(wheels,output)
            self.assertFalse(output.exists())
    def test_repository_output_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'outside the repository'):
            setup_simulator.setup(Path('/missing-wheels'), setup_simulator.ROOT/'local/new-venv')

    def test_existing_environment_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            marker = output/'preserved.txt'
            marker.write_text('existing environment')
            with self.assertRaisesRegex(ValueError, 'Output exists'):
                setup_simulator.setup(Path('/missing-wheels'), output)
            self.assertEqual(marker.read_text(), 'existing environment')
            self.assertEqual(list(output.iterdir()), [marker])

    @unittest.skipUnless(platform.system() == 'Darwin' and platform.machine() == 'arm64' and sys.version_info[:2] == (3, 14), 'Pinned wheel set targets macOS arm64 Python 3.14')
    def test_changed_wheel_is_rejected_before_creating_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            wheel = json.loads(setup_simulator.LOCKS['macos-arm64-py314'].read_text())['packages'][0]['wheel']
            (wheels/wheel).write_bytes(b'corrupt wheel')
            output = root/'new-venv'
            with self.assertRaisesRegex(ValueError, 'Wheel SHA256 mismatch'):
                setup_simulator.setup(wheels, output)
            self.assertFalse(output.exists())

    def _validate_linux_target(self, message, *, system='Linux', machine='aarch64', version=(3, 12), musl=(1, 2, 6), wheel_data=b'bad'):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            lock = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
            for package in lock['packages']:
                (wheels/package['wheel']).write_bytes(wheel_data)
            output = root/'new-venv'
            with patch.object(setup_simulator.platform, 'system', return_value=system), \
                 patch.object(setup_simulator.platform, 'machine', return_value=machine), \
                 patch.object(setup_simulator.sys, 'version_info', version), \
                 patch.object(setup_simulator, 'detect_musl_version', return_value=musl) as musl_probe:
                with self.assertRaisesRegex(ValueError, message):
                    setup_simulator.setup(wheels, output, 'linux-arm64-musl-py312')
                if system != 'Linux' or machine != 'aarch64' or list(version) != [3, 12]:
                    musl_probe.assert_not_called()
            self.assertFalse(output.exists())

    def test_linux_wrong_host_is_rejected_before_output_creation(self):
        self._validate_linux_target('requires linux aarch64 and Python 3.12', system='Darwin')

    def test_linux_wrong_architecture_is_rejected_before_output_creation(self):
        self._validate_linux_target('requires linux aarch64 and Python 3.12', machine='x86_64')

    def test_linux_wrong_python_is_rejected_before_output_creation(self):
        self._validate_linux_target('requires linux aarch64 and Python 3.12', version=(3, 11))

    def test_free_threaded_cpython_is_rejected_before_venv_creation(self):
        for gil_disabled, expected in ((1, 'GIL-enabled CPython'), (0, 'Missing pinned wheel:')):
            with self.subTest(gil_disabled=gil_disabled), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                wheels = root/'wheels';wheels.mkdir()
                output = root/'new-venv'
                with patch.object(setup_simulator.platform, 'system', return_value='Darwin'), \
                     patch.object(setup_simulator.platform, 'machine', return_value='arm64'), \
                     patch.object(setup_simulator.sys, 'version_info', (3, 14)), \
                     patch.object(setup_simulator.sysconfig, 'get_config_var', return_value=gil_disabled):
                    with self.assertRaisesRegex(ValueError, expected):
                        setup_simulator.setup(wheels, output, 'macos-arm64-py314')
                self.assertFalse(output.exists())

    def test_linux_unknown_or_old_musl_is_rejected_before_output_creation(self):
        self._validate_linux_target('requires musl libc >= 1.2.0', musl=None)
        self._validate_linux_target('requires musl libc >= 1.2.0', musl=(1, 1, 24))

    def test_linux_hash_mismatch_is_rejected_before_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            lock = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
            for package in lock['packages']:
                (wheels/package['wheel']).write_bytes(b'corrupt wheel')
            output = root/'new-venv'
            with patch.object(setup_simulator.platform, 'system', return_value='Linux'), \
                 patch.object(setup_simulator.platform, 'machine', return_value='aarch64'), \
                 patch.object(setup_simulator.sys, 'version_info', (3, 12)), \
                 patch.object(setup_simulator, 'detect_musl_version', return_value=(1, 2, 6)) as musl_probe:
                with self.assertRaisesRegex(ValueError, 'Wheel SHA256 mismatch'):
                    setup_simulator.setup(wheels, output, 'linux-arm64-musl-py312')
                musl_probe.assert_called_once_with()
            self.assertFalse(output.exists())

    def test_linux_target_is_explicit_and_invalid_target_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            wheels = Path(directory)/'wheels';wheels.mkdir()
            with self.assertRaisesRegex(ValueError, 'Unsupported simulator target'):
                setup_simulator.setup(wheels, Path(directory)/'unused-venv', 'linux-arm64')

    def test_linux_wrong_lock_is_rejected_before_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            lock = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
            lock['platform'] = 'linux-x86_64-musl'
            lock_path = root/'wrong-lock.json'
            lock_path.write_text(json.dumps(lock))
            output = root/'new-venv'
            with patch.dict(setup_simulator.LOCKS, {'linux-arm64-musl-py312': lock_path}):
                with self.assertRaisesRegex(ValueError, 'Wheel lock does not match selected target'):
                    setup_simulator.setup(wheels, output, 'linux-arm64-musl-py312')
            self.assertFalse(output.exists())

    def test_linux_lock_must_declare_python_and_musl_requirements(self):
        original = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
        malformed_locks = [
            ({'remove': 'musl_minimum'}, 'missing required libc minimum'),
            ({'set': ('musl_minimum', '1.2.0')}, 'Wheel lock must require musl libc'),
            ({'remove': 'python'}, 'missing required Python version'),
            ({'set': ('python', [3, 11])}, 'Wheel lock Python version'),
            ({'remove': 'packages'}, 'no valid package list'),
            ({'set': ('packages', [{}, {}])}, 'incomplete package entry'),
            ({'set': ('packages', [original['packages'][0], original['packages'][0]])}, 'duplicate package'),
            ({'set': ('package_wheel', '../escape.whl')}, 'unsafe wheel filename'),
            ({'set': ('package_wheel', '/tmp/escape.whl')}, 'unsafe wheel filename'),
            ({'set': ('package_wheel', 'not-a-wheel.zip')}, 'unsafe wheel filename'),
            ({'set': ('package_name', '  ')}, 'invalid package name'),
            ({'set': ('package_name', 'unicorn\n')}, 'invalid package name'),
            ({'set': ('package_version', '99.0')}, 'does not match approved pin'),
            ({'set': ('package_url', 'https://example.invalid/pkg.whl')}, 'does not match approved pin'),
        ]
        for change, message in malformed_locks:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                wheels = root/'wheels';wheels.mkdir()
                lock = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
                if 'remove' in change:
                    lock.pop(change['remove'])
                else:
                    key, value = change['set']
                    if key == 'package_wheel':
                        lock['packages'][0]['wheel'] = value
                    elif key == 'package_name':
                        lock['packages'][0]['name'] = value
                    elif key == 'package_version':
                        lock['packages'][0]['version'] = value
                    elif key == 'package_url':
                        lock['packages'][0]['url'] = value
                    else:
                        lock[key] = value
                lock_path = root/'malformed-lock.json'
                lock_path.write_text(json.dumps(lock))
                output = root/'new-venv'
                with patch.dict(setup_simulator.LOCKS, {'linux-arm64-musl-py312': lock_path}):
                    with self.assertRaisesRegex(ValueError, message):
                        setup_simulator.setup(wheels, output, 'linux-arm64-musl-py312')
                self.assertFalse(output.exists())

    def test_musl_probe_uses_reported_runtime_version(self):
        musl_maps = '1000-2000 r-xp 00000000 00:01 42 /lib/ld-musl-aarch64.so.1\n'
        glibc_maps = '1000-2000 r-xp 00000000 00:01 42 /lib/ld-linux-aarch64.so.1\n'
        mixed_maps = musl_maps + '2000-3000 r-xp 00000000 00:01 43 /lib/libc.so.6\n'
        result = type('Result', (), {'returncode': 1,
                                     'stdout': 'musl libc (aarch64)\nVersion 1.2.6\n'})()
        run = Mock(return_value=result)
        self.assertEqual(setup_simulator._musl_version_from_maps(musl_maps, run=run), (1, 2, 6))
        run.assert_called_once_with(['/lib/ld-musl-aarch64.so.1', '--version'], check=False, text=True,
            stdout=setup_simulator.subprocess.PIPE, stderr=setup_simulator.subprocess.STDOUT,
            stdin=setup_simulator.subprocess.DEVNULL, timeout=3)
        run.reset_mock()
        self.assertIsNone(setup_simulator._musl_version_from_maps(glibc_maps, run=run))
        self.assertIsNone(setup_simulator._musl_version_from_maps(mixed_maps, run=run))
        self.assertIsNone(setup_simulator._musl_version_from_maps(
            musl_maps.replace('.so.1', '.so.1 (deleted)'), run=run))
        run.assert_not_called()

    def test_wheel_symlink_escape_is_rejected_before_venv_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            outside = root/'outside.whl';outside.write_bytes(b'not reached')
            lock = json.loads(setup_simulator.LOCKS['linux-arm64-musl-py312'].read_text())
            (wheels/lock['packages'][0]['wheel']).symlink_to(outside)
            (wheels/lock['packages'][1]['wheel']).write_bytes(b'not reached')
            output = root/'venv'
            with patch.object(setup_simulator.platform, 'system', return_value='Linux'), \
                 patch.object(setup_simulator.platform, 'machine', return_value='aarch64'), \
                 patch.object(setup_simulator.sys, 'version_info', (3, 12)), \
                 patch.object(setup_simulator, 'detect_musl_version', return_value=(1, 2, 6)):
                with self.assertRaisesRegex(ValueError, 'Wheel resolves outside the wheel directory'):
                    setup_simulator.setup(wheels, output, 'linux-arm64-musl-py312')
            self.assertFalse(output.exists())

    def test_output_cannot_overlap_wheel_directory_or_be_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wheels = root/'wheels';wheels.mkdir()
            with self.assertRaisesRegex(ValueError, 'Output and wheel directories must be separate'):
                setup_simulator.validate(wheels, wheels/'venv')
            target = root/'target';target.mkdir()
            output_link = root/'output-link';output_link.symlink_to(target, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'Output must not be a symlink'):
                setup_simulator.validate(wheels, output_link)
            wheels_link = root/'wheels-link';wheels_link.symlink_to(wheels, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'Wheel directory must not be a symlink'):
                setup_simulator.validate(wheels_link, root/'new-venv')

    def test_wheel_tag_and_requires_python_are_checked(self):
        target = 'linux-arm64-musl-py312'
        contract = dict(setup_simulator.PACKAGE_CONTRACTS[target]['unicorn'])
        package = {'version': contract['version']}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/contract['wheel']
            def create_wheel(tag, requires_python):
                with zipfile.ZipFile(path, 'w') as archive:
                    archive.writestr('unicorn-2.1.4.dist-info/WHEEL',
                                     f'Wheel-Version: 1.0\nTag: {tag}\n')
                    archive.writestr('unicorn-2.1.4.dist-info/METADATA',
                                     f'Name: unicorn\nVersion: 2.1.4\nRequires-Python: {requires_python}\n')
            create_wheel(contract['tag'], contract['requires_python'])
            original_import = builtins.__import__
            def reject_pip_import(name, *args, **kwargs):
                if name == 'pip' or name.startswith('pip.'):
                    raise AssertionError('wheel validation must not import pip')
                return original_import(name, *args, **kwargs)
            with patch('builtins.__import__', side_effect=reject_pip_import):
                setup_simulator.validate_wheel_metadata(path, 'unicorn', package, contract, [3, 12], target)
            create_wheel('cp37-abi3-manylinux_2_17_aarch64', contract['requires_python'])
            with self.assertRaisesRegex(ValueError, 'metadata does not match'):
                setup_simulator.validate_wheel_metadata(path, 'unicorn', package, contract, [3, 12], target)
            incompatible = {**contract, 'requires_python': '>=3.14'}
            create_wheel(contract['tag'], '>=3.14')
            with self.assertRaisesRegex(ValueError, 'incompatible with selected Python/platform'):
                setup_simulator.validate_wheel_metadata(path, 'unicorn', package, incompatible, [3, 12], target)


if __name__ == '__main__':
    unittest.main()
