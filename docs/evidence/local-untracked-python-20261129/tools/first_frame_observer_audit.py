"""Compare retained virtual runs with and without first-frame instrumentation."""
import argparse
import hashlib
import json
from pathlib import Path

from generic_first_frame import compose


def compare(off_path, on_path):
    off, on = Path(off_path), Path(on_path)
    reports = [json.loads((path / 'report.json').read_text()) for path in (off, on)]
    inputs = [item['input'] for item in reports]
    observations = [item['observation'] for item in reports]
    keys = ('sha256', 'boot', 'board', 'rtc_profile', 'controller_profile', 'controller_version_limit',
            'experimental_shared_iom', 'experimental_stock24_cold_boot', 'device_touch_screen',
            'device_touch_sha256', 'entry', 'entry_observer', 'virtual_seconds', 'wall_seconds', 'renode_image')
    required = ('sha256', 'board', 'rtc_profile', 'controller_profile', 'device_touch_sha256',
                'entry', 'entry_observer', 'virtual_seconds', 'wall_seconds', 'renode_image')
    matching = (all(inputs[0].get(key) is not None and inputs[1].get(key) is not None for key in required)
                and all(inputs[0].get(key) == inputs[1].get(key) for key in keys))
    for path, info in zip((off, on), inputs):
        for name, expected in [('strict.cs', info['model_sha256']['strict.cs']), ('board.repl', info['model_sha256']['board.repl']),
                               ('run.py', info['runtime_sha256'])]:
            if hashlib.sha256((path / name).read_bytes()).hexdigest() != expected:
                raise ValueError('Retained model or runtime hash mismatch: ' + name)
    old_model, new_model = (path.joinpath('strict.cs').read_text() for path in (off, on))
    old_runtime, new_runtime = (path.joinpath('run.py').read_text() for path in (off, on))
    start = "if options.get('device_touch_screen', False):\n    from System.IO import File\n    result['display']['initial_packing_batch_counts']"
    end = "if result['display']['has_detail']:\n"
    if new_runtime.count(start) != 1 or new_runtime.count(end) != 1:
        raise ValueError('Unrecognized first-frame runtime instrumentation')
    left, right = new_runtime.index(start), new_runtime.index(end)
    if right <= left:
        raise ValueError('Invalid first-frame runtime instrumentation order')
    model_only = compose(old_model) == new_model
    runtime_only = new_runtime[:left] + new_runtime[right:] == old_runtime
    scenario_keys = ('accepted', 'released', 'requests', 'reply_bytes', 'reply_accepted', 'followup_requests',
                     'schedule_reply_bytes', 'schedule_reply_accepted', 'display_captures', 'display_detail')
    scenarios = [item.get('device_touch_scenario') or {} for item in observations]
    scenario_equal = all(key in scenarios[0] and key in scenarios[1] and scenarios[0][key] == scenarios[1][key] for key in scenario_keys)
    outcomes = ('stop_reason', 'pc', 'cpu_faults', 'unhandled_accesses', 'memory_policy_violations')
    outcomes_equal = all(key in observations[0] and key in observations[1] and observations[0][key] == observations[1][key] for key in outcomes)
    frame_hashes = [(observation.get('frame_capture') or {}).get('sha256') for observation in observations]
    frame_equal = all(isinstance(value, str) and len(value) == 64 for value in frame_hashes) and frame_hashes[0] == frame_hashes[1]
    return {'input_conditions_match': matching, 'model_diff_is_first_frame_only': model_only,
            'runtime_diff_is_export_only': runtime_only, 'observable_scenario_equal': scenario_equal,
            'sampled_outcome_equal': outcomes_equal, 'final_frame_hash_equal': frame_equal,
            'off_report_sha256': hashlib.sha256((off / 'report.json').read_bytes()).hexdigest(),
            'on_report_sha256': hashlib.sha256((on / 'report.json').read_bytes()).hexdigest(),
            'limitations': ['Sampled stops and outputs cannot prove instruction-identical execution or complete observer noninterference.',
                            'Virtual peripherals and host timing do not establish physical behavior.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--off', required=True, type=Path)
    parser.add_argument('--on', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.off, args.on), indent=2))


if __name__ == '__main__':
    main()
