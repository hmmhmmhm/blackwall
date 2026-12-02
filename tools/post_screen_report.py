"""Validate audited post-screen frame evidence before adding it to a report."""
import hashlib
import json
from pathlib import Path
import re
import sys

from touch_frame_comparison import compare_raw_frames, select_pre_post

CHECKS = ('boot_path_and_wake_preserved', 'post_screen_exports_pinned',
    'native_post_screen_log_matches', 'ordered_frame_evidence', 'full_observation_window',
    'injection_preserved_guest_state', 'no_cpu_or_gpu_fault', 'no_observer_overflow',
    'mode_matches', 'touch_report_reloaded', 'gpio_edge_accepted', 'pulse_released',
    'original_observation_after_input', 'original_report_consumed', 'original_ui_event',
    'uart_replies_accepted')
PAIRED = ('same_model_and_assets', 'same_experiment_settings', 'same_first_screen',
    'same_input_start', 'untouched_baseline_passed', 'same_settled_frame', 'integration_viable')
CONTROL_CHECKS = CHECKS[:9] + ('no_touch_in_control', 'no_control_gpio_edges',
    'no_control_report', 'no_control_pixel_change')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_post_screen_comparison(capture, audit):
    """Recheck audit verdicts, private capture pins, frame ordering, and raw counts."""
    capture = Path(capture)
    try:
        touch = audit['touch']
        if (audit['passed'] is not True or audit['control']['passed'] is not True
                or type(audit['control']['different_pixels']) is not int or audit['control']['different_pixels'] != 0
                or not all(audit['control']['checks'].get(key) is True for key in CONTROL_CHECKS)
                or not all(value is True for value in audit['control']['checks'].values())
                or touch['passed'] is not True
                or not all(touch['checks'].get(key) is True for key in CHECKS)
                or not all(value is True for value in touch['checks'].values())
                or not all(audit['paired'].get(key) is True for key in PAIRED)):
            raise ValueError('Post-screen paired audit did not pass')
        artifact_path = capture / 'artifacts.json'
        post_path = capture / 'exports/post-screen-touch.json'
        if sha(artifact_path) != touch['artifacts_sha256'] or sha(post_path) != touch['post_screen_sha256']:
            raise ValueError('Post-screen audit pins differ')
        pins = json.loads(artifact_path.read_text())
        record = json.loads(post_path.read_text())
        if (record != touch['post_screen'] or record['mode'] != 'touch'
                or record['hardware_accessed'] is not False or record['guest_writes'] is not False
                or record['reload_accepted'] is not True or record['edge_accepted'] is not True
                or record['input_edge']['accepted'] is not True):
            raise ValueError('Post-screen input evidence differs')
        tick = record['input_edge']['before']['ticks']
        if type(tick) is not int or tick < 0:
            raise ValueError('Invalid post-screen input tick')
        history = []
        for frame in record['observed_frames']:
            name = frame['file']
            if not re.fullmatch(r'post-screen-touch-frame-\d{3}\.bin', name):
                raise ValueError('Unexpected post-screen frame path')
            path = capture / 'exports' / name
            raw = path.read_bytes()
            if len(raw) != 576 * 288 or sha(path) != pins.get('exports/' + name):
                raise ValueError('Post-screen frame pin differs')
            history.append({'ticks': frame['ticks'], 'sequence': frame['index'], 'raw': raw, 'record': frame})
        before, after = select_pre_post(history, tick)
        if not before or not after:
            raise ValueError('Strictly ordered post-screen frames are missing')
        nearest = touch['nearest_frame_comparison']
        pixels = compare_raw_frames(before['raw'], after['raw'])
        if (nearest['before'] != before['record'] or nearest['after'] != after['record']
                or nearest['different_pixels'] != pixels):
            raise ValueError('Nearest post-screen comparison differs from paired audit')
        final_path = capture / 'exports/post-screen-after.bin'
        before_path = capture / 'exports/post-screen-before.bin'
        for path in (final_path, before_path):
            if sha(path) != pins.get('exports/' + path.name):
                raise ValueError('Final post-screen frame pin differs')
        raw_before, raw_final = before_path.read_bytes(), final_path.read_bytes()
        final_pixels = compare_raw_frames(raw_before, raw_final)
        final = touch['final_frame_comparison']
        if (raw_before != before['raw'] or record['before']['ticks'] != before['ticks']
                or final['before'] != record['before'] or final['after'] != record['after']
                or final['different_pixels'] != final_pixels or record['after']['ticks'] < after['ticks']):
            raise ValueError('Final post-screen comparison differs from paired audit')
        return {'tick': tick, 'before': before, 'after': after, 'final': record['after'],
                'final_raw': raw_final, 'nearest_pixels': pixels, 'final_pixels': final_pixels,
                'control_pixels': audit['control']['different_pixels']}
    except (KeyError, TypeError, OSError, json.JSONDecodeError) as error:
        raise ValueError('Invalid post-screen paired evidence') from error


def _render_post_screen_report(capture, boot_audit, output, paired_audit):
    from blackwall_report import build, save_frame

    comparison = validate_post_screen_comparison(capture, paired_audit)
    model = build(Path(capture), Path(boot_audit), Path(output))
    if model.get('passed') is not True:
        raise ValueError('Original boot audit did not pass')
    before, after, final = comparison['before'], comparison['after'], comparison['final_raw']
    peak = max(max(before['raw']), max(after['raw']), max(final)) or 1
    def enhanced(raw):
        return bytes(value * 255 // peak for value in raw)
    def mask(left, right):
        return bytes(255 if a != b else 0 for a, b in zip(left, right))
    output = Path(output)
    for name, raw in (('touch-before', before['raw']), ('touch-after', after['raw']), ('touch-final', final)):
        save_frame(output / (name + '.png'), raw)
        save_frame(output / (name + '-enhanced.png'), enhanced(raw))
    save_frame(output / 'touch-difference.png', mask(before['raw'], after['raw']))
    save_frame(output / 'touch-final-difference.png', mask(before['raw'], final))
    model['touch_comparison'] = {
        'accepted': True, 'available': True, 'manual_fallback': False,
        'event_label': 'Post-screen virtual touch', 'tick': comparison['tick'],
        'firmware_handling_proven': True,
        'note': 'A separate post-screen virtual input was accepted and original virtual firmware handling was observed. The base boot timeline ends at the first screen; later ticks are shown here separately. The no-input control uses the same relative timing, but absolute virtual ticks may differ. This private report blocks external connections and its 3D viewer is disabled. This bounded capture does not establish physical-device behavior.',
        'before': {'ticks': before['ticks'], 'sequence': before['sequence'],
                   'image': 'touch-before.png', 'enhanced': 'touch-before-enhanced.png'},
        'after': {'ticks': after['ticks'], 'sequence': after['sequence'],
                  'image': 'touch-after.png', 'enhanced': 'touch-after-enhanced.png'},
        'different_pixels': comparison['nearest_pixels'], 'difference_image': 'touch-difference.png',
        'final': {'ticks': comparison['final']['ticks'], 'image': 'touch-final.png',
                  'enhanced': 'touch-final-enhanced.png'},
        'final_different_pixels': comparison['final_pixels'],
        'control_different_pixels': comparison['control_pixels'],
    }
    (output / 'report-data.js').write_text('window.BLACKWALL_REPORT = ' + json.dumps(model, ensure_ascii=True).replace('<', '\\u003c') + ';\n')
    index = output / 'index.html'
    html = index.read_text()
    remote = '<script type="module" src="https://cdn.jsdelivr.net/npm/@google/model-viewer@3.5.0/dist/model-viewer.min.js"></script>'
    if html.count(remote) != 1:
        raise ValueError('Expected one reviewed external viewer script')
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\' data: blob:; script-src \'self\'; connect-src \'none\'; style-src \'self\' \'unsafe-inline\'; object-src \'none\'">'
    index.write_text(html.replace(remote, csp, 1))
    return model


def render_post_screen_report(capture, boot_audit, output, paired_audit):
    """Build privately, then publish locally into a new owner-only directory."""
    import shutil
    import tempfile
    output = Path(output)
    with tempfile.TemporaryDirectory(prefix='post-screen-render-', dir=output.parent) as folder:
        staged = Path(folder) / 'report'
        model = _render_post_screen_report(capture, boot_audit, staged, paired_audit)
        output.mkdir(mode=0o700)
        try:
            for item in staged.iterdir():
                item.rename(output / item.name)
        except OSError:
            shutil.rmtree(output)
            raise
        return model


def generate(pair, baseline, output):
    import tempfile
    from probe_post_screen_touch import audit_pair, PRIVATE, ROOT
    from run_original_boot_screen import audit as audit_boot

    pair, baseline, output = (Path(p).expanduser().resolve() for p in (pair, baseline, output))
    if (not pair.is_dir() or not baseline.is_dir() or output.exists()
            or any(not p.is_relative_to(PRIVATE) or p.is_relative_to(ROOT) for p in (pair, baseline, output))):
        raise ValueError('Inputs and new output must be private Blackwall paths outside the repository')
    output.parent.mkdir(parents=True, exist_ok=True)
    paired = audit_pair(pair, baseline)
    if paired.get('passed') is not True:
        raise ValueError('Paired post-screen audit did not pass')
    with tempfile.TemporaryDirectory(prefix='post-screen-report-audit-', dir=output.parent) as folder:
        boot_audit = Path(folder) / 'audit'
        if not audit_boot(pair / 'touch', boot_audit)['passed']:
            raise ValueError('Original boot audit did not pass')
        model = render_post_screen_report(pair / 'touch', boot_audit, output, paired)
    return model


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Audit a private post-screen pair and generate a report')
    parser.add_argument('--pair', type=Path, required=True, help='Private paired experiment directory')
    parser.add_argument('--baseline', type=Path, required=True, help='Untouched private stock boot capture')
    parser.add_argument('--output', type=Path, required=True, help='New private report directory')
    args = parser.parse_args()
    try:
        model = generate(args.pair, args.baseline, args.output)
        print(json.dumps({'report': str(args.output / 'index.html'), 'passed': True,
            'nearest_pixels': model['touch_comparison']['different_pixels'],
            'final_pixels': model['touch_comparison']['final_different_pixels']}))
        return 0
    except (ValueError, OSError, KeyError) as error:
        print('Post-screen report failed: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
