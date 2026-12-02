"""Run tests in a disposable, verified reconstruction of a redacted source tree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from imu_base_template import PLACEHOLDER, hydrate_board, read_base_fixture


def prepare_copy(source, destination, fixture, expected_hashes):
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or destination.is_symlink():
        raise ValueError('Source and destination must not be symlinks')
    source, destination = source.resolve(), destination.resolve()
    if not source.is_dir() or (source/'.git').exists():
        raise ValueError('Source must be a history-free source directory')
    if destination.exists() or destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError('Destination must be a new independent directory')
    if any(path.is_symlink() for path in source.rglob('*')):
        raise ValueError('Source tree must not contain symlinks')
    restored = {}
    for name, expected in expected_hashes.items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Invalid board path')
        data = (source/path).read_bytes()
        if data.count(PLACEHOLDER) != 1:
            raise ValueError('Expected one redacted marker in each board')
        restored[name] = hydrate_board(data, expected, fixture)
    try:
        shutil.copytree(source, destination, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
        for name, data in restored.items():
            (destination/name).write_bytes(data)
    except BaseException:
        if destination.exists():
            shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='History-free redacted source directory')
    parser.add_argument('--imu-base-fixture', type=Path, required=True, help='Exact 375-byte base fixture outside source')
    args = parser.parse_args()
    source_input = args.source.expanduser()
    if source_input.is_symlink():
        raise ValueError('Source must not be a symlink')
    source, fixture_path = source_input.resolve(), args.imu_base_fixture.expanduser().resolve()
    if fixture_path.is_relative_to(source):
        raise ValueError('Base fixture must be outside the source tree')
    fixture = read_base_fixture(fixture_path)
    from faceclaw_main import COMPONENTS
    from stock_main_frame import ASSETS
    profile = json.loads((source/'docs/data/original-boot-stock24-profile.json').read_text())
    expected = {'models/stock24/board.repl': profile['components']['board.repl']['sha256'],
                'models/stock24-main/board.repl': ASSETS['board.repl'],
                'models/faceclaw38/board.repl': COMPONENTS['board.repl']}
    with tempfile.TemporaryDirectory(prefix='blackwall-redacted-tests-') as folder:
        target = Path(folder)/'source'
        prepare_copy(source, target, fixture, expected)
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        for pattern in ('test_generic*.py', 'test_imu_base*.py', 'test_shared_board*.py',
                        'test_board_anchor*.py', 'test_package_capture_cli.py', 'test_imu_loader_preflight.py',
                        'test_redacted_source_runner.py', 'test_imu_bootstrap_diagnostic.py'):
            print('Running:', pattern, flush=True)
            result = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', pattern, '-q'],
                                    cwd=target, env=env)
            if result.returncode:
                return result.returncode
    print('Tests passed in a temporary hydrated copy; redacted source was not changed.')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print('Blackwall:', error, file=sys.stderr)
        raise SystemExit(2)
