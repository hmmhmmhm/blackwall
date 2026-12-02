"""Reconstruct a report from a completed, retained virtual execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from faceclaw_main import ROOT

BASE = ('strict.cs', 'board.repl', 'activation.cs', 'probe.resc', 'run.py',
        'runtime.json', 'main.bin', 'sram-fill.bin', 'itcm-fill.bin')
EXPORTS = ('screen.bin', 'screen-sram.bin', 'FirstDetailed-frame.bin',
           'FirstDetailed-guest.bin', 'FirstPacked-frame.bin', 'FirstPacked-guest.bin',
           'imu-feature-observed.bin')


def hash_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError('Missing, unsafe or oversized capture file: ' + path.name)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_recorded_imu_capture(capture):
    """Compare a retained IMU export with the digest in an existing report."""
    report = capture / 'report.json'
    if not report.exists() and not report.is_symlink():
        return None
    if report.is_symlink() or not report.is_file() or report.stat().st_size > 8_000_000:
        raise ValueError('Unsafe original report')
    try:
        data = json.loads(report.read_text())
        observation = data.get('observation', {})
        recorded = observation.get('imu_feature_capture') if isinstance(observation, dict) else None
    except (ValueError, AttributeError) as error:
        raise ValueError('Invalid original report') from error
    if not isinstance(recorded, dict) or recorded.get('status') != 'captured':
        return None
    expected = recorded.get('sha256')
    path = capture / 'exports/imu-feature-observed.bin'
    if (type(recorded.get('size')) is not int or recorded['size'] != 375
            or not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected)
            or path.is_symlink() or not path.is_file() or path.stat().st_size != 375):
        raise ValueError('Recorded IMU capture is missing or invalid')
    if hash_file(path) != expected:
        raise ValueError('Recorded IMU capture digest mismatch')
    return expected


def expected_files(info):
    return BASE + (('boot.bin',) if info.get('boot') else ()) + (('device-touch.py',) if info.get('device_touch_screen') else ()) + (('precise-start.cs',) if info.get('precise_input_start') else ())


def validate_imu_fixture(info, board):
    """Bind optional fixture metadata to the retained, hash-checked board."""
    if 'imu_feature_fixture' not in info:
        return  # Historical captures predate this metadata.
    fixture = info['imu_feature_fixture']
    if (not isinstance(fixture, dict) or fixture.get('source') not in ('board-default', 'user-supplied', 'diagnostic-zero')
            or type(fixture.get('size')) is not int or fixture['size'] != 375
            or fixture.get('compatibility') != 'unknown'
            or not isinstance(fixture.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', fixture['sha256'])):
        raise ValueError('Invalid IMU fixture metadata')
    if fixture['source'] == 'diagnostic-zero':
        from shared_board import IMU_BOOTSTRAP_BOARD_SHA256, IMU_BOOTSTRAP_FEATURE
        if (info.get('entry') != 'main-reset' or info.get('board') != 'shared-experimental'
                or fixture['sha256'] != hashlib.sha256(IMU_BOOTSTRAP_FEATURE).hexdigest()
                or hashlib.sha256(board).hexdigest() != IMU_BOOTSTRAP_BOARD_SHA256):
            raise ValueError('Invalid synthetic-zero IMU diagnostic model')
    fields = re.findall(rb'(?m)^[ \t]*patchFeatureHex: "([0-9a-fA-F]{750})"$', board)
    if len(fields) != 1 or hashlib.sha256(bytes.fromhex(fields[0].decode('ascii'))).hexdigest() != fixture['sha256']:
        raise ValueError('IMU fixture digest does not match retained board')


def check_identity(info, hashes, capture):
    if 'imu_base_fixture' in info:
        from imu_base_template import BASE_FIXTURE_SHA256
        base = info['imu_base_fixture']
        if (not isinstance(base, dict) or base.get('source') != 'user-supplied'
                or type(base.get('size')) is not int or base['size'] != 375
                or base.get('sha256') != BASE_FIXTURE_SHA256):
            raise ValueError('Invalid IMU base fixture metadata')
    expected = {'main.bin': info.get('sha256'), 'run.py': info.get('runtime_sha256'),
                'probe.resc': info.get('probe_sha256')}
    for name, digest in info.get('model_sha256', {}).items():
        if name in hashes:
            expected[name] = digest
    if info.get('boot'):
        expected['boot.bin'] = info['boot'].get('sha256')
    if info.get('device_touch_screen'):
        expected['device-touch.py'] = info.get('device_touch_sha256')
    if info.get('precise_input_start'):
        expected['precise-start.cs'] = info.get('precise_timer_sha256')
    if any(hashes.get(name) != value or not isinstance(value, str) for name, value in expected.items()):
        raise ValueError('Capture input hash does not match recorded identity')
    board = (Path(capture) / 'board.repl').read_bytes()
    if hashlib.sha256(board).hexdigest() != hashes.get('board.repl'):
        raise ValueError('Capture board changed during identity validation')
    validate_imu_fixture(info, board)
    observer = info.get('imu_feature_observer')
    runtime = json.loads((Path(capture) / 'runtime.json').read_text())
    if observer is not None:
        size = observer.get('observer_size') if isinstance(observer, dict) else None
        pc = observer.get('candidate_pc') if isinstance(observer, dict) else None
        strict = (Path(capture) / 'strict.cs').read_bytes()
        if (type(size) is not int or not 0 < size <= len(strict) or type(pc) is not int
                or runtime.get('imu_feature_observer_pc') != pc
                or hashlib.sha256(strict[-size:]).hexdigest() != observer.get('observer_sha256')):
            raise ValueError('IMU observer does not match retained model or runtime')
    elif runtime.get('imu_feature_observer_pc') is not None:
        raise ValueError('Unrecorded IMU observer in runtime')


def write_manifest(info, capture, input_name):
    capture = Path(capture)
    if not input_name or Path(input_name).name != input_name:
        raise ValueError('Input name must be a basename')
    hashes = {name: hash_file(capture / name) for name in expected_files(info)}
    check_identity(info, hashes, capture)
    manifest = {'schema': 1, 'input': info, 'input_name': input_name, 'files': hashes}
    with (capture / 'capture-input.json').open('x', encoding='utf-8') as stream:
        json.dump(manifest, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def ensure_container_absent(name):
    from native_process_recovery import docker, absent
    result = docker(['container', 'inspect', name])
    if not absent(result):
        raise ValueError('Container absence could not be confirmed')


def validate_imu_observer_anchor(observer, main_payload):
    from imu_loader_preflight import KNOWN_PREFIX_SHA256, scan

    if (not isinstance(observer, dict) or type(observer.get('candidate_pc')) is not int
            or observer.get('signature_sha256') != KNOWN_PREFIX_SHA256):
        raise ValueError('Invalid IMU observer anchor metadata')
    candidate = scan(main_payload, KNOWN_PREFIX_SHA256)
    if (candidate['aligned_count'] != 1
            or candidate['addresses'] != [hex(observer['candidate_pc'])]):
        raise ValueError('IMU observer anchor does not match a unique loader prefix in the capture main image')


def verified_capture_hashes(capture, info, hashes, main_image=None, boot_image=None):
    """Verify retained inputs, or inputs removed by a completed cleanup."""
    if any((capture / name).is_symlink() for name in hashes):
        raise ValueError('Capture inputs must not be symlinks')
    missing = {name for name in hashes if not (capture / name).exists()}
    if missing:
        journal = capture / 'generated-input-cleanup.jsonl'
        if journal.is_symlink() or not journal.is_file():
            raise ValueError('Missing capture inputs without a completed cleanup record')
        events = [json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
        if not events or events[-1].get('event') != 'finished':
            raise ValueError('Capture input cleanup is incomplete')
        removed = {e.get('name'): e.get('sha256') for e in events if e.get('event') == 'removed'}
        if any(removed.get(name) != hashes[name] for name in missing):
            raise ValueError('Missing input is not covered by the cleanup record')
    observer = info.get('imu_feature_observer')
    main_payload = None
    actual = {}
    for name in hashes:
        path = capture / name
        if name == 'main.bin' and name not in missing and observer is not None:
            from generic_main_probe import MAIN_CAPACITY, read_bounded_image
            main_payload = read_bounded_image(path, MAIN_CAPACITY, 'Capture main image exceeds the mapped main region')
            actual[name] = hashlib.sha256(main_payload).hexdigest()
        elif name not in missing:
            actual[name] = hash_file(path)
        elif name in ('sram-fill.bin', 'itcm-fill.bin'):
            size = 3670016 if name == 'sram-fill.bin' else 262144
            actual[name] = hashlib.sha256(b'\xa5' * size).hexdigest()
        elif name == 'main.bin':
            if main_image is None or Path(main_image).resolve().is_relative_to(capture):
                raise ValueError('Supply the original main image outside the capture with --main-image')
            from generic_main_probe import inspect_image
            original = inspect_image(main_image, offset=info.get('offset', 0))
            if original['source_sha256'] != info.get('source_sha256'):
                raise ValueError('Original main source hash does not match the capture')
            actual[name] = original['sha256']
            if observer is not None:
                from board_anchor_audit import verified_image_bytes
                main_payload = verified_image_bytes(main_image, original)
        elif name == 'boot.bin':
            if boot_image is None or Path(boot_image).resolve().is_relative_to(capture):
                raise ValueError('Supply the original boot image outside the capture with --boot-image')
            from generic_main_probe import inspect_boot
            actual[name] = inspect_boot(boot_image)['sha256']
        else:
            raise ValueError('Cannot reconstruct missing capture input: ' + name)
        if actual[name] != hashes[name]:
            raise ValueError('Capture input hash mismatch: ' + name)
    if observer is not None:
        validate_imu_observer_anchor(observer, main_payload)
    return actual


def recover(capture, output, main_image=None, boot_image=None):
    from generic_main_probe import collect_observation, finish_observation, interpret_observation
    from generic_probe_workbench import build
    capture = Path(capture).expanduser().resolve()
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT) or output.is_relative_to(capture) or capture.is_relative_to(output):
        raise ValueError('Output must be a new independent directory outside the repository')
    journal = json.loads((capture / 'renode.process.json').read_text())
    from native_process_recovery import validate_job, owner_is_alive
    validate_job(capture / 'renode.process.json', journal)
    container = journal.get('container', '')
    if journal.get('status') != 'removed' or journal.get('directory') != str(capture) or not re.fullmatch(r'blackwall-m55-probe-[0-9a-f]{32}', container):
        raise ValueError('Capture process is not confirmed finished')
    if owner_is_alive(journal['owner_pid']):
        raise ValueError('Capture owner is still running')
    ensure_container_absent(container)
    manifest_path = capture / 'capture-input.json'
    if manifest_path.is_symlink():
        raise ValueError('Unsafe manifest')
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    if not isinstance(manifest, dict) or manifest.get('schema') != 1:
        raise ValueError('Invalid capture manifest')
    info, hashes, input_name = manifest.get('input'), manifest.get('files'), manifest.get('input_name')
    if (not isinstance(info, dict) or not isinstance(hashes, dict)
            or not isinstance(input_name, str) or not input_name or Path(input_name).name != input_name
            or set(hashes) != set(expected_files(info))):
        raise ValueError('Invalid capture manifest')
    cleaned_inputs = sorted(name for name in hashes if not (capture / name).exists())
    actual = verified_capture_hashes(capture, info, hashes, main_image, boot_image)
    check_identity(info, actual, capture)
    if (capture / 'exports').is_symlink() or (capture / 'exports/observation.json').is_symlink():
        raise ValueError('Unsafe observation path')
    recorded_imu_digest = check_recorded_imu_capture(capture)
    imu_digest_reference = 'original-report' if recorded_imu_digest else 'unavailable'
    bootstrap_digest = None
    if info.get('imu_feature_fixture', {}).get('source') == 'diagnostic-zero':
        from imu_base_template import BASE_FIXTURE_SHA256
        bootstrap_digest = BASE_FIXTURE_SHA256
        imu_export = capture / 'exports/imu-feature-observed.bin'
        if imu_export.exists() or imu_export.is_symlink():
            if hash_file(imu_export) != BASE_FIXTURE_SHA256:
                raise ValueError('IMU bootstrap capture digest does not match the known base fixture')
    required_cpu_faults = info.get('cpu_faults_required', False)
    if type(required_cpu_faults) is not bool:
        raise ValueError('Invalid cpu_faults_required metadata')
    observation = collect_observation(lambda *a, **k: None, [], capture, 0,
                                      require_cpu_faults=required_cpu_faults)
    if observation.get('stop_reason') in ('observation-missing', 'observation-invalid', 'pre-start-failure'):
        raise ValueError('Invalid or missing observation: ' + str(observation.get('error')))
    output.mkdir(mode=0o700, parents=True)
    (output / 'exports').mkdir(mode=0o700)
    comparison_inputs = ['strict.cs', 'board.repl', 'run.py', 'probe.resc']
    if info.get('device_touch_screen'):
        comparison_inputs.append('device-touch.py')
    if info.get('precise_input_start'):
        comparison_inputs.append('precise-start.cs')
    for name in comparison_inputs:
        source = capture / name
        if hash_file(source) != actual[name]:
            raise ValueError('Capture input changed during recovery: ' + name)
        shutil.copyfile(source, output / name)
        if hash_file(output / name) != actual[name]:
            raise ValueError('Capture input changed during recovery: ' + name)
    for name in EXPORTS:
        src = capture / 'exports' / name
        if src.exists():
            expected = hash_file(src)
            if name == 'imu-feature-observed.bin':
                if bootstrap_digest is not None and expected != bootstrap_digest:
                    raise ValueError('IMU bootstrap capture digest changed during recovery')
                if recorded_imu_digest is not None and expected != recorded_imu_digest:
                    raise ValueError('Recorded IMU capture digest changed during recovery')
                if bootstrap_digest is not None and recorded_imu_digest is None:
                    imu_digest_reference = 'known-base-fixture'
            shutil.copyfile(src, output / 'exports' / name)
            if hash_file(output / 'exports' / name) != expected:
                raise ValueError('Export changed during recovery: ' + name)
    log = capture / 'renode.log'
    if log.is_file() and not log.is_symlink() and log.stat().st_size <= 8_000_000:
        shutil.copyfile(log, output / 'renode.log')
    recovery = {'reconstructed': True, 'source_manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
                'verified_cleaned_inputs': cleaned_inputs,
                'imu_capture_digest_reference': imu_digest_reference,
                'note': 'Reconstructed from retained observation; no new execution performed.'}
    try:
        finish_observation(info, output, observation, manifest['input_name'], recovery)
    except RuntimeError:
        if not (output / 'report.json').is_file():
            raise
    dashboard = build(output, output / 'dashboard')
    return {'classification': interpret_observation(observation), 'report': str(output / 'report.json'), 'dashboard': str(dashboard)}
