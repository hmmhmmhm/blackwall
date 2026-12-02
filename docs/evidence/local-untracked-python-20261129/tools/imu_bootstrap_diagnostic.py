"""Run a bounded, isolated IMU request capture from this checkout or an exact historical redacted source.

Diagnostic only: the synthetic board cannot establish boot or device validity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

MARKER = b'__BLACKWALL_IMU_FIXTURE_REQUIRED__'
FILES = {
    'models/stock24/board.repl': ('3c45b0198fc8f5e38866dffef28bf8d43073ade6348edfded8aa0b667584898f', '5dee5e85f2213d92e21a16479f307fab572e3c2f3c4ffe40703b8c08e615d234'),
    'docs/data/original-boot-stock24-profile.json': ('d12c54784df5da10fdc277c31adc638057299c3a915c719e3da9039d63ba3664', '0488803fc6f58ab91a9e4fd998a38b138b937373e34c41fe99c66c9a6ade7a8b'),
    'models/generic-main/shared-board-delta.json': ('d9457431c84abbaa97c8ae49146e250726610c9ece01019021529f990e59e834', 'e53ebbfc4cca7c627485f922dfeafb64b9fcaecf640ca70bde64e6c5595630d1'),
    'tools/shared_board.py': ('c773bfd44b2157bb945863810941c587a2f0f0f85c8f52be47f123ac944db6b7', '787265665563544f255fb2862cde5279fa35f543caa707c9862b62206a74291a'),
}
BASE = b'84c94e1e2196e3f29766a07068585f7572aa6c0b5e0fdf78419e3684f4e4f72a'
BOARD = b'2340b699e8d5ce6ed3f9462ea22f4ad03326648dd3d5d74e91deffc2a979d475'
ZERO_BASE = FILES['models/stock24/board.repl'][1].encode()
ZERO_BOARD = b'8dff0316413b0240a70694a5b55fff371935a3f32a63532e8c01c9df235764ef'
CHECKOUT_STRICT_SHA256 = '8497294db0e5a780c96daa32ec82f974da5779b578ed2a3fd2657602d79fe93c'
HISTORICAL_STRICT_SHA256 = '91041a9b07f903113ef4e57ab70fd63e4cb30a73b42d9bedd695ac6451f58a9d'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_source_manifest(source, manifest):
    """Compare every copied regular file against a caller-authenticated manifest."""
    raw = manifest.read_bytes()
    document = json.loads(raw)
    entries = document.get('files') if isinstance(document, dict) else None
    if not isinstance(entries, dict) or not entries:
        raise ValueError('Invalid source manifest')
    for name, expected in entries.items():
        if (not isinstance(name, str) or not name or Path(name).is_absolute()
                or '..' in Path(name).parts or not isinstance(expected, str)
                or len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected)):
            raise ValueError('Invalid source manifest entry')
    actual = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    if actual != set(entries):
        raise ValueError('Source manifest file set mismatch')
    for name, expected in entries.items():
        with (source / name).open('rb') as stream:
            sha = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                sha.update(chunk)
        if sha.hexdigest() != expected:
            raise ValueError('Source manifest hash mismatch: ' + name)
    return digest(raw)


def is_expected_model_stop(observation):
    # The pinned zero-board reports one rejected four-byte IOM4 peer transfer
    # at the diagnostic register offset. The snapshot does not establish order.
    accesses = observation.get('unhandled_accesses')
    if (observation.get('stop_reason') != 'machine-stopped'
            or observation.get('lockup') is not False
            or observation.get('error', '') != ''
            or observation.get('cleanup_error', '') != ''
            or not isinstance(accesses, list) or len(accesses) != 1):
        return False
    access = accesses[0]
    faults = observation.get('cpu_faults')
    system = observation.get('system_control')
    display = observation.get('display')
    if not all(isinstance(record, dict) for record in (access, faults, system, display)):
        return False
    if (access.get('name') != 'iom4' or access.get('operation') != 'peer-write'
            or display.get('fault') != ''):
        return False
    return all(type(value) is int and value == expected for value, expected in (
        (access.get('accesses'), 1),
        (access.get('address'), 0x40054120),
        (access.get('value'), 4),
        (faults.get('cfsr'), 0),
        (faults.get('hfsr'), 0),
        (observation.get('memory_policy_violations'), 0),
        (system.get('violations'), 0),
        (display.get('rejections'), 0),
    ))


def validate_invocation(report, input_hash, returncode, input_kind='package', *, historical_source=False):
    if not isinstance(report, dict):
        raise ValueError('Invalid diagnostic report')
    info, package, observation = (report.get(k) for k in ('input', 'package', 'observation'))
    if not all(isinstance(x, dict) for x in (info, observation)):
        raise ValueError('Missing diagnostic invocation identity')
    if input_kind == 'package':
        valid_input = (isinstance(package, dict) and package.get('package_sha256') == input_hash
                       and package.get('raw_sha256') == info.get('sha256'))
    elif input_kind == 'raw':
        valid_input = (info.get('sha256') == input_hash and info.get('source_sha256') == input_hash
                       and type(info.get('offset')) is int and info['offset'] == 0)
    else:
        raise ValueError('Invalid diagnostic input type')
    observer = info.get('imu_feature_observer')
    expected_strict = HISTORICAL_STRICT_SHA256 if historical_source else CHECKOUT_STRICT_SHA256
    if (info.get('entry') != 'main-reset' or info.get('board') != 'shared-experimental'
            or type(info.get('virtual_seconds')) is not int or info['virtual_seconds'] != 12
            or type(info.get('wall_seconds')) is not int or info['wall_seconds'] != 120
            or info.get('model_sha256') != {'strict.cs': expected_strict, 'board.repl': ZERO_BOARD.decode()}
            or not isinstance(observer, dict) or observer.get('scope') != 'experimental-read-only'
            or observer.get('observer_sha256') != '2dbed320f7ca4de3dbf56978905c00ec4c8cd8ebd0ca3383ba17f5e45b464323'
            or not valid_input
            or not isinstance(info.get('sha256'), str) or len(info['sha256']) != 64
            ):
        raise ValueError('Diagnostic invocation identity mismatch')
    if returncode == 2:
        if not is_expected_model_stop(observation):
            raise ValueError('Diagnostic runner failure is not the expected IMU model stop')
    elif returncode != 0:
        raise ValueError('Diagnostic runner terminated unexpectedly: ' + str(returncode))


def validate_capture(report, path):
    if not isinstance(report, dict) or not isinstance(report.get('observation'), dict):
        raise ValueError('Invalid diagnostic report')
    capture = report['observation'].get('imu_feature_capture')
    if not isinstance(capture, dict):
        raise ValueError('Invalid diagnostic capture record')
    address = capture.get('guest_address')
    if (capture.get('status') != 'captured' or type(capture.get('matches')) is not int
            or capture['matches'] != 1 or type(capture.get('size')) is not int or capture['size'] != 375
            or type(address) is not int or not 0x20000000 <= address <= 0x20380000 - 375
            or capture.get('provenance') != 'guest-request-at-observed-call'
            or path.is_symlink() or not path.is_file()):
        raise ValueError('IMU request capture is absent, ambiguous or invalid')
    from generic_main_probe import read_bounded_image
    if path.parent.is_symlink():
        raise ValueError('Unsafe IMU export directory')
    data = read_bounded_image(path, 375, 'IMU request capture exceeds 375 bytes')
    if len(data) != 375 or digest(data) != capture.get('sha256'):
        raise ValueError('IMU request capture size or hash mismatch')
    return digest(data)


def prepare_diagnostic(source):
    """Transform the exact redacted v2 sources inside a disposable copy only."""
    for name, (expected, _) in FILES.items():
        if digest((source / name).read_bytes()) != expected:
            raise ValueError('Unsupported redacted diagnostic source: ' + name)
    board = source / 'models/stock24/board.repl'
    data = board.read_bytes()
    if data.count(MARKER) != 1:
        raise ValueError('Expected exactly one redaction marker')
    board.write_bytes(data.replace(MARKER, b'00' * 375, 1))
    profile = source / 'docs/data/original-boot-stock24-profile.json'
    profile.write_bytes(profile.read_bytes().replace(BASE, ZERO_BASE, 1))
    delta = source / 'models/generic-main/shared-board-delta.json'
    delta.write_bytes(delta.read_bytes().replace(BASE, ZERO_BASE, 1).replace(BOARD, ZERO_BOARD, 1))
    module = source / 'tools/shared_board.py'
    module.write_bytes(module.read_bytes().replace(FILES['models/generic-main/shared-board-delta.json'][0].encode(), FILES['models/generic-main/shared-board-delta.json'][1].encode(), 1))
    for name, (_, expected) in FILES.items():
        if digest((source / name).read_bytes()) != expected:
            raise ValueError('Diagnostic transformation mismatch: ' + name)


def validate_checkout_capture(output, report, capture_hash):
    from faceclaw_main import IMAGE
    from generic_capture_recovery import check_identity, expected_files, verified_capture_hashes
    from generic_main_probe import read_bounded_image
    from imu_base_template import BASE_FIXTURE_SHA256

    info = report['input']
    observation = report['observation']
    fixture = info.get('imu_feature_fixture')
    cap = observation['imu_feature_capture']
    observed = observation.get('imu_feature_observation')
    if (not isinstance(fixture, dict) or fixture.get('source') != 'diagnostic-zero'
            or info.get('renode_image') != IMAGE
            or info.get('renode_image_source') != 'pinned-default'
            or not isinstance(observed, dict) or observed.get('captured') is not True
            or type(observed.get('matches')) is not int or observed['matches'] != 1
            or observed.get('address') != cap['guest_address'] or observed.get('error')
            or capture_hash != BASE_FIXTURE_SHA256):
        raise ValueError('Capture is not the matching base request from the synthetic-zero diagnostic')
    manifest_path = output / 'capture-input.json'
    if manifest_path.is_symlink():
        raise ValueError('Unsafe diagnostic input manifest')
    manifest = json.loads(read_bounded_image(manifest_path, 131072, 'Diagnostic input manifest exceeds 128 KiB'))
    if (not isinstance(manifest, dict) or manifest.get('schema') != 1
            or manifest.get('input') != info or not isinstance(manifest.get('files'), dict)
            or set(manifest['files']) != set(expected_files(info))):
        raise ValueError('Diagnostic report does not match the invocation manifest')
    hashes = verified_capture_hashes(output, info, manifest['files'])
    check_identity(info, hashes, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Optional historical redacted v2 source directory')
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--package', type=Path, help='Firmware package for direct main reset')
    inputs.add_argument('--main-image', type=Path, help='Raw main firmware image, without a prefix')
    parser.add_argument('--output', type=Path, required=True, help='New directory for diagnostic evidence')
    parser.add_argument('--source-manifest', type=Path, help='Caller-authenticated full source file manifest')
    args = parser.parse_args()
    if args.source_manifest is not None and args.source is None:
        parser.error('--source-manifest requires the historical --source option')
    if (args.source is not None and args.source.expanduser().is_symlink()) or args.output.expanduser().is_symlink():
        raise ValueError('Source and output must not be symlinks')
    source = args.source.expanduser().resolve() if args.source is not None else None
    checkout = Path(__file__).resolve().parents[1]
    output = args.output.expanduser().resolve()
    input_kind = 'package' if args.package else 'raw'
    firmware = (args.package or args.main_image).expanduser().resolve(strict=True)
    if output.exists() or output.is_relative_to(checkout):
        raise ValueError('Output must be a new directory outside the checkout')
    if source is not None:
        if not source.is_dir() or (source / '.git').exists():
            raise ValueError('Historical source must be history-free')
        if output.is_relative_to(source) or source.is_relative_to(output) or firmware.is_relative_to(source):
            raise ValueError('Source, firmware and output must be independent')
        if any(p.is_symlink() for p in source.rglob('*')):
            raise ValueError('Source must not contain symlinks')
    from extract_evenota_main import MAX_PACKAGE_BYTES
    from generic_main_probe import MAIN_CAPACITY, read_bounded_image
    maximum = MAX_PACKAGE_BYTES if args.package else MAIN_CAPACITY
    input_hash = digest(read_bounded_image(firmware, maximum, 'Diagnostic input exceeds the mapped size limit'))
    with tempfile.TemporaryDirectory(prefix='blackwall-imu-diagnostic-') as temp:
        work = checkout
        manifest_hash = None
        if source is not None:
            work = Path(temp) / 'source'
            shutil.copytree(source, work, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
            if args.source_manifest is not None:
                manifest_hash = verify_source_manifest(work, args.source_manifest.expanduser().resolve(strict=True))
            prepare_diagnostic(work)
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        cmd = [sys.executable, str(work / 'blackwall'), 'probe-main', '--package' if args.package else '--main-image', str(firmware),
               '--board', 'shared-experimental', '--observe-imu-feature', '--virtual-seconds', '12',
               '--wall-seconds', '120', '--output', str(output)]
        if source is None:
            cmd.append('--imu-bootstrap')
        result = subprocess.run(cmd, cwd=work, env=env)
        report_path = output / 'report.json'
        if report_path.is_symlink() or output.is_symlink():
            raise ValueError('Unsafe diagnostic report')
        report_bytes = read_bounded_image(report_path, 8_000_000, 'Diagnostic report exceeds 8 MB')
        report = json.loads(report_bytes)
        validate_invocation(report, input_hash, result.returncode, input_kind=input_kind,
                            historical_source=source is not None)
        captured = output / 'exports/imu-feature-observed.bin'
        capture_hash = validate_capture(report, captured)
        if source is None:
            validate_checkout_capture(output, report, capture_hash)
        summary = {'kind': 'diagnostic-capture-only', 'boot_pass': False, 'sensor_acceptance': 'unknown',
                   'execution_returncode': result.returncode, 'capture_sha256': capture_hash,
                   'report_sha256': digest(report_bytes),
                   'source_mode': 'checkout' if source is None else 'historical-redacted-v2',
                   'source_manifest_sha256': manifest_hash,
                   'input_kind': input_kind, 'input_sha256': input_hash,
                   'main_sha256': report['input']['sha256'], 'stop_reason': report['observation'].get('stop_reason'),
                   'model_sha256': report['input'].get('model_sha256')}
        with (output / 'imu-bootstrap-diagnostic.json').open('x', encoding='utf-8') as stream:
            json.dump(summary, stream, indent=2)
            stream.write('\n')
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print('Blackwall diagnostic:', error, file=sys.stderr)
        raise SystemExit(2)
