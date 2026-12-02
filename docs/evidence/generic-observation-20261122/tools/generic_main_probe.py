"""Input inspection for exploratory raw G2 main-reset execution.

A valid vector only describes a plausible layout; it does not prove firmware
compatibility or that a bootloader, device, or peripheral model is correct.
"""
import csv
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys

MAIN_BASE = 0x438000
MAIN_CAPACITY = 0x3c0000
SRAM_START = 0x20000000
SRAM_END = 0x20380000

# Exact main-image identities with previously exercised board fixtures. This is
# fixture selection, not a claim that any other image is compatible.
REVIEWED_BOARD_IMAGES = {
    'df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a': 'stock24',
    '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f': 'faceclaw38',
    'f9d754ea1a7a3695e52607dfaf9ce9a1a23b13f0e82522797a086a58e508c648': 'faceclaw38',
    '33576ba6fabeeec616d2283611873f4e33b81c7fcefa7ac9de2c5ad1049f50fe': 'faceclaw38',
}


class UnreviewedMainError(ValueError):
    """A validated main image has no automatically selected board fixture."""

    def __init__(self, info):
        super().__init__('No fixture is reviewed for this exact main image; select --board explicitly to explore it')
        keys = ('size', 'sha256', 'source_size', 'source_sha256', 'offset', 'stack', 'reset', 'load_address')
        self.image_info = {key: info[key] for key in keys if key in info}


def docker_bind_mount(source, target, readonly=False):
    fields = ['type=bind', 'source=' + str(source), 'target=' + str(target)]
    if readonly:
        fields.append('readonly')
    result = io.StringIO(newline='')
    csv.writer(result, lineterminator='\n').writerow(fields)
    return result.getvalue()[:-1]


def precise_input_verified(observation, virtual_seconds):
    timer = observation.get('precise_input_timer') or {}
    scenario = observation.get('device_touch_scenario') or {}
    if not isinstance(timer, dict) or not isinstance(scenario, dict) or type(virtual_seconds) is not int:
        return False
    target = virtual_seconds * 1000000000
    return (timer.get('fired') is True and timer.get('ready') is True
            and type(timer.get('target_ticks')) is int and timer['target_ticks'] == target
            and type(timer.get('fired_ticks')) is int and timer['fired_ticks'] == target
            and scenario.get('accepted') is True and type(scenario.get('start_ticks')) is int
            and scenario['start_ticks'] == target)


def read_bounded_image(path, maximum, error):
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('Firmware input must be a regular file')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(descriptor, 'rb') as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Firmware input must be a regular file')
        if info.st_size > maximum:
            raise ValueError(error)
        data = file.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError(error)
    return data


def inspect_image(path, offset=0):
    if type(offset) is not int or not 0 <= offset <= 0x100000:
        raise ValueError('Main image offset must be 0..1048576 bytes')
    error = 'Expected a raw G2 main image within the mapped main region'
    source = read_bounded_image(path, MAIN_CAPACITY + offset, error)
    data = source[offset:]
    if not 8 <= len(data) <= MAIN_CAPACITY:
        raise ValueError('Expected a raw G2 main image within the mapped main region')
    stack, reset = struct.unpack_from('<II', data)
    if not SRAM_START < stack <= SRAM_END or stack % 8:
        raise ValueError('Initial stack pointer must be 8-byte aligned inside mapped SRAM')
    address = reset & ~1
    if not reset & 1 or not MAIN_BASE + 8 <= address or address + 2 > MAIN_BASE + len(data):
        raise ValueError('Reset vector must be a Thumb address inside the supplied raw main image')
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'source_size': len(source), 'source_sha256': hashlib.sha256(source).hexdigest(), 'offset': offset,
            'stack': stack, 'reset': reset, 'load_address': MAIN_BASE}


def inspect_boot(path):
    data = read_bounded_image(path, 0x28000, 'Boot image does not fit the experimental boot mapping')
    if not 10 <= len(data) <= 0x28000:
        raise ValueError('Boot image does not fit the experimental boot mapping')
    stack, reset = struct.unpack_from('<II', data)
    if stack % 8 or not SRAM_START < stack <= SRAM_END:
        raise ValueError('Boot stack pointer is outside mapped SRAM or unaligned')
    if not reset & 1 or (reset & ~1) < 0x410008 or (reset & ~1) + 2 > 0x410000 + len(data):
        raise ValueError('Boot reset vector must be a Thumb address inside the boot image')
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'stack': stack, 'reset': reset, 'load_address': 0x410000}


def touch_scenario_error(scenario):
    """Check the milestones that the virtual touch scenario itself requires."""
    if not isinstance(scenario, dict):
        return 'result unavailable'
    if scenario.get('error'):
        return str(scenario['error'])
    required = ('attempted', 'ready', 'accepted', 'released', 'deadline_fired',
                'reply_accepted', 'followup_timer', 'schedule_reply_accepted',
                'cadence_registers_time_unchanged', 'display_timer', 'display_detail')
    missing = [name for name in required if scenario.get(name) is not True]
    if missing:
        return 'missing or failed milestones: ' + ', '.join(missing)
    return None


def invalid_cpu_fault_register(observation):
    faults = observation.get('cpu_faults', {})
    if not isinstance(faults, dict):
        return 'cpu_faults'
    for key in ('cfsr', 'hfsr'):
        if key in faults and (type(faults[key]) is not int or not 0 <= faults[key] <= 0xffffffff):
            return key
    return None


def invalid_display_rejections(observation):
    display = observation.get('display', {})
    if not isinstance(display, dict):
        return True
    if 'rejections' not in display:
        return False
    value = display['rejections']
    return type(value) is not int or value < 0


def invalid_model_violation_count(observation):
    system = observation.get('system_control', {})
    if not isinstance(system, dict):
        return 'system_control'
    for source, key, label in ((observation, 'memory_policy_violations', 'memory_policy_violations'),
                               (system, 'violations', 'system_control.violations')):
        if key in source and (type(source[key]) is not int or source[key] < 0):
            return label
    return None


def interpret_observation(observation, *, require_cpu_faults=False):
    if observation.get('stop_reason') in ('pre-start-failure', 'runner-error', 'host-timeout', 'observation-missing', 'observation-invalid'):
        return observation['stop_reason']
    if type(require_cpu_faults) is not bool:
        return 'observation-invalid'
    faults = observation.get('cpu_faults')
    if require_cpu_faults and (not isinstance(faults, dict) or not {'cfsr', 'hfsr'} <= faults.keys()):
        return 'observation-invalid'
    if invalid_cpu_fault_register(observation):
        return 'observation-invalid'
    if invalid_display_rejections(observation):
        return 'observation-invalid'
    if invalid_model_violation_count(observation):
        return 'observation-invalid'
    if observation.get('stop_reason') == 'cpu-lockup' and observation.get('lockup') is not True:
        return 'observation-invalid'
    display = observation.get('display', {})
    if (observation.get('memory_policy_violations', 0) or observation.get('unhandled_accesses')
            or observation.get('system_control', {}).get('violations', 0)
            or display.get('rejections', 0) or display.get('fault', '')):
        return 'model-fault'
    if observation.get('lockup') is True:
        return 'cpu-lockup'
    if any(observation.get('cpu_faults', {}).get(key, 0) for key in ('cfsr', 'hfsr')):
        return 'cpu-fault'
    if observation.get('virtual_limit_requested') and observation.get('stop_reason') == 'host-limit':
        return 'virtual-limit-not-reached'
    scenario = observation.get('device_touch_scenario')
    if scenario is not None and touch_scenario_error(scenario):
        return 'scenario-failure'
    if observation.get('paused') or observation.get('halted') or observation.get('stop_reason') == 'machine-stopped':
        return 'machine-stopped'
    if observation.get('error'):
        return 'execution-error'
    if observation.get('frame_validation_error') or observation.get('first_frame_error'):
        return 'invalid-frame'
    if not observation.get('instructions', 0):
        return 'no-execution-observed'
    if observation.get('virtual_limit_requested') and observation.get('stop_reason') != 'virtual-limit':
        return 'virtual-limit-not-reached'
    imu_capture = observation.get('imu_feature_capture')
    if isinstance(imu_capture, dict) and imu_capture.get('validation_error'):
        return 'invalid-imu-capture'
    return 'execution-observed'


def boot_entry_status(info, observation):
    if info.get('entry') != 'boot-reset':
        return 'not-applicable'
    if info.get('entry_observer') is False:
        return 'observer-disabled'
    entry = observation.get('entry_observation')
    if not isinstance(entry, dict) or type(entry.get('boot_reset_hits')) is not int or entry['boot_reset_hits'] < 0:
        return 'unavailable'
    if entry['boot_reset_hits'] <= 0:
        return 'not-observed' if type(entry.get('dropped_events')) is int and entry['dropped_events'] == 0 else 'unavailable'
    boot, context = info.get('boot'), entry.get('boot_context')
    if not isinstance(boot, dict) or not isinstance(context, dict):
        return 'unavailable'
    values = (boot.get('reset'), boot.get('stack'), boot.get('load_address'),
              context.get('pc'), context.get('sp'), context.get('vector_table'))
    if not all(type(value) is int for value in values):
        return 'unavailable'
    return 'observed' if (values[0] & ~1, values[1], values[2]) == values[3:] else 'context-mismatch'


def main_entry_status(info, observation):
    if info.get('entry') != 'boot-reset' and info.get('entry_observer_scope') != 'main-reset':
        return 'not-instrumented'
    if info.get('entry_observer') is False:
        return 'observer-disabled'
    entry = observation.get('entry_observation')
    if not isinstance(entry, dict) or type(entry.get('main_reset_hits')) is not int or entry['main_reset_hits'] < 0:
        return 'unavailable'
    if entry['main_reset_hits'] <= 0:
        return 'not-observed' if type(entry.get('dropped_events')) is int and entry['dropped_events'] == 0 else 'unavailable'
    context, reset = entry.get('context'), info.get('reset')
    if not isinstance(context, dict) or type(context.get('pc')) is not int or type(reset) is not int:
        return 'unavailable'
    return 'observed' if context['pc'] == (reset & ~1) else 'context-mismatch'


def reset_context_status(info, observation):
    if main_entry_status(info, observation) != 'observed':
        return 'unavailable'
    context = (observation.get('entry_observation') or {}).get('context') or {}
    values = (info.get('stack'), info.get('load_address'), context.get('sp'), context.get('vector_table'))
    if not all(type(value) is int for value in values):
        return 'unavailable'
    return 'verified' if values[:2] == values[2:] else 'mismatch'


def main_entry_requirement(info, observation):
    """Return whether observed reset contexts establish the requested entry path."""
    if main_entry_status(info, observation) != 'observed' or reset_context_status(info, observation) != 'verified':
        return False
    if info.get('entry') != 'boot-reset':
        return True
    if boot_entry_status(info, observation) != 'observed':
        return False
    entry = observation.get('entry_observation') or {}
    first, second = entry.get('boot_first'), entry.get('main_first')
    return type(first) is int and type(second) is int and 0 < first < second


def compare_reports(left, right):
    def summary(report):
        if not isinstance(report, dict):
            raise ValueError('Invalid exploratory report')
        info, observation = report.get('input'), report.get('observation')
        if not isinstance(info, dict) or not isinstance(observation, dict) or not info.get('sha256'):
            raise ValueError('Invalid exploratory report')
        detail = bool(observation.get('display', {}).get('has_detail', False))
        capture = observation.get('frame_capture', {})
        if observation.get('frame_validation_error'):
            frame_observed = False
        elif capture.get('status') == 'captured' and capture.get('sha256'):
            frame_observed = True
        elif detail:
            frame_observed = None  # Historical reports did not record capture validation.
        else:
            frame_observed = False
        return {'sha256': info['sha256'], 'source_sha256': info.get('source_sha256', info['sha256']),
                'offset': info.get('offset', 0), 'board': info.get('board'),
                'status': interpret_observation(observation, require_cpu_faults=info.get('cpu_faults_required', False)),
                'instructions': observation.get('instructions'),
                'virtual_ticks': observation.get('virtual_ticks'),
                'display_detail_reported': detail, 'frame_observed': frame_observed,
                'main_entry': main_entry_status(info, observation), 'boot_entry': boot_entry_status(info, observation),
                'reset_context': reset_context_status(info, observation)}
    a, b = summary(left), summary(right)
    first, second = left['input'], right['input']
    keys = ('model_sha256', 'runtime_sha256', 'probe_sha256', 'renode_image', 'wall_seconds', 'virtual_seconds', 'rtc_effective', 'controller_profile', 'controller_version_limit', 'entry', 'boot', 'entry_observer', 'entry_observer_scope', 'device_touch_screen', 'device_touch_sha256', 'precise_input_start', 'precise_timer_sha256', 'imu_feature_observer')
    required = ('model_sha256', 'runtime_sha256', 'probe_sha256', 'renode_image', 'wall_seconds', 'rtc_effective', 'controller_profile', 'entry', 'entry_observer')
    def observer_valid(info):
        observer = info.get('imu_feature_observer')
        return (observer is None or (isinstance(observer, dict) and type(observer.get('candidate_pc')) is int
                and isinstance(observer.get('observer_sha256'), str)
                and re.fullmatch(r'[0-9a-f]{64}', observer['observer_sha256']) is not None))
    same = (all(first.get(k) is not None and second.get(k) is not None for k in required)
            and observer_valid(first) and observer_valid(second)
            and all(first.get(k) == second.get(k) for k in keys))
    return {'same_model': same, 'left': a, 'right': b}


def render_comparison(comparison):
    import html
    import json
    warning = ('The recorded model and observation settings match.' if comparison['same_model']
               else 'Different model or observation settings: differences cannot be attributed to firmware alone.')
    details = html.escape(json.dumps(comparison, indent=2))
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Blackwall comparison</title>'
            '<body style="background:#101113;color:#eee;font:16px system-ui;max-width:960px;margin:40px auto;padding:0 20px">'
            '<h1>Exploratory run comparison</h1><p>' + warning + '</p><p>Virtual-time stops are sampled and not exact; do not interpret counts as a performance comparison. These observations do not establish boot or physical compatibility.</p>'
            '<pre style="overflow:auto">' + details + '</pre></body></html>')


def compare_files(left, right, output):
    import json
    from faceclaw_main import ROOT
    reports = [json.loads(Path(path).read_text(encoding='utf-8')) for path in (left, right)]
    comparison = compare_reports(*reports)
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    output.mkdir(mode=0o700, parents=True)
    (output / 'comparison.json').write_text(json.dumps(comparison, indent=2) + '\n', encoding='utf-8')
    page = output / 'index.html'
    page.write_text(render_comparison(comparison), encoding='utf-8')
    return page


def apply_rtc_profile(strict, board, stock_strict):
    start = '    public sealed class BlackwallRtcAdapter'
    end = '\nnamespace Antmicro.Renode.Peripherals.Miscellaneous'
    def bounds(text):
        if text.count(start) != 1:
            raise ValueError('Unexpected RTC class layout')
        first = text.index(start)
        return first, text.index(end, first)
    first, last = bounds(strict)
    source_first, source_last = bounds(stock_strict)
    replacement = stock_strict[source_first:source_last]
    old = '    halLowUpperWrites: false\n'
    if board.count(old) != 1 or 'bool independentWeekday=false' not in replacement:
        raise ValueError('Unexpected RTC profile layout')
    return (strict[:first] + replacement + strict[last:],
            board.replace(old, '    halLowUpperWrites: true\n    independentWeekday: true\n'))


def apply_controller_profile(strict, board, stock_strict, limit=1):
    if not isinstance(limit, int) or not 1 <= limit <= 32:
        raise ValueError('Controller version response limit must be 1..32')
    marker = '    public sealed class BlackwallEm9305EventPeer'
    end = '\nnamespace Antmicro.Renode.Peripherals.Miscellaneous'
    def bounds(text):
        if text.count(marker) != 1:
            raise ValueError('Unexpected controller model layout')
        first = text.index(marker)
        return first, text.index(end, first)
    first, last = bounds(strict)
    source_first, source_last = bounds(stock_strict)
    replacement = stock_strict[source_first:source_last]
    anchor = 'spi_header: Miscellaneous.BlackwallEm9305EventPeer @ none\n'
    if board.count(anchor) != 1 or 'runtimeLocalVersionLimit=0' not in replacement:
        raise ValueError('Unexpected controller profile layout')
    settings = '    runtimeLocalVersionHex: "0d34120d5a007856"\n    runtimeLocalVersionLimit: ' + str(limit) + '\n'
    return strict[:first] + replacement + strict[last:], board.replace(anchor, anchor + settings)


def apply_stock23_variant(board):
    old = 'vendorStartupHex: "0143fc0669df226531fc01f2ff08ff7d010fb819000001c4fc0106"'
    new = 'vendorStartupHex: "0143fc0669df226531fc01f2ff08ff7c010fb819000001c4fc0106"'
    if board.count(old) != 1:
        raise ValueError('Unexpected stock23 board source')
    return board.replace(old, new)


def apply_observer_fixture(strict, stock_strict):
    # Copy the complete observation namespace so hook and snapshot types stay aligned.
    marker = '    public sealed class BlackwallExecutionObserver'
    namespace = 'namespace Antmicro.Renode.Peripherals.Miscellaneous'
    if strict.count(marker) != 1 or stock_strict.count(marker) != 1:
        raise ValueError('Unexpected observer fixture class layout')
    a, b = strict.index(marker), stock_strict.index(marker)
    left_start, right_start = strict.rfind(namespace, 0, a), stock_strict.rfind(namespace, 0, b)
    left_end, right_end = strict.find(namespace, a), stock_strict.find(namespace, b)
    if min(left_start, right_start, left_end, right_end) < 0:
        raise ValueError('Unexpected observer fixture namespace layout')
    return strict[:left_start] + stock_strict[right_start:right_end] + strict[left_end:]


def apply_boot_fixture(strict, board, stock_strict):
    end = '\nnamespace Antmicro.Renode.Peripherals.Miscellaneous'
    for name in ('BlackwallMemoryPolicy', 'BlackwallOtaMarkerRead'):
        marker = '    public sealed class ' + name
        if strict.count(marker) != 1 or stock_strict.count(marker) != 1:
            raise ValueError('Unexpected boot fixture class layout')
        a, b = strict.index(marker), stock_strict.index(marker)
        strict = strict[:a] + stock_strict[b:stock_strict.index(end, b)] + strict[strict.index(end, a):]
    strict = apply_observer_fixture(strict, stock_strict)
    anchor = 'ota_marker: Miscellaneous.BlackwallOtaMarkerRead @ none\n    profile: "cleared"\n'
    if board.count(anchor) != 1 or '\nboot: Memory.MappedMemory @ sysbus 0x410000\n' in board:
        raise ValueError('Unexpected boot fixture board layout')
    board = board.replace(anchor, anchor + '    bootReadPc: 0x42e582\n')
    board += '\nboot: Memory.MappedMemory @ sysbus 0x410000\n    size: 0x28000\n'
    return strict, board


def render_report(info, observation, name, has_frame=False):
    import html
    import json
    result = interpret_observation(observation, require_cpu_faults=info.get('cpu_faults_required', False))
    details = html.escape(json.dumps({'input': info, 'observation': observation}, indent=2))
    picture = '<h2>Virtual display capture</h2><img src="screen.png" alt="Virtual display frame" style="max-width:100%;image-rendering:pixelated">' if has_frame else ''
    samples = observation.get('samples', [])
    sample_view = ('<h2>Observation samples</h2><p>Host-time samples are asynchronous and are not a complete event trace.</p><pre style="overflow:auto">' + html.escape(json.dumps(samples, indent=2)) + '</pre>') if samples else ''
    entry = ('bootloader reset' if info.get('entry') == 'boot-reset' else 'main reset')
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>Blackwall exploratory execution</title><body style="background:#101113;color:#eee;font:16px system-ui;max-width:960px;margin:40px auto;padding:0 20px">'
            '<h1>Exploratory ' + entry + '</h1><p>Input: ' + html.escape(name) + '</p><p>Result: ' + result + '</p>'
            '<p>Main reset entry: ' + main_entry_status(info, observation) + '</p>'
            '<p>Boot reset entry: ' + boot_entry_status(info, observation) + '</p>'
            '<p>Reset context: ' + reset_context_status(info, observation) + '</p>'
            '<p>Experimental firmware-family board model. Peripheral behavior includes firmware-specific assumptions. '
            'Optional controller responses and RTC state are synthetic fixtures. '
            'Execution is not evidence of a successful boot, device compatibility, or real hardware behavior. '
            'Execution starts at ' + entry + '.</p>' + picture + sample_view + '<pre style="overflow:auto">' + details + '</pre>'
            '<p><a href="renode.log">Renode log</a></p><p>This directory contains a firmware copy; do not share it.</p></body></html>')


def collect_observation(execute, command, output, timeout, *, require_cpu_faults=False):
    """Preserve host failures separately from guest execution observations."""
    import json
    execution_error = None
    try:
        execute(command, output, 'renode', timeout=timeout, stream=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        execution_error = exc
        if isinstance(exc, subprocess.TimeoutExpired):
            result = {'stop_reason': 'host-timeout', 'error': str(exc)}
            if getattr(exc, 'cleanup_error', None):
                result['cleanup_error'] = exc.cleanup_error
            return result
    marker_path = output / 'exports/pre-start-error.json'
    if marker_path.is_file():
        try:
            marker = json.loads(marker_path.read_text(encoding='utf-8'))
            if isinstance(marker, dict) and marker.get('stage') == 'observer-setup' and isinstance(marker.get('error'), str):
                result = {'stop_reason': 'pre-start-failure', 'stage': marker['stage'], 'error': marker['error']}
                if getattr(execution_error, 'cleanup_error', None):
                    result['cleanup_error'] = execution_error.cleanup_error
                return result
        except (OSError, ValueError):
            pass
    if execution_error is not None:
        result = {'stop_reason': 'runner-error', 'error': str(execution_error)}
        if getattr(execution_error, 'cleanup_error', None):
            result['cleanup_error'] = execution_error.cleanup_error
        return result
    try:
        text = (output / 'exports/observation.json').read_text(encoding='utf-8')
    except OSError as exc:
        return {'stop_reason': 'observation-missing', 'error': str(exc)}
    try:
        observation = json.loads(text)
        if not isinstance(observation, dict) or type(observation.get('instructions')) is not int or observation['instructions'] < 0:
            raise ValueError('Expected a nonnegative instruction count')
        for key in ('display', 'system_control', 'cpu_faults'):
            if key in observation and not isinstance(observation[key], dict):
                raise ValueError(f'Expected {key} to be an object')
        if require_cpu_faults and (not isinstance(observation.get('cpu_faults'), dict)
                                   or not {'cfsr', 'hfsr'} <= observation['cpu_faults'].keys()):
            raise ValueError('Expected cpu_faults with both cfsr and hfsr')
        invalid_register = invalid_cpu_fault_register(observation)
        if invalid_register:
            raise ValueError(f'Expected {invalid_register} to be an unsigned 32-bit integer')
        if invalid_display_rejections(observation):
            raise ValueError('Expected display rejections to be a nonnegative integer')
        invalid_count = invalid_model_violation_count(observation)
        if invalid_count:
            raise ValueError(f'Expected {invalid_count} to be a nonnegative integer')
        if observation.get('stop_reason') not in ('host-limit', 'virtual-limit', 'machine-stopped', 'cpu-lockup'):
            raise ValueError('Unknown or missing guest stop reason')
        if observation.get('stop_reason') == 'cpu-lockup' and observation.get('lockup') is not True:
            raise ValueError('Lockup stop requires an asserted lockup signal')
        return observation
    except (ValueError, TypeError) as exc:
        return {'stop_reason': 'observation-invalid', 'error': str(exc)}


def runtime_options(wall_seconds, virtual_seconds, main_reset, entry, entry_observer, boot_reset=None, device_touch_screen=False, precise_input_start=False):
    return {'wall_seconds': wall_seconds, 'virtual_seconds': virtual_seconds, 'main_reset': main_reset,
            'entry': entry, 'entry_observer': entry_observer, 'boot_reset': boot_reset,
            'device_touch_screen': device_touch_screen, 'precise_input_start': precise_input_start}


def inspect_renode_image(image_id):
    """Check local image identity and platform, not firmware compatibility."""
    import json
    result = subprocess.run(['docker', 'image', 'inspect', image_id, '--format', '{{json .}}'],
                            capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise ValueError('Selected Renode image is not available locally')
    info = json.loads(result.stdout)
    if not isinstance(info, dict) or info.get('Id') != image_id or info.get('Os') != 'linux' or info.get('Architecture') not in ('amd64', 'arm64'):
        raise ValueError('Selected image identity or platform is unsupported')
    return {'os': info['Os'], 'architecture': info['Architecture']}


def run(main_image, output, wall_seconds=15, board=None, rtc_profile='fixture-default', controller_profile='fixture-default', controller_version_limit=1, virtual_seconds=None, main_offset=0, boot_image=None, entry_observer=True, preflight=False, shared_iom=False, stock24_cold_boot=False, renode_image=None, device_touch_screen=False, precise_input_start=False, reference_main=None, imu_feature_fixture=None, observe_imu_feature=False, imu_base_fixture=None, reference_fingerprint=None, *, on_output_created=None, imu_bootstrap=False):
    import json
    import shutil
    from faceclaw_main import COMPONENTS, IMAGE, MODEL, ROOT, digest
    from frame_a8 import frame_png
    from run_renode_m55_probe import execute
    import re

    if renode_image is not None and (not isinstance(renode_image, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', renode_image)):
        raise ValueError('Renode image must be an immutable full sha256 image ID')
    selected_image = renode_image or IMAGE
    image_source = 'pinned-default' if selected_image == IMAGE else 'explicit-unreviewed'

    if imu_bootstrap and (
            board != 'shared-experimental' or not observe_imu_feature
            or preflight or main_offset != 0 or boot_image is not None
            or virtual_seconds != 12 or wall_seconds != 120 or not entry_observer
            or renode_image is not None or device_touch_screen
            or reference_main is not None or reference_fingerprint is not None
            or imu_base_fixture is not None or imu_feature_fixture is not None):
        raise ValueError('IMU bootstrap requires bounded shared-board direct-main capture only')

    board_selection = 'default-exact-main-sha256' if board is None else 'explicit'
    if board is None:
        board = 'auto'
    if board not in ('auto', 'faceclaw38', 'stock23', 'stock24', 'shared-experimental'):
        raise ValueError('Unknown experimental board profile')
    if type(shared_iom) is not bool:
        raise ValueError('Shared IOM selection must be a boolean')
    if type(stock24_cold_boot) is not bool:
        raise ValueError('Stock24 cold boot selection must be a boolean')
    if stock24_cold_boot and (boot_image is None or board not in ('auto', 'faceclaw38')):
        raise ValueError('Stock24 cold boot requires a boot image and faceclaw38 board')
    if rtc_profile not in ('fixture-default', 'independent-weekday'):
        raise ValueError('Unknown RTC profile')
    if controller_profile not in ('fixture-default', 'startup-version'):
        raise ValueError('Unknown controller profile')
    if board == 'stock24' and controller_profile == 'startup-version':
        raise ValueError('Startup-version controller profile is already part of stock24 fixture')
    if not isinstance(controller_version_limit, int) or not 1 <= controller_version_limit <= 32:
        raise ValueError('Controller version response limit must be 1..32')
    if controller_profile != 'startup-version' and controller_version_limit != 1:
        raise ValueError('Controller version response limit requires startup-version profile')
    if not isinstance(wall_seconds, int) or not 1 <= wall_seconds <= 120:
        raise ValueError('Observation duration must be 1..120 host seconds')
    if virtual_seconds is not None and (type(virtual_seconds) is not int or not 1 <= virtual_seconds <= 120):
        raise ValueError('Virtual observation duration must be 1..120 seconds')
    if type(device_touch_screen) is not bool or (device_touch_screen and virtual_seconds is None):
        raise ValueError('Device touch scenario requires an explicit virtual duration')
    if type(precise_input_start) is not bool or (precise_input_start and (not device_touch_screen or virtual_seconds is None)):
        raise ValueError('Precise input start requires the touch scenario and an explicit virtual duration')
    info = inspect_image(main_image, offset=main_offset)
    base_fixture = None
    if imu_base_fixture is not None:
        from imu_base_template import read_base_fixture
        base_fixture = read_base_fixture(imu_base_fixture)
        info['imu_base_fixture'] = {'source': 'user-supplied', 'size': len(base_fixture), 'sha256': digest(base_fixture)}
    if board == 'auto':
        board = REVIEWED_BOARD_IMAGES.get(info['sha256'])
        if board is None:
            raise UnreviewedMainError(info)
        if board_selection != 'default-exact-main-sha256':
            board_selection = 'exact-main-sha256'
    if type(observe_imu_feature) is not bool or (observe_imu_feature and board != 'shared-experimental'):
        raise ValueError('IMU feature observation requires the shared experimental board')
    if observe_imu_feature:
        from imu_loader_preflight import inspect as inspect_imu_loader
        loader = inspect_imu_loader(main_image, main_offset)
        candidate = loader['candidate']
        if loader['main_sha256'] != info['sha256'] or loader['source_sha256'] != info['source_sha256']:
            raise ValueError('Main input changed during IMU loader inspection')
        if candidate['status'] != 'unique-aligned-match' or candidate['aligned_count'] != 1 or len(candidate['addresses']) != 1:
            raise ValueError('IMU feature observation requires exactly one aligned loader candidate')
        observer_pc = int(candidate['addresses'][0], 16)
        info['imu_feature_observer'] = {'candidate_pc': observer_pc, 'signature_sha256': loader['signature_sha256'],
                                        'compatibility': 'unknown', 'scope': 'experimental-read-only'}
    if stock24_cold_boot and board != 'faceclaw38':
        raise ValueError('Stock24 cold boot requires a boot image and faceclaw38 board')
    if board == 'shared-experimental' and (shared_iom or stock24_cold_boot or
            rtc_profile != 'fixture-default' or controller_profile != 'fixture-default'):
        raise ValueError('Shared experimental board includes its own fixtures and cannot combine board modifiers')
    if board == 'shared-experimental':
        from shared_board_preflight import inspect as inspect_shared_board
        if imu_bootstrap:
            inspection = inspect_shared_board(main_image, main_offset, imu_bootstrap=True)
        elif base_fixture is not None:
            inspection = inspect_shared_board(main_image, main_offset, base_fixture=base_fixture)
        else:
            inspection = inspect_shared_board(main_image, main_offset)
        if inspection['main_sha256'] != info['sha256'] or inspection['source_sha256'] != info['source_sha256']:
            raise ValueError('Main input changed during shared-board inspection')
        info['shared_preflight'] = inspection
    if board == 'stock24' and controller_profile == 'startup-version':
        raise ValueError('Startup-version controller profile is already part of stock24 fixture')
    if reference_main is not None and reference_fingerprint is not None:
        raise ValueError('Select one reference: image or fingerprint')
    if reference_main is not None:
        from board_anchor_audit import audit
        comparison = (audit(board, reference_main, main_image, main_offset, base_fixture=base_fixture)
                      if base_fixture is not None else audit(board, reference_main, main_image, main_offset))
        if (comparison['candidate_sha256'] != info['sha256']
                or comparison['source_sha256'] != info['source_sha256']):
            raise ValueError('Main input changed during board comparison')
        info['board_anchor_audit'] = comparison
    if reference_fingerprint is not None:
        import json
        from board_anchor_audit import compare_fingerprint
        contents = read_bounded_image(reference_fingerprint, 131072, 'Fingerprint exceeds 128 KiB')
        comparison = compare_fingerprint(json.loads(contents), main_image, main_offset, base_fixture)
        if comparison['board'] != board:
            raise ValueError('Fingerprint board differs from the selected board')
        if (comparison['candidate_sha256'] != info['sha256'] or comparison['source_sha256'] != info['source_sha256']
                or comparison['offset'] != main_offset):
            raise ValueError('Main input changed during board comparison')
        comparison['fingerprint_sha256'] = digest(contents)
        info['board_fingerprint_audit'] = comparison
    info['entry'] = 'boot-reset' if boot_image is not None else 'main-reset'
    shared_boot_marker = None
    if boot_image is not None:
        from boot_anchor_audit import REFERENCE_SHA as REVIEWED_BOOT_SHA
        from shared_board import SHARED_BOOT_MARKERS
        info['boot'] = inspect_boot(boot_image)
        boot_sha256 = info['boot']['sha256']
        if board == 'shared-experimental':
            shared_boot_marker = SHARED_BOOT_MARKERS.get(boot_sha256)
        marker_pc = None
        assumption = 'unreviewed boot marker consumer disabled; unsupported reads remain guarded'
        if shared_boot_marker is not None:
            version, marker_pc, _ = shared_boot_marker
            assumption = f'stock {version} marker fixture'
        elif boot_sha256 == REVIEWED_BOOT_SHA:
            marker_pc = '0x42e582'
            assumption = 'stock 2.4 marker fixture'
        reviewed_boot = marker_pc is not None
        info['boot_fixture'] = {'marker_consumer_pc': marker_pc,
                                'marker_state': 'enabled-reviewed' if reviewed_boot else 'disabled-unreviewed',
                                'assumption': assumption,
                                'image_review': 'exact-reviewed-image' if reviewed_boot else 'unreviewed-image',
                                'compatibility': 'unknown'}
    if type(entry_observer) is not bool:
        raise ValueError('Entry observer must be a boolean')
    info['entry_observer'] = entry_observer
    info['cpu_faults_required'] = True
    info['entry_observer_scope'] = 'boot-and-main-reset' if boot_image is not None else 'main-reset'
    info['wall_seconds'] = wall_seconds
    info['virtual_seconds'] = virtual_seconds
    info['board'] = board
    info['board_selection'] = board_selection
    info['experimental_shared_iom'] = shared_iom
    info['experimental_stock24_cold_boot'] = stock24_cold_boot
    info['mspi1_retention_model'] = {
        'configured': True,
        'scope': 'all-generic-main-profiles',
        'assumption': 'external NOR remains powered when the MSPI1 controller powers down',
        'hardware_verified': False,
    }
    info['device_touch_screen'] = device_touch_screen
    info['precise_input_start'] = precise_input_start
    if device_touch_screen:
        info['device_touch_sha256'] = digest((ROOT / 'models/generic-main/device-touch.py').read_bytes())
    if precise_input_start:
        info['precise_timer_sha256'] = digest((ROOT / 'models/generic-main/precise-start.cs').read_bytes())
    info['rtc_profile'] = rtc_profile
    info['controller_profile'] = controller_profile
    if controller_profile == 'startup-version':
        info['controller_version_limit'] = controller_version_limit
    info['rtc_effective'] = ('independent-weekday' if board in ('stock24', 'shared-experimental') or rtc_profile == 'independent-weekday'
                             else 'counter-writes-disabled')
    if type(preflight) is not bool:
        raise ValueError('Preflight must be a boolean')
    if not preflight:
        if output is None:
            raise ValueError('Output is required for execution')
        output = Path(output).expanduser().resolve()
        if output.exists() or output.is_relative_to(ROOT):
            raise ValueError('Output must be a new directory outside the repository')
    components = {}
    for name in ('strict.cs', 'activation.cs', 'board.repl', 'probe.resc'):
        if board in ('stock24', 'shared-experimental') and name in ('strict.cs', 'board.repl'):
            spec = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text(encoding='utf-8'))['components'][name]
            data = (ROOT / spec['path']).read_bytes()
            expected = spec['sha256']
        else:
            data = (MODEL / name).read_bytes()
            expected = COMPONENTS[name]
        if name == 'board.repl':
            from imu_base_template import hydrate_board
            if not imu_bootstrap:
                data = hydrate_board(data, expected, base_fixture)
        elif digest(data) != expected:
            raise ValueError('Experimental board component hash mismatch: ' + name)
        components[name] = data
    if board == 'shared-experimental':
        from shared_board import assemble, select_shared_boot_marker
        components['strict.cs'], components['board.repl'] = assemble(components['strict.cs'], components['board.repl'], imu_bootstrap=imu_bootstrap)
        if shared_boot_marker is not None:
            components['board.repl'] = select_shared_boot_marker(components['board.repl'], boot_sha256)
    if observe_imu_feature:
        observer_code = (ROOT / 'models/generic-main/imu-feature-observer.cs').read_bytes()
        if b'BlackwallImuFeatureObserver' in components['strict.cs']:
            raise ValueError('Unexpected duplicate IMU feature observer')
        components['strict.cs'] += b'\n' + observer_code
        info['imu_feature_observer']['observer_sha256'] = digest(observer_code)
        info['imu_feature_observer']['observer_size'] = len(observer_code)
    if board == 'stock23':
        components['board.repl'] = apply_stock23_variant(components['board.repl'].decode('utf-8')).encode('utf-8')
    if board in ('faceclaw38', 'stock23'):
        spec = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text(encoding='utf-8'))['components']['strict.cs']
        rtc_source = (ROOT / spec['path']).read_bytes()
        if digest(rtc_source) != spec['sha256']:
            raise ValueError('RTC model source hash mismatch')
        strict, platform, stock_strict = components['strict.cs'].decode('utf-8'), components['board.repl'].decode('utf-8'), rtc_source.decode('utf-8')
        if stock24_cold_boot:
            strict = stock_strict
        if rtc_profile == 'independent-weekday':
            strict, platform = apply_rtc_profile(strict, platform, stock_strict)
        if controller_profile == 'startup-version':
            strict, platform = apply_controller_profile(strict, platform, stock_strict, controller_version_limit)
        if boot_image is not None:
            strict, platform = apply_boot_fixture(strict, platform, stock_strict)
        else:
            strict = apply_observer_fixture(strict, stock_strict)
        components['strict.cs'], components['board.repl'] = strict.encode('utf-8'), platform.encode('utf-8')
    if shared_iom:
        from iom_shared_power_model import compose, board_profile
        strict = compose(components['strict.cs'].decode('utf-8'))
        platform = board_profile(components['board.repl'].decode('utf-8'))
        components['strict.cs'], components['board.repl'] = strict.encode('utf-8'), platform.encode('utf-8')
    if boot_image is not None:
        if not reviewed_boot:
            marker = b'    bootReadPc: 0x42e582\n'
            if components['board.repl'].count(marker) != 1:
                raise ValueError('Unexpected boot marker configuration')
            components['board.repl'] = components['board.repl'].replace(marker, b'', 1)
        old = b'cpu VectorTableOffset 0x438000'
        replacement = b'sysbus LoadBinary @/work/boot.bin 0x410000\ncpu VectorTableOffset 0x410000'
        if components['probe.resc'].count(old) != 1:
            raise ValueError('Unexpected reset script layout')
        components['probe.resc'] = components['probe.resc'].replace(old, replacement)
    if device_touch_screen and board != 'shared-experimental':
        from generic_first_frame import compose
        components['strict.cs'] = compose(components['strict.cs'].decode('utf-8')).encode('utf-8')
    if precise_input_start:
        marker = b'include @/work/activation.cs\n'
        if components['probe.resc'].count(marker) != 1:
            raise ValueError('Unexpected timer script layout')
        components['probe.resc'] = components['probe.resc'].replace(marker, marker + b'include @/work/precise-start.cs\n')
    board_data = components['board.repl']
    pattern = rb'(?m)^([ \t]*patchFeatureHex: ")([0-9a-fA-F]{750})(")$'
    matches = list(re.finditer(pattern, board_data))
    if len(matches) != 1:
        raise ValueError('Experimental board must contain one 375-byte IMU feature fixture')
    match = matches[0]
    if imu_feature_fixture is None:
        feature = bytes.fromhex(match.group(2).decode('ascii'))
        fixture_source = 'diagnostic-zero' if imu_bootstrap else 'board-default'
    else:
        feature = read_bounded_image(imu_feature_fixture, 375, 'IMU feature fixture must be exactly 375 bytes')
        if len(feature) != 375:
            raise ValueError('IMU feature fixture must be exactly 375 bytes')
        board_data = board_data[:match.start(2)] + feature.hex().encode('ascii') + board_data[match.end(2):]
        fixture_source = 'user-supplied'
    components['board.repl'] = board_data
    info['imu_feature_fixture'] = {'source': fixture_source, 'size': len(feature), 'sha256': digest(feature),
                                   'compatibility': 'unknown'}
    info['model_sha256'] = {name: digest(components[name]) for name in ('strict.cs', 'board.repl')}
    info['renode_image_source'] = image_source
    if preflight:
        info['runtime_sha256'] = digest((ROOT / 'models/generic-main/run.py').read_bytes())
        info['probe_sha256'] = digest(components['probe.resc'])
        info['renode_image'] = selected_image
        return {'executed': False, 'compatibility': 'unknown', 'input': info,
                'limitations': ['Vector and model hash checks do not establish boot compatibility',
                                'Docker availability and image presence were not checked',
                                'Selected fixtures include synthetic and version-specific behavior']}
    if image_source == 'explicit-unreviewed':
        info['renode_image_platform'] = inspect_renode_image(selected_image)
    output.mkdir(mode=0o700, parents=True)
    if on_output_created is not None:
        on_output_created(output)
    (output / 'exports').mkdir(mode=0o700)
    for name, data in components.items():
        (output / name).write_bytes(data)
    if boot_image is not None:
        boot_data = read_bounded_image(boot_image, 0x28000, 'Boot image exceeds the mapped boot region')
        if digest(boot_data) != info['boot']['sha256']:
            raise ValueError('Boot input changed while copying; no execution was started')
        (output / 'boot.bin').write_bytes(boot_data)
    shutil.copyfile(ROOT / 'models/generic-main/run.py', output / 'run.py')
    if device_touch_screen:
        shutil.copyfile(ROOT / 'models/generic-main/device-touch.py', output / 'device-touch.py')
        if digest((output / 'device-touch.py').read_bytes()) != info['device_touch_sha256']:
            raise ValueError('Device touch scenario changed while copying; no execution was started')
    if precise_input_start:
        shutil.copyfile(ROOT / 'models/generic-main/precise-start.cs', output / 'precise-start.cs')
        if digest((output / 'precise-start.cs').read_bytes()) != info['precise_timer_sha256']:
            raise ValueError('Precise timer changed while copying; no execution was started')
    source = read_bounded_image(main_image, MAIN_CAPACITY + main_offset, 'Main image exceeds the mapped main region')
    if digest(source) != info['source_sha256']:
        raise ValueError('Input changed while copying; no execution was started')
    (output / 'main.bin').write_bytes(source[main_offset:])
    copied = inspect_image(output / 'main.bin')
    if any(copied[key] != info[key] for key in ('size', 'sha256', 'stack', 'reset', 'load_address')):
        raise ValueError('Input changed while copying; no execution was started')
    runtime = runtime_options(wall_seconds, virtual_seconds, info['reset'], info['entry'], info['entry_observer'], (info.get('boot') or {}).get('reset'), device_touch_screen, precise_input_start)
    if observe_imu_feature:
        runtime['imu_feature_observer_pc'] = observer_pc
    (output / 'runtime.json').write_text(json.dumps(runtime), encoding='utf-8')
    (output / 'sram-fill.bin').write_bytes(b'\xa5' * 3670016)
    (output / 'itcm-fill.bin').write_bytes(b'\xa5' * 262144)
    info['runtime_sha256'] = digest((output / 'run.py').read_bytes())
    info['probe_sha256'] = digest(components['probe.resc'])
    info['renode_image'] = selected_image
    from generic_capture_recovery import write_manifest
    write_manifest(info, output, Path(main_image).name)
    command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '768m', '--cpus', '1',
               '--pids-limit', '128', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
               '--mount', docker_bind_mount(output, '/work', readonly=True),
               '--mount', docker_bind_mount(output / 'exports', '/work-output'), selected_image,
               '--disable-gui', '--console', '-p', '-e', 'quit', '/work/probe.resc']
    observation = collect_observation(execute, command, output, wall_seconds + 165, require_cpu_faults=True)
    return finish_observation(info, output, observation, Path(main_image).name)


def capture_file_stat(path, *, follow_symlinks=True):
    try:
        metadata = path.stat() if follow_symlinks else path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    return metadata if stat.S_ISREG(metadata.st_mode) else None


def finish_observation(info, output, observation, input_name, recovery=None):
    """Validate collected observations and write the generic capture report."""
    import json
    from frame_a8 import frame_png
    device_touch_screen = info.get('device_touch_screen', False)
    precise_input_start = info.get('precise_input_start', False)
    virtual_seconds = info.get('virtual_seconds')
    error = observation.get('error')
    imu_error = None
    if info.get('imu_feature_observer'):
        observed = observation.get('imu_feature_observation')
        captured = output / 'exports/imu-feature-observed.bin'
        result = {'status': 'not-observed', 'compatibility': 'unknown'}
        if isinstance(observed, dict):
            result['matches'] = observed.get('matches')
            address = observed.get('address')
            if (type(observed.get('matches')) is int and observed['matches'] == 1
                    and observed.get('captured') is True and not observed.get('error')
                    and type(address) is int and 0x20000000 <= address <= 0x20380000 - 375):
                try:
                    metadata = capture_file_stat(captured, follow_symlinks=False)
                    if metadata is not None and metadata.st_size == 375:
                        data = captured.read_bytes()
                        if len(data) == 375:
                            result.update(status='captured', size=375, sha256=hashlib.sha256(data).hexdigest(),
                                          guest_address=address, provenance='guest-request-at-observed-call')
                except OSError as exc:
                    imu_error = f'Cannot read {captured.name}: {exc}'
            if observed.get('captured') is True and result['status'] != 'captured':
                imu_error = imu_error or (f'Cannot verify {captured.name}: expected one capture at a valid '
                                          'SRAM address and a regular 375-byte export without observer errors')
                result.update(status='invalid-capture', validation_error=imu_error)
            if observed.get('error'):
                result['error'] = str(observed['error'])[:300]
        observation['imu_feature_capture'] = result
    scenario_result = observation.get('device_touch_scenario')
    scenario_error = touch_scenario_error(scenario_result) if device_touch_screen else None
    if precise_input_start and scenario_error is None and not precise_input_verified(observation, virtual_seconds):
        scenario_error = 'Precise timer or input time was not verified'
    if not error and scenario_error:
        if not isinstance(scenario_result, dict):
            scenario_result = {'attempted': False}
            observation['device_touch_scenario'] = scenario_result
        scenario_result['error'] = scenario_error
        error = 'Device touch scenario: ' + scenario_error
        observation['error'] = error
    observation.pop('frame_capture', None)
    observation.pop('frame_validation_error', None)
    frame_file = output / 'exports/screen.bin'
    frame_source = frame_file
    screen_png = None
    frame_error = None
    try:
        if capture_file_stat(frame_file) is not None:
            if not observation.get('display', {}).get('has_detail'):
                raise ValueError('Capture exists without a display detail observation')
            frame = frame_file.read_bytes()
            screen_png = frame_png(frame)
            observation['frame_capture'] = {'status': 'captured', 'sha256': hashlib.sha256(frame).hexdigest(),
                                            'size': len(frame), 'validation': 'frame-format-only'}
            display = observation.get('display', {})
            address = display.get('guest_address')
            snapshot = output / 'exports/screen-sram.bin'
            if (display.get('guest_snapshot') is True and type(address) is int
                    and 0x20000000 <= address and address + len(frame) <= 0x20380000):
                frame_source = snapshot
                if capture_file_stat(snapshot) is not None:
                    guest = snapshot.read_bytes()
                    observation['frame_capture']['guest_address'] = address
                    observation['frame_capture']['guest_sha256'] = hashlib.sha256(guest).hexdigest()
                    observation['frame_capture']['validation'] = 'guest-sram-match' if guest == frame else 'guest-sram-mismatch'
        elif observation.get('display', {}).get('has_detail'):
            frame_error = 'Guest frame was reported but capture file is missing'
    except OSError as exc:
        frame_error = f'Cannot read {frame_source.name}: {exc}'
    except ValueError as exc:
        frame_error = 'Invalid captured display frame: ' + str(exc)
    if frame_error:
        observation['frame_validation_error'] = frame_error
        error = error or frame_error
    first_png = None
    if device_touch_screen and not error:
        try:
            from generic_first_frame import validate
            first = validate(output / 'exports', observation.get('display', {}))
            observation['first_frame_capture'] = first
            raw_first = (output / 'exports/FirstDetailed-frame.bin').read_bytes()
            first_png = frame_png(raw_first)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            error = 'First-frame validation failed: ' + str(exc)
            observation['first_frame_error'] = error
    error = error or imu_error
    status = interpret_observation(observation, require_cpu_faults=info.get('cpu_faults_required', False))
    failure = None
    if status != 'execution-observed':
        if status in ('cpu-lockup', 'cpu-fault'):
            context = []
            pc = observation.get('pc')
            if type(pc) is int and 0 <= pc <= 0xffffffff:
                context.append(f'observed stop PC 0x{pc:x}')
            faults = observation.get('cpu_faults')
            if isinstance(faults, dict):
                for key in ('cfsr', 'hfsr'):
                    value = faults.get(key)
                    if type(value) is int and 0 <= value <= 0xffffffff:
                        context.append(f'{key.upper()} 0x{value:x}')
            if context:
                error = '; '.join(context) + ('; ' + str(error) if error else '')
        failure = 'Exploratory observation ended with ' + status
    elif error:
        failure = 'Exploratory run failed'

    report = output / 'index.html'
    report_json = output / 'report.json'
    report_data = {'input': info, 'observation': observation}
    if recovery is not None:
        report_data['recovery'] = recovery
    written_report = None
    try:
        report_json.write_text(json.dumps(report_data, indent=2) + '\n', encoding='utf-8')
        written_report = report_json
        if screen_png is not None:
            (output / 'screen.png').write_bytes(screen_png)
        if first_png is not None:
            (output / 'first-detailed.png').write_bytes(first_png)
        report.write_text(render_report(info, observation, input_name, screen_png is not None), encoding='utf-8')
        written_report = report
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as report_error:
        if failure is None:
            raise
        print('Blackwall probe report:', report_error, file=sys.stderr)

    if failure is not None:
        if written_report is not None:
            failure += '; report: ' + str(written_report)
        if error:
            failure += '; detail: ' + str(error)
        raise RuntimeError(failure)
    return report
