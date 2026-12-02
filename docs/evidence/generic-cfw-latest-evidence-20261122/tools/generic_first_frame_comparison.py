"""Compare guest-validated first detailed frames from generic virtual runs."""
import hashlib
import html
import json
import re
from pathlib import Path

from faceclaw_main import ROOT
from frame_a8 import frame_png
from frame_comparison import compare_pixels, evaluate_expectation
from generic_main_probe import compare_reports, precise_input_verified
from generic_probe_workbench import load_capture_model


def load_capture(path):
    path = Path(path).expanduser().resolve()
    report = json.loads((path / 'report.json').read_text())
    info, observation = report['input'], report['observation']
    components = [('strict.cs', info['model_sha256']['strict.cs']),
                               ('board.repl', info['model_sha256']['board.repl']),
                               ('run.py', info['runtime_sha256']), ('probe.resc', info['probe_sha256']),
                               ('device-touch.py', info['device_touch_sha256'])]
    if info.get('precise_input_start') is True:
        components.append(('precise-start.cs', info['precise_timer_sha256']))
        if not precise_input_verified(observation, info.get('virtual_seconds')):
            raise ValueError('Precise input timing evidence is missing or inconsistent')
    for filename, expected in components:
        if hashlib.sha256((path / filename).read_bytes()).hexdigest() != expected:
            raise ValueError('Retained capture component hash mismatch: ' + filename)
    from generic_capture_recovery import validate_imu_fixture
    validate_imu_fixture(info, (path / 'board.repl').read_bytes())
    model, _ = load_capture_model(path)
    if not model['passed'] or not model.get('first_frame'):
        raise ValueError('Capture lacks a validated first detailed frame')
    frame = (path / 'exports/FirstDetailed-frame.bin').read_bytes()
    return report, frame


def valid_hex(value):
    return isinstance(value, str) and len(value) % 2 == 0 and re.fullmatch(r'[0-9a-f]+', value) is not None


def same_stimulus(left, right):
    fields = ('accepted', 'released', 'reply_bytes', 'reply_accepted',
              'schedule_reply_bytes', 'schedule_reply_accepted', 'clock_mode', 'cadence_registers_time_unchanged')
    a, b = left.get('device_touch_scenario'), right.get('device_touch_scenario')
    def valid(scenario):
        if not isinstance(scenario, dict):
            return False
        for key in ('accepted', 'released', 'reply_accepted', 'schedule_reply_accepted', 'cadence_registers_time_unchanged'):
            if scenario.get(key) is not True:
                return False
        if type(scenario.get('clock_mode')) is not int or scenario['clock_mode'] != 2:
            return False
        for key in ('reply_bytes', 'schedule_reply_bytes'):
            if not valid_hex(scenario.get(key)):
                return False
        requests, followups = scenario.get('requests'), scenario.get('followup_requests')
        if (not isinstance(requests, list) or len(requests) != 2 or not all(valid_hex(x) for x in requests)
                or not isinstance(followups, list) or not followups or not all(valid_hex(x) for x in followups)):
            return False
        return True
    if not valid(a) or not valid(b):
        return False
    start_a, start_b = a.get('start_ticks'), b.get('start_ticks')
    return (type(start_a) is int and start_a >= 0 and type(start_b) is int and start_a == start_b
            and all(key in a and key in b and a[key] == b[key] for key in fields))


def guest_uart_comparison(left, right):
    """Compare guest TX separately from injected virtual RX responses."""
    first, second = left.get('device_touch_scenario'), right.get('device_touch_scenario')
    first = first if isinstance(first, dict) else {}
    second = second if isinstance(second, dict) else {}
    result = {}
    for label, key in (('initial', 'requests'), ('followup', 'followup_requests')):
        a, b = first.get(key), second.get(key)
        valid = lambda value: isinstance(value, list) and all(valid_hex(item) for item in value)
        result[label] = {'left': a if valid(a) else None, 'right': b if valid(b) else None,
                         'equal': a == b if valid(a) and valid(b) else None}
    return result


def scenario_settings_recorded(info):
    """Require explicit timing and input settings for causal comparisons."""
    return (info.get('device_touch_screen') is True
            and type(info.get('virtual_seconds')) is int and info['virtual_seconds'] > 0
            and type(info.get('precise_input_start')) is bool)


def compare(left, right, output, expected=None):
    a, first = load_capture(left)
    b, second = load_capture(right)
    conditions = (scenario_settings_recorded(a['input']) and scenario_settings_recorded(b['input'])
                  and compare_reports(a, b)['same_model'] and same_stimulus(a['observation'], b['observation']))
    pixels = compare_pixels(first, second)
    peak = max(max(first), max(second))
    result = {'conditions_match': conditions, 'pixels': pixels,
              'preview': {'available': 0 < peak < 255, 'shared_peak': peak,
                          'method': 'shared-linear-peak' if 0 < peak < 255 else 'raw'},
              'guest_uart_requests': guest_uart_comparison(a['observation'], b['observation']),
              'stimulus_start_ticks': {'left': (a['observation'].get('device_touch_scenario') or {}).get('start_ticks'),
                                       'right': (b['observation'].get('device_touch_scenario') or {}).get('start_ticks')},
              'left': {'main_sha256': a['input']['sha256'], 'first_frame': a['observation']['first_frame_capture']['FirstDetailed']},
              'right': {'main_sha256': b['input']['sha256'], 'first_frame': b['observation']['first_frame_capture']['FirstDetailed']},
              'limitations': ['Matched recorded settings and packets do not establish instruction-identical execution.',
                              'Guest UART requests are outputs; injected virtual replies may depend on those requests.',
                              'First detailed frames are modeled device completions, not physical timing or compatibility.']}
    if expected is not None:
        result['expectation'] = evaluate_expectation(expected, conditions, pixels)
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    output.mkdir(mode=0o700, parents=True)
    for name, frame in [('left', first), ('right', second),
                        ('difference', bytes(255 if a != b else 0 for a, b in zip(first, second)))]:
        (output / (name + '.png')).write_bytes(frame_png(frame))
    if result['preview']['available']:
        for name, frame in (('left', first), ('right', second)):
            (output / (name + '-preview.png')).write_bytes(frame_png(bytes(value * 255 // peak for value in frame)))
    (output / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    images = ''
    for name in ('left', 'right', 'difference'):
        preview = result['preview']['available'] and name != 'difference'
        image_name = name + ('-preview.png' if preview else '.png')
        label = name + (f' · shared contrast preview (pair peak {peak}) · <a href="' + name + '.png">raw</a>' if preview else '')
        images += '<figure><img src="' + image_name + '" alt="' + name + '"><figcaption>' + label + '</figcaption></figure>'
    warning = 'Recorded conditions and stimulus match' if conditions else 'Conditions differ; causal comparison is inconclusive'
    (output / 'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>First frame comparison</title><style>*{box-sizing:border-box}body{background:#101113;color:#eee;font:16px system-ui;padding:24px}'
        '.frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:16px}'
        'figure{margin:0;min-width:0}img{max-width:100%;image-rendering:pixelated}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'
        '<h1>First detailed frame comparison</h1><p>'+html.escape(warning)+'</p><div class="frames">'+images+'</div><pre>'+html.escape(json.dumps(result,indent=2))+'</pre></html>')
    return output / 'index.html'
