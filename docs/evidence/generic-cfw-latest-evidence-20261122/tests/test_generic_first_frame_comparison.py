import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import generic_first_frame_comparison as comparison


class FirstFrameComparisonTests(unittest.TestCase):
    def test_fixture_metadata_must_match_board_before_comparison(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {'strict.cs':b'strict', 'board.repl':b'    patchFeatureHex: "' + b'01'*375 + b'"\n',
                     'run.py':b'run', 'probe.resc':b'probe', 'device-touch.py':b'touch'}
            for name, data in files.items():
                (root/name).write_bytes(data)
            sha = lambda data: hashlib.sha256(data).hexdigest()
            info = {'model_sha256':{'strict.cs':sha(files['strict.cs']), 'board.repl':sha(files['board.repl'])},
                    'runtime_sha256':sha(files['run.py']), 'probe_sha256':sha(files['probe.resc']),
                    'device_touch_sha256':sha(files['device-touch.py']),
                    'imu_feature_fixture':{'source':'user-supplied','size':375,'sha256':'0'*64,
                                           'compatibility':'unknown'}}
            (root/'report.json').write_text(json.dumps({'input':info,'observation':{}}))
            with self.assertRaisesRegex(ValueError, 'IMU fixture digest'):
                comparison.load_capture(root)

    def test_explicit_nonprecise_timing_is_recorded_not_unknown(self):
        info = {'device_touch_screen': True, 'virtual_seconds': 30, 'precise_input_start': False}
        self.assertTrue(comparison.scenario_settings_recorded(info))
        del info['precise_input_start']
        self.assertFalse(comparison.scenario_settings_recorded(info))

    def test_missing_or_changed_stimulus_is_not_comparable(self):
        first = {'device_touch_scenario': {'accepted': True, 'released': True, 'requests': ['0102', '0304'],
                 'reply_bytes': 'aabb', 'reply_accepted': True, 'followup_requests': ['0304'],
                 'schedule_reply_bytes': 'ccdd', 'schedule_reply_accepted': True, 'clock_mode': 2,
                 'cadence_registers_time_unchanged': True, 'start_ticks': 1000}}
        second = {'device_touch_scenario': dict(first['device_touch_scenario'])}
        self.assertTrue(comparison.same_stimulus(first, second))
        del second['device_touch_scenario']['reply_bytes']
        self.assertFalse(comparison.same_stimulus(first, second))
        second['device_touch_scenario']['reply_bytes'] = 'different'
        self.assertFalse(comparison.same_stimulus(first, second))

    def test_equal_but_invalid_stimuli_are_not_comparable(self):
        valid = {'accepted': True, 'released': True, 'reply_bytes': 'aabb', 'reply_accepted': True,
                 'schedule_reply_bytes': 'ccdd', 'schedule_reply_accepted': True,
                 'clock_mode': 2, 'cadence_registers_time_unchanged': True, 'start_ticks': 1000,
                 'requests': ['0102', '0304'], 'followup_requests': ['0506']}
        for field, value in [('accepted', False), ('released', None), ('clock_mode', True),
                             ('clock_mode', 0), ('reply_bytes', 'not-hex'), ('reply_bytes', ''),
                             ('schedule_reply_bytes', 'f'), ('reply_accepted', 'yes'),
                             ('requests', None), ('requests', ['0102']), ('followup_requests', []),
                             ('followup_requests', ['xyz'])]:
            bad = dict(valid, **{field: value})
            with self.subTest(field=field, value=value):
                self.assertFalse(comparison.same_stimulus({'device_touch_scenario': bad}, {'device_touch_scenario': bad}))
        self.assertFalse(comparison.same_stimulus({'device_touch_scenario': []}, {'device_touch_scenario': []}))

    def test_guest_uart_changes_are_reported_without_changing_stimulus(self):
        scenario = {'accepted': True, 'released': True, 'requests': ['0102', '0506'], 'reply_bytes': 'aabb',
                    'reply_accepted': True, 'followup_requests': ['0304'], 'schedule_reply_bytes': 'ccdd',
                    'schedule_reply_accepted': True, 'clock_mode': 2,
                    'cadence_registers_time_unchanged': True, 'start_ticks': 1000}
        info = {'sha256': 'a' * 64, 'device_touch_screen': True, 'virtual_seconds': 30, 'precise_input_start': True}
        first = {'input': info, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}}, 'device_touch_scenario': scenario}}
        second = {'input': dict(info, sha256='b' * 64), 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}},
                  'device_touch_scenario': dict(scenario, requests=['0103', '0506'])}}
        self.assertTrue(comparison.same_stimulus(first['observation'], second['observation']))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'comparison'; frame = bytes(576 * 288)
            with patch.object(comparison, 'load_capture', side_effect=[(first, frame), (second, frame)]), \
                 patch.object(comparison, 'compare_reports', return_value={'same_model': True}):
                comparison.compare('left', 'right', out)
            result = json.loads((out / 'comparison.json').read_text())
            self.assertTrue(result['conditions_match'])
            self.assertFalse(result['guest_uart_requests']['initial']['equal'])
            self.assertEqual(result['guest_uart_requests']['initial']['left'], ['0102', '0506'])
            self.assertEqual(result['guest_uart_requests']['initial']['right'], ['0103', '0506'])
            self.assertTrue(result['guest_uart_requests']['followup']['equal'])

    def test_different_or_missing_input_time_is_not_comparable(self):
        first = {'device_touch_scenario': {'accepted': True, 'released': True, 'requests': ['0102', '0304'],
                 'reply_bytes': 'aabb', 'reply_accepted': True, 'followup_requests': ['0304'],
                 'schedule_reply_bytes': 'ccdd', 'schedule_reply_accepted': True, 'clock_mode': 2,
                 'cadence_registers_time_unchanged': True, 'start_ticks': 1000}}
        second = {'device_touch_scenario': dict(first['device_touch_scenario'])}
        second['device_touch_scenario']['start_ticks'] = 1001
        self.assertFalse(comparison.same_stimulus(first, second))
        del second['device_touch_scenario']['start_ticks']
        self.assertFalse(comparison.same_stimulus(first, second))

    def test_preview_uses_common_scale_and_preserves_raw_images(self):
        from frame_a8 import frame_png
        first = bytes([2]) + bytes(576 * 288 - 1)
        second = bytes([4]) + bytes(576 * 288 - 1)
        report = {'input': {'sha256': 'a'*64}, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}}}}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'comparison'
            with patch.object(comparison, 'load_capture', side_effect=[(report, first), (report, second)]), \
                 patch.object(comparison, 'compare_reports', return_value={'same_model': False}):
                comparison.compare('left', 'right', out)
            result = json.loads((out / 'comparison.json').read_text())
            self.assertEqual(result['preview']['shared_peak'], 4)
            self.assertEqual(result['pixels']['different_pixels'], 1)
            self.assertEqual((out / 'left.png').read_bytes(), frame_png(first))
            self.assertEqual((out / 'right.png').read_bytes(), frame_png(second))
            self.assertEqual((out / 'left-preview.png').read_bytes(), frame_png(bytes([127]) + first[1:]))
            self.assertEqual((out / 'right-preview.png').read_bytes(), frame_png(bytes([255]) + second[1:]))
            self.assertIn('shared contrast', (out / 'index.html').read_text().lower())

    def test_mismatched_conditions_cannot_pass_expected_difference(self):
        frame_a = bytes(576 * 288)
        frame_b = bytes([1]) + frame_a[1:]
        report = {'input': {'sha256': 'a'*64}, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}}}}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'comparison'
            with patch.object(comparison, 'load_capture', side_effect=[(report, frame_a), (report, frame_b)]), \
                 patch.object(comparison, 'compare_reports', return_value={'same_model': False}):
                comparison.compare('left', 'right', out, 'different')
            result = json.loads((out/'comparison.json').read_text())
            self.assertEqual(result['pixels']['different_pixels'], 1)
            self.assertEqual(result['expectation']['status'], 'incomparable')
            self.assertTrue((out/'difference.png').is_file())

    def test_different_stimulus_time_makes_expectation_incomparable(self):
        frame = bytes(576 * 288)
        fields = ('accepted', 'released', 'requests', 'reply_bytes', 'reply_accepted', 'followup_requests',
                  'schedule_reply_bytes', 'schedule_reply_accepted', 'clock_mode', 'cadence_registers_time_unchanged')
        scenario = {key: key for key in fields}
        scenario['start_ticks'] = 1000
        left = {'input': {'sha256': 'a'*64}, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}},
                                                                 'device_touch_scenario': scenario}}
        right = {'input': {'sha256': 'b'*64}, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}},
                                                                  'device_touch_scenario': dict(scenario, start_ticks=1001)}}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'comparison'
            with patch.object(comparison, 'load_capture', side_effect=[(left, frame), (right, frame)]), \
                 patch.object(comparison, 'compare_reports', return_value={'same_model': True}):
                comparison.compare('left', 'right', out, 'equal')
            result = json.loads((out / 'comparison.json').read_text())
            self.assertEqual(result['expectation']['status'], 'incomparable')
            self.assertEqual(result['stimulus_start_ticks'], {'left': 1000, 'right': 1001})

    def test_missing_scenario_settings_cannot_pass_expected_difference(self):
        frame = bytes(576 * 288)
        info = {'sha256': 'a'*64, 'device_touch_screen': True, 'virtual_seconds': 30,
                'precise_input_start': True}
        for missing in ('device_touch_screen', 'virtual_seconds', 'precise_input_start'):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as folder:
                incomplete = dict(info)
                del incomplete[missing]
                report = {'input': incomplete, 'observation': {'first_frame_capture': {'FirstDetailed': {'index': 1}}}}
                out = Path(folder) / 'comparison'
                with patch.object(comparison, 'load_capture', side_effect=[(report, frame), (report, bytes([1]) + frame[1:])]), \
                     patch.object(comparison, 'compare_reports', return_value={'same_model': True}), \
                     patch.object(comparison, 'same_stimulus', return_value=True):
                    comparison.compare('left', 'right', out, 'different')
                result = json.loads((out / 'comparison.json').read_text())
                self.assertEqual(result['expectation']['status'], 'incomparable')
