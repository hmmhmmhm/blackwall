import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from first_frame_observer_audit import compare
from generic_first_frame import compose


class FirstFrameObserverAuditTests(unittest.TestCase):
    def test_matching_runs_and_changed_or_missing_evidence(self):
        sha = lambda data: hashlib.sha256(data.encode()).hexdigest()
        old_model = ('                    CompleteScreenHasDetail=min!=max;CompleteScreenAddress=consumer.LastPackingSource;CompleteScreenCaptures++;\n'
                     '        public byte[] CompleteScreenFrameBytes {get;private set;}=new byte[0];\n')
        old_runtime = "before\nif result['display']['has_detail']:\n    pass\n"
        new_runtime = ("before\nif options.get('device_touch_screen', False):\n    from System.IO import File\n"
                       "    result['display']['initial_packing_batch_counts'] = []\n" + old_runtime[len('before\n'):])
        scenario = {key: 'value' for key in ('accepted', 'released', 'requests', 'reply_bytes', 'reply_accepted',
                    'followup_requests', 'schedule_reply_bytes', 'schedule_reply_accepted', 'display_captures', 'display_detail')}
        info = dict(sha256='a'*64, board='stock24', rtc_profile='default', controller_profile='default',
                    device_touch_sha256='b'*64, entry='main-reset', entry_observer=True, virtual_seconds=20,
                    wall_seconds=90, renode_image='sha256:'+'c'*64)
        observation = dict(device_touch_scenario=scenario, stop_reason='virtual-limit', pc=1, cpu_faults={},
                           unhandled_accesses=[], memory_policy_violations=0, frame_capture={'sha256':'d'*64})
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder)/'off', Path(folder)/'on']
            for path, model, runtime in zip(paths, (old_model, compose(old_model)), (old_runtime, new_runtime)):
                path.mkdir(); (path/'strict.cs').write_text(model); (path/'board.repl').write_text('board'); (path/'run.py').write_text(runtime)
                current = dict(info, model_sha256={'strict.cs':sha(model), 'board.repl':sha('board')}, runtime_sha256=sha(runtime))
                (path/'report.json').write_text(json.dumps({'input':current, 'observation':observation}))
            result = compare(*paths)
            for key in ('input_conditions_match','model_diff_is_first_frame_only','runtime_diff_is_export_only',
                        'observable_scenario_equal','sampled_outcome_equal','final_frame_hash_equal'):
                self.assertTrue(result[key], key)
            changed = json.loads((paths[1]/'report.json').read_text()); changed['observation']['frame_capture'] = {}
            (paths[1]/'report.json').write_text(json.dumps(changed))
            self.assertFalse(compare(*paths)['final_frame_hash_equal'])
            (paths[1]/'strict.cs').write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                compare(*paths)
