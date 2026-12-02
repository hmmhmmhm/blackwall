"""Render a retained exploratory firmware run as a workbench report."""
import hashlib
import json
from pathlib import Path
import re

from blackwall_report import write_report
from faceclaw_main import ROOT
from frame_a8 import frame_png
from generic_main_probe import interpret_observation, main_entry_status, boot_entry_status, reset_context_status, UnreviewedMainError


def build_model(info, observation, frame=None, guest_frame=None):
    status = interpret_observation(observation, require_cpu_faults=info.get('cpu_faults_required', False))
    if status == 'execution-observed' and info.get('device_touch_screen') and not isinstance(observation.get('device_touch_scenario'), dict):
        status = 'scenario-failure'
    entry_status = main_entry_status(info, observation)
    boot_status = boot_entry_status(info, observation)
    ticks = observation.get('virtual_ticks')
    time_available = type(ticks) is int and ticks >= 0
    duration = ticks // 1000 if time_available else 0
    points, stages, timed, quality = [], [], [], []
    if boot_status == 'observed':
        points.append({'name':'boot-reset','pc':info['boot']['reset'] & ~1})
        stages.append({'name':'Boot reset observed','observedUntimed':True})
    elif boot_status != 'not-applicable':
        stages.append({'name':'Boot reset: '+boot_status,'unverified':boot_status})
    if entry_status == 'observed':
        address = info['reset'] & ~1
        points.append({'name': 'main-reset', 'pc': address})
        stages.append({'name': 'Main reset observed', 'observedUntimed': True})
    else:
        stages.append({'name': 'Main reset: ' + entry_status, 'unverified': entry_status})
    context_status = reset_context_status(info, observation)
    if entry_status == 'observed':
        stages.append({'name': 'Reset context ' + context_status, 'observedUntimed': True})
    for sample in observation.get('samples', []):
        if not isinstance(sample, dict):
            quality.append('Invalid observation sample omitted')
            continue
        tick, pc = sample.get('virtual_ticks'), sample.get('pc')
        if not time_available or type(tick) is not int or type(pc) is not int or not 0 <= tick <= ticks:
            quality.append('Untimed or out-of-range observation sample omitted')
            continue
        timed.append({'time_us': tick // 1000, 'text': f'[SAMPLE] PC 0x{pc:x} · asynchronous observation'})
    timer = observation.get('precise_input_timer')
    if info.get('precise_input_start') is True and isinstance(timer, dict) and timer.get('fired') is True:
        tick = timer.get('fired_ticks')
        if time_available and type(tick) is int and 0 <= tick <= ticks:
            timed.append({'time_us': tick // 1000, 'text': '[TIMER] Precise input deadline fired'})
    scenario = observation.get('device_touch_scenario') or {}
    packets = []
    if isinstance(scenario, dict) and scenario:
        start = scenario.get('start_ticks')
        if scenario.get('accepted') is True and type(start) is int and time_available and 0 <= start <= ticks:
            timed.append({'time_us': start // 1000, 'text': '[INPUT] Virtual GPIO27 touch accepted'})
            stages.append({'name': 'Virtual touch accepted', 'at': start // 1000})
        for key in ('requests', 'followup_requests'):
            for packet in scenario.get(key, []):
                if isinstance(packet, str):
                    packets.append('UART0 TX / time unavailable: ' + packet)
        for key in ('reply_bytes', 'schedule_reply_bytes'):
            if isinstance(scenario.get(key), str):
                packets.append('UART0 virtual RX / time unavailable: ' + scenario[key])
    capture = observation.get('frame_capture') or {}
    screen = False
    if capture.get('status') == 'captured' and not observation.get('frame_validation_error'):
        if not isinstance(frame, bytes) or hashlib.sha256(frame).hexdigest() != capture.get('sha256'):
            raise ValueError('Captured frame hash mismatch')
        frame_png(frame)  # Validate dimensions and grayscale range.
        screen = True
    execution_passed = status == 'execution-observed'
    entry_verified = entry_status == 'observed'
    entry_observation = observation.get('entry_observation') or {}
    boot_first, main_first = entry_observation.get('boot_first'), entry_observation.get('main_first')
    boot_order = (boot_status == 'not-applicable' or (boot_status == 'observed' and
                  type(boot_first) is int and type(main_first) is int and 0 < boot_first < main_first))
    guest_verified = False
    if screen and capture.get('validation') == 'guest-sram-match':
        address = capture.get('guest_address')
        display = observation.get('display') or {}
        if (type(address) is not int or not 0x20000000 <= address or address + len(frame) > 0x20380000
                or display.get('guest_address') != address or display.get('guest_snapshot') is not True
                or not isinstance(guest_frame, bytes) or guest_frame != frame
                or hashlib.sha256(guest_frame).hexdigest() != capture.get('guest_sha256')):
            raise ValueError('Guest SRAM frame evidence mismatch')
        guest_verified = True
    boundary = ('main-reset-' + entry_status if not entry_verified else
                'boot-reset-' + boot_status if boot_status not in ('observed', 'not-applicable') else
                'boot-main-order-unavailable' if not boot_order else
                'main-reset-context-' + context_status if context_status != 'verified' else
                'frame-guest-sram-verified' if guest_verified else
                'frame-provenance-unverified' if screen else 'frame-not-observed') if execution_passed else status
    fixture = info.get('imu_feature_fixture')
    diagnostic = isinstance(fixture, dict) and fixture.get('source') == 'diagnostic-zero'
    if diagnostic and execution_passed:
        boundary = 'diagnostic-capture-only'
    passed = (not diagnostic and execution_passed and entry_verified and boot_order
              and context_status == 'verified' and guest_verified)
    failure = None if passed else boundary
    if failure and status == 'virtual-limit-not-reached' and observation.get('stop_reason') == 'host-limit':
        host, target = info.get('wall_seconds'), info.get('virtual_seconds')
        if type(host) is int and host >= 0:
            failure += f' · host limit {host} s'
        if type(target) is int and target >= 0:
            failure += f' · target {target * 1000000} µs'
        if time_available:
            failure += f' · observed {duration} µs'
    if failure and status == 'model-fault':
        count = observation.get('memory_policy_violations')
        if type(count) is int and count > 0:
            failure += f' · memory policy violations {count}'
        system_control = observation.get('system_control')
        if isinstance(system_control, dict):
            count = system_control.get('violations')
            if type(count) is int and count > 0:
                failure += f' · system control violations {count}'
        display = observation.get('display')
        if isinstance(display, dict):
            count = display.get('rejections')
            if type(count) is int and count > 0:
                failure += f' · display rejections {count}'
            fault = display.get('fault')
            if isinstance(fault, str) and fault:
                failure += ' · display fault ' + fault[:200]
        accesses = observation.get('unhandled_accesses')
        if isinstance(accesses, list):
            for access in accesses:
                if not isinstance(access, dict):
                    continue
                address, operation = access.get('address'), access.get('operation')
                if (type(address) is int and 0 <= address <= 0xffffffff
                        and isinstance(operation, str) and re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', operation)):
                    failure += f' · recorded {operation} 0x{address:x}'
                    name, reason = access.get('name'), access.get('error')
                    if isinstance(name, str) and name:
                        failure += ' · recorder ' + name[:100]
                    if isinstance(reason, str) and reason:
                        failure += ' · reason ' + reason[:200]
                    break
        pc = observation.get('pc')
        if type(pc) is int and 0 <= pc <= 0xffffffff:
            failure += f' · stop PC 0x{pc:x}'
        imu = observation.get('imu_diagnostic')
        if isinstance(imu, dict) and any(isinstance(a, dict) and a.get('name') == 'iom4' for a in (accesses or [])):
            loaded = imu.get('loaded')
            if type(loaded) is bool:
                failure += ' · observed IMU loaded ' + str(loaded).lower()
            last_write = imu.get('last_write_hex')
            if isinstance(last_write, str) and re.fullmatch(r'[0-9a-f]{2,64}', last_write) and len(last_write) % 2 == 0:
                failure += ' · observed IMU last write ' + last_write
            count = imu.get('feature_bytes')
            if type(count) is int and 0 <= count <= 375:
                failure += f' · observed IMU feature bytes {count}/375'
            for key, label in (('dispatcher_bytes', 'dispatcher bytes'), ('key_bytes', 'key bytes')):
                count = imu.get(key)
                if type(count) is int and 0 <= count <= 375:
                    failure += f' · observed IMU {label} {count}'
            address = imu.get('ireg_address')
            if type(address) is int and 0 <= address <= 0xffff:
                failure += f' · observed IMU IREG 0x{address:x}'
            captured = observation.get('imu_feature_capture')
            if (isinstance(captured, dict) and captured.get('status') == 'captured'
                    and type(captured.get('size')) is int and captured['size'] == 375
                    and type(captured.get('matches')) is int and captured['matches'] == 1):
                failure += ' · guest request captured 375 bytes · sensor acceptance unknown'
    if failure and status in ('cpu-lockup', 'cpu-fault'):
        pc = observation.get('pc')
        if type(pc) is int and 0 <= pc <= 0xffffffff:
            failure += f' · observed stop PC 0x{pc:x}'
        faults = observation.get('cpu_faults')
        if isinstance(faults, dict):
            for key in ('cfsr', 'hfsr'):
                value = faults.get(key)
                if type(value) is int and 0 <= value <= 0xffffffff:
                    failure += f' · {key.upper()} 0x{value:x}'
    if failure and observation.get('error'):
        failure += ' · ' + str(observation['error'])[:300]
    if failure and observation.get('stage') == 'board-selection':
        failure += ' · board-selection'
    cleanup_error = observation.get('cleanup_error')
    if isinstance(cleanup_error, str) and cleanup_error:
        quality.append('Container cleanup failure: ' + cleanup_error[:300])
    for field, label in (('frame_validation_error', 'Frame validation'), ('first_frame_error', 'First-frame validation')):
        value = observation.get(field)
        if isinstance(value, str) and value:
            quality.append(label + ': ' + value[:300])
    imu_capture = observation.get('imu_feature_capture')
    if isinstance(imu_capture, dict):
        value = imu_capture.get('validation_error')
        if isinstance(value, str) and value:
            quality.append('IMU capture validation: ' + value[:300])
    boot = info.get('boot')
    accesses = observation.get('unhandled_accesses')
    if (status == 'model-fault' and info.get('entry') == 'boot-reset' and entry_status == 'not-observed'
            and info.get('board') == 'faceclaw38'
            and info.get('sha256') == '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f'
            and isinstance(boot, dict) and boot.get('sha256') == 'ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665'
            and info.get('experimental_shared_iom') is False and info.get('experimental_stock24_cold_boot') is False
            and isinstance(accesses, list) and any(isinstance(a, dict) and a.get('address') == 0x40021004
                                                    and a.get('operation') == 'write' and a.get('name') == 'guard' for a in accesses)):
        quality.append('A previously observed virtual run with this image pair reached a frame using --shared-iom and --stock24-cold-boot together. This is an experimental model configuration, not a compatibility verdict; the individual effects were not isolated.')
    if failure:
        stages.append({'name': failure, 'observedUntimed': True, 'stopped': True})
    label = ('Execution observed · boot unverified' if entry_verified else 'Main reset ' + entry_status + ' · boot unverified') if execution_passed else status.replace('-', ' ').capitalize()
    if diagnostic:
        label = 'IMU capture diagnostic · ' + label
    identity = {'main_sha256': info.get('sha256'), 'board': info.get('board'),
                'board_selection': info.get('board_selection'),
                'boot': info.get('boot'), 'renode_image': info.get('renode_image'),
                'renode_image_source': info.get('renode_image_source'),
                'renode_image_platform': info.get('renode_image_platform')}
    if isinstance(info.get('boot_fixture'), dict):
        identity['boot_fixture'] = info['boot_fixture']
    if isinstance(info.get('imu_feature_fixture'), dict):
        identity['imu_feature_fixture'] = json.dumps(info['imu_feature_fixture'], ensure_ascii=True)
    if isinstance(info.get('imu_base_fixture'), dict):
        identity['imu_base_fixture'] = json.dumps(info['imu_base_fixture'], ensure_ascii=True)
    if isinstance(info.get('imu_feature_observer'), dict):
        identity['imu_feature_observer'] = json.dumps(info['imu_feature_observer'], ensure_ascii=True)
        identity['imu_feature_capture'] = json.dumps(observation.get('imu_feature_capture', {}), ensure_ascii=True)
    comparison = info.get('board_anchor_audit')
    if isinstance(comparison, dict):
        identity['reference_comparison'] = json.dumps({
            'window_counts': comparison.get('counts'), 'image_changes': comparison.get('image_changes'),
            'compatibility': 'unknown'}, ensure_ascii=True)
    comparison = info.get('board_fingerprint_audit')
    if isinstance(comparison, dict):
        identity['reference_comparison'] = json.dumps({
            'method': 'trusted-fingerprint', 'fingerprint_sha256': comparison.get('fingerprint_sha256'),
            'baseline_board_sha256': comparison.get('board_sha256'), 'window_counts': comparison.get('counts'),
            'compatibility': 'unknown', 'limitation': 'Static baseline only; fingerprint is not authenticated.'}, ensure_ascii=True)
    shared = info.get('shared_preflight')
    if isinstance(shared, dict):
        identity['shared_static_inspection'] = json.dumps({
            'signatures': shared.get('signatures'), 'retention_call': shared.get('retention_call'),
            'marker_setter': shared.get('marker_setter'),
            'compatibility': 'unknown', 'executed': False}, ensure_ascii=True)
        issues = []
        signatures = shared.get('signatures')
        if isinstance(signatures, list):
            for item in signatures:
                if (isinstance(item, dict) and isinstance(item.get('name'), str)
                        and re.fullmatch(r'[a-z0-9-]{1,64}', item['name'])
                        and item.get('status') in ('missing', 'ambiguous')):
                    issues.append(item['name'] + ': ' + item['status'])
        marker = shared.get('marker_setter')
        if isinstance(marker, dict) and isinstance(marker.get('patterns'), list):
            for item in marker['patterns']:
                if (isinstance(item, dict) and type(item.get('index')) is int and 0 <= item['index'] < 3
                        and item.get('status') in ('missing', 'ambiguous')):
                    issues.append('marker ' + str(item['index']) + ': ' + item['status'])
        call = shared.get('retention_call')
        if isinstance(call, dict) and call.get('status') in ('unavailable', 'not-thumb-bl', 'target-differs'):
            issues.append('retention call: ' + call['status'])
        if issues:
            quality.append('Shared-board static observations: ' + '; '.join(issues[:8])
                           + '. This is not a compatibility verdict; other model paths may apply.')
    return {'report_kind': 'generic-probe', 'status_label': label, 'identity_title': 'Exploratory firmware execution',
            'scenario': 'generic-' + str(info.get('entry', 'unknown')), 'passed': passed,
            'execution_passed': execution_passed, 'boundary': boundary, 'virtual_us': duration,
            'time_available': time_available, 'points': points, 'timed': sorted(timed, key=lambda x: x['time_us']),
            'replies': [], 'requests': [], 'checks': [], 'device_events': [], 'firmware_events': [], 'uart_tx': [],
            'trace_quality': quality, 'failure': failure, 'identity': identity,
            'untimed_packets': packets, 'limitations': ['Instruction execution alone does not establish a full boot.',
            'PC samples are asynchronous and are not a complete instruction trace.',
            'Frame provenance requires a match to guest SRAM at the paused checkpoint; the earlier capture time may differ.',
            'Virtual hardware behavior does not establish physical device compatibility.'] + (['Virtual touch, UART responses, and a functional 167 MIPS cadence were selected; timing is not physical.'] if info.get('device_touch_screen') else []) + (['Explicitly selected container image is unreviewed.'] if info.get('renode_image_source') == 'explicit-unreviewed' else []),
            'screen': screen, 'enhanced': False, 'screenshot': 'screen.png', 'frames': [], 'stages': stages}


def load_capture_model(capture):
    capture = Path(capture).expanduser().resolve()
    report = json.loads((capture / 'report.json').read_text())
    info, observation = report['input'], report['observation']
    captured = (observation.get('frame_capture') or {}).get('status') == 'captured' and not observation.get('frame_validation_error')
    raw = (capture / 'exports/screen.bin').read_bytes() if captured else None
    verified = captured and (observation.get('frame_capture') or {}).get('validation') == 'guest-sram-match'
    guest = (capture / 'exports/screen-sram.bin').read_bytes() if verified else None
    model = build_model(info, observation, raw, guest)
    screen = capture / 'screen.png' if model['screen'] else None
    if screen is not None and screen.read_bytes() != frame_png(raw):
        raise ValueError('Captured PNG does not match raw frame')
    if observation.get('first_frame_capture'):
        from generic_first_frame import validate
        first = validate(capture / 'exports', observation.get('display') or {})
        if first != observation['first_frame_capture']:
            raise ValueError('First-frame evidence differs from the report')
        first_raw = (capture / 'exports/FirstDetailed-frame.bin').read_bytes()
        first_screen = capture / 'first-detailed.png'
        if first_screen.read_bytes() != frame_png(first_raw):
            raise ValueError('First-frame PNG does not match the captured buffer')
        model['first_frame'] = first
        model['stages'].append({'name': f"First packed frame captured (event {first['FirstPacked']['index']}); time unavailable", 'observedUntimed': True})
        model['stages'].append({'name': f"First detailed frame captured (event {first['FirstDetailed']['index']}); time unavailable", 'observedUntimed': True})
        model['limitations'].append('Displayed image is the first nonuniform modeled completion, not a physical panel observation.')
        screen = first_screen
    return model, screen


def build(capture, output):
    import tempfile
    capture, output = Path(capture).expanduser().resolve(), Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT) or (output.is_relative_to(capture) and output != capture / 'dashboard'):
        raise ValueError('Output must be a new directory outside the repository or the capture dashboard')
    model, screen = load_capture_model(capture)
    if screen is not None:
        first = model.get('first_frame')
        name = 'FirstDetailed-frame.bin' if first else 'screen.bin'
        expected = first['FirstDetailed']['sha256'] if first else json.loads((capture / 'report.json').read_text())['observation']['frame_capture']['sha256']
        raw = (capture / 'exports' / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Frame changed while preparing preview')
        peak = max(raw)
        if 0 < peak < 255:
            adjusted = bytes(value * 255 // peak for value in raw)
            with tempfile.TemporaryDirectory(prefix='blackwall-preview-') as folder:
                preview = Path(folder) / 'preview.png'
                preview.write_bytes(frame_png(adjusted))
                model['enhanced'] = True
                write_report(model, output, screen, preview)
        else:
            write_report(model, output, screen)
    else:
        write_report(model, output)
    return output / 'index.html'


def build_validation_failure(capture, output, error):
    """Render a failure-only dashboard without using invalid frame artifacts."""
    capture, output = Path(capture).expanduser().resolve(), Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT) or (output.is_relative_to(capture) and output != capture / 'dashboard'):
        raise ValueError('Output must be a new directory outside the repository or the capture dashboard')
    report = json.loads((capture / 'report.json').read_text())
    info, observation = report['input'], dict(report['observation'])
    observation.pop('frame_capture', None)
    observation.pop('first_frame_capture', None)
    model = build_model(info, observation)
    prior = model.get('failure') if not model.get('execution_passed') else None
    failure = 'artifact-validation-failed · ' + str(error)[:300]
    if prior:
        failure += ' · recorded execution boundary: ' + prior
    model.update(passed=False, execution_passed=False, screen=False,
                 boundary='artifact-validation-failed', status_label='Artifact validation failed', failure=failure)
    model['stages'].append({'name': failure, 'observedUntimed': True, 'stopped': True})
    write_report(model, output, None)
    return output / 'index.html'


def build_start_failure(output, error, board, entry, *, output_created=False, package=None):
    """Retain pre-execution errors only in a newly created external directory."""
    output = Path(output).expanduser().resolve()
    if output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    if not output_created:
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
    error_message = str(error)
    if isinstance(error, OSError) and (error.filename is not None or error.filename2 is not None):
        error_message = error.strerror or 'File operation failed'
    report = {'input': {'board': board, 'entry': entry},
              'observation': {'stop_reason': 'pre-start-failure', 'error': error_message}}
    if isinstance(error, UnreviewedMainError):
        report['input'].update(error.image_info)
        report['observation']['stage'] = 'board-selection'
    if package is not None:
        report['package'] = package
    with (output / 'report.json').open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    return build(output, output / 'dashboard')
