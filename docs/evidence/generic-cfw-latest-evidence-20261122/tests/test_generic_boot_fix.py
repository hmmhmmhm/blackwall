import importlib.util
from pathlib import Path
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('generic_main_probe', ROOT / 'tools/generic_main_probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class BootFixtureTests(unittest.TestCase):
    def test_family_boot_fixture_supports_cpu_context_capture(self):
        family = (ROOT / 'models/faceclaw38/strict.cs').read_text()
        board = (ROOT / 'models/faceclaw38/board.repl').read_text()
        stock = (ROOT / 'models/stock24/strict.cs').read_text()
        strict, _ = probe.apply_boot_fixture(family, board, stock)
        self.assertTrue('public void CaptureCpuContext(string label)' in strict)
        self.assertTrue('public BlackwallCpuContextSnapshot Context' in strict)
        self.assertEqual(strict.count('public sealed class BlackwallExecutionObserver'), 1)

    def test_startup_failure_is_not_a_zero_instruction_observation(self):
        self.assertEqual(probe.interpret_observation({'error': 'observer missing', 'stop_reason': 'runner-error'}), 'runner-error')
        self.assertEqual(probe.interpret_observation({'instructions': 0}), 'no-execution-observed')

if __name__ == '__main__':
    unittest.main()

class ObserverConfigurationTests(unittest.TestCase):
    def test_invalid_reset_counts_never_establish_entry(self):
        info = {'entry':'main-reset', 'entry_observer_scope':'main-reset', 'entry_observer':True,
                'reset':0x438009, 'stack':0x20001000, 'load_address':0x438000}
        context = {'pc':0x438008, 'sp':0x20001000, 'vector_table':0x438000}
        for count in (True, False, -1, None, '1'):
            with self.subTest(count=count):
                obs = {'entry_observation':{'main_reset_hits':count, 'dropped_events':0, 'context':context}}
                self.assertEqual(probe.main_entry_status(info, obs), 'unavailable')
                self.assertFalse(probe.main_entry_requirement(info, obs))
        for dropped in (False, -1, None):
            obs = {'entry_observation':{'main_reset_hits':0, 'dropped_events':dropped}}
            self.assertEqual(probe.main_entry_status(info, obs), 'unavailable')
        boot = {'entry':'boot-reset', 'boot':{'reset':0x410009, 'stack':0x20001000, 'load_address':0x410000}}
        for count in (True, -1):
            self.assertEqual(probe.boot_entry_status(boot, {'entry_observation':{'boot_reset_hits':count}}), 'unavailable')

    def test_direct_main_preflight_enables_entry_observer(self):
        import tempfile
        from pathlib import Path
        import struct
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'main.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            info = probe.run(image, None, board='faceclaw38', preflight=True)['input']
            self.assertTrue(info['entry_observer'])
            self.assertEqual(info['entry_observer_scope'], 'main-reset')

    def test_runtime_configuration_records_observer_choice(self):
        enabled = probe.runtime_options(5, 1, 0x438011, 'boot-reset', True)
        disabled = probe.runtime_options(5, 1, 0x438011, 'boot-reset', False)
        self.assertTrue(enabled['entry_observer'])
        self.assertFalse(disabled['entry_observer'])
        self.assertEqual({k: v for k, v in enabled.items() if k != 'entry_observer'},
                         {k: v for k, v in disabled.items() if k != 'entry_observer'})

    def test_boot_reset_configuration_and_context_are_checked(self):
        options=probe.runtime_options(5,1,0x601a3f,'boot-reset',True,0x432cb3)
        self.assertEqual(options['boot_reset'],0x432cb3)
        info={'entry':'boot-reset','entry_observer':True,'boot':{'reset':0x432cb3,'stack':0x2007fb00,'load_address':0x410000}}
        obs={'entry_observation':{'boot_reset_hits':1,'boot_first':1,'dropped_events':0,
             'boot_context':{'pc':0x432cb2,'sp':0x2007fb00,'vector_table':0x410000}}}
        self.assertEqual(probe.boot_entry_status(info,obs),'observed')
        obs['entry_observation']['boot_context']['sp'] ^= 4
        self.assertEqual(probe.boot_entry_status(info,obs),'context-mismatch')
        self.assertEqual(probe.boot_entry_status(info,{}),'unavailable')

    def test_comparison_flags_different_observation_settings(self):
        info = dict(sha256='a', board='stock24', model_sha256={'strict.cs':'b'}, runtime_sha256='c', probe_sha256='d', renode_image='e', wall_seconds=5, rtc_effective='f', controller_profile='g', entry='boot-reset', entry_observer=True)
        left = {'input': info, 'observation': {'instructions': 1}}
        right = {'input': dict(info, entry_observer=False), 'observation': {'instructions': 1}}
        self.assertFalse(probe.compare_reports(left, right)['same_model'])

class RunnerFailureTests(unittest.TestCase):
    def test_current_collector_requires_both_cpu_fault_registers(self):
        import json, tempfile
        for faults in (None, {}, {'cfsr': 0}, {'hfsr': 0}):
            with self.subTest(faults=faults), tempfile.TemporaryDirectory() as folder:
                exports = Path(folder) / 'exports'
                exports.mkdir()
                observation = {'instructions': 1, 'stop_reason': 'virtual-limit'}
                if faults is not None:
                    observation['cpu_faults'] = faults
                (exports / 'observation.json').write_text(json.dumps(observation))
                result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3, require_cpu_faults=True)
                self.assertEqual(result['stop_reason'], 'observation-invalid')
                self.assertIn('cpu_faults', result['error'])

    def test_guest_lockup_observation_is_preserved_and_consistent(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            exports=Path(folder)/'exports';exports.mkdir()
            path=exports/'observation.json'
            path.write_text(json.dumps({'instructions':3,'stop_reason':'cpu-lockup','lockup':True}))
            result=probe.collect_observation(lambda *a,**k:None,[],Path(folder),3)
            self.assertEqual(result['stop_reason'],'cpu-lockup')
            self.assertEqual(probe.interpret_observation(result),'cpu-lockup')
            path.write_text(json.dumps({'instructions':3,'stop_reason':'cpu-lockup','lockup':False}))
            self.assertEqual(probe.collect_observation(lambda *a,**k:None,[],Path(folder),3)['stop_reason'],'observation-invalid')
    def test_host_timeout_and_missing_observation_are_distinct(self):
        import subprocess, tempfile
        def timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired('renode', 3)
        def no_report(*args, **kwargs):
            return None
        with tempfile.TemporaryDirectory() as folder:
            timed = probe.collect_observation(timeout, [], Path(folder), 3)
            missing = probe.collect_observation(no_report, [], Path(folder), 3)
        self.assertEqual(timed['stop_reason'], 'host-timeout')
        self.assertEqual(missing['stop_reason'], 'observation-missing')
        self.assertNotIn('instructions', timed)
        self.assertNotIn('instructions', missing)
        self.assertEqual(probe.interpret_observation(missing), 'observation-missing')

    def test_malformed_observation_is_not_zero_execution(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            exports = Path(folder) / 'exports'
            exports.mkdir()
            (exports / 'observation.json').write_text('{broken')
            result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3)
        self.assertEqual(result['stop_reason'], 'observation-invalid')
        self.assertNotIn('instructions', result)

    def test_invalid_nested_observations_are_reported_as_invalid(self):
        import json, tempfile
        for key in ('display', 'system_control', 'cpu_faults'):
            for value in (None, [], 'invalid'):
                with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as folder:
                    exports = Path(folder) / 'exports'
                    exports.mkdir()
                    (exports / 'observation.json').write_text(json.dumps({
                        'instructions': 1, 'stop_reason': 'host-limit', key: value}))
                    result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3)
                    self.assertEqual(probe.interpret_observation(result), 'observation-invalid')
                    self.assertIn(key, result['error'])

class FrameFailureTests(unittest.TestCase):
    def test_invalid_frame_is_not_reported_as_execution_success(self):
        observation = {'instructions': 123, 'stop_reason': 'virtual-limit', 'frame_validation_error': 'bad length'}
        self.assertEqual(probe.interpret_observation(observation), 'invalid-frame')
        page = probe.render_report({'sha256': 'a', 'reset': 0x438011, 'size': 32}, observation, 'fixture')
        self.assertIn('invalid-frame', page)
        self.assertIn('bad length', page)

    def test_later_bad_frame_does_not_hide_recorded_runtime_failure(self):
        frame = {'instructions': 123, 'frame_validation_error': 'bad length'}
        for additional, expected in [({'stop_reason': 'pre-start-failure'}, 'pre-start-failure'),
                                     ({'unhandled_accesses': [{'address': 1}]}, 'model-fault'),
                                     ({'cpu_faults': {'cfsr': 1}}, 'cpu-fault'),
                                     ({'lockup': True}, 'cpu-lockup'),
                                     ({'device_touch_scenario': {'error': 'not ready'}}, 'scenario-failure'),
                                     ({'stop_reason': 'machine-stopped'}, 'machine-stopped')]:
            with self.subTest(expected=expected):
                self.assertEqual(probe.interpret_observation(dict(frame, **additional)), expected)

class StopClassificationTests(unittest.TestCase):
    def test_invalid_model_violation_counts_are_not_model_faults(self):
        for field in ('memory_policy_violations', 'system_control'):
            for value in ('0', True, -1, 0.5, None):
                with self.subTest(field=field, value=value):
                    observation = {'instructions': 1, 'stop_reason': 'virtual-limit',
                                   'cpu_faults': {'cfsr': 1, 'hfsr': 0}}
                    observation[field] = {'violations': value} if field == 'system_control' else value
                    self.assertEqual(probe.interpret_observation(observation), 'observation-invalid')

    def test_valid_model_violation_counts_preserve_classification(self):
        base = {'instructions': 1, 'cpu_faults': {'cfsr': 1, 'hfsr': 0}}
        self.assertEqual(probe.interpret_observation(base), 'cpu-fault')
        self.assertEqual(probe.interpret_observation({'stop_reason': 'host-timeout', 'memory_policy_violations': 'bad'}), 'host-timeout')
        for field in ('memory_policy_violations', 'system_control'):
            for value, expected in ((0, 'cpu-fault'), (1, 'model-fault')):
                observation = dict(base)
                observation[field] = {'violations': value} if field == 'system_control' else value
                self.assertEqual(probe.interpret_observation(observation), expected)

    def test_collector_rejects_invalid_model_violation_count(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            exports = Path(folder)/'exports'; exports.mkdir()
            (exports/'observation.json').write_text(json.dumps({'instructions': 1, 'stop_reason': 'virtual-limit',
                                                               'system_control': {'violations': '0'}}))
            result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3)
            self.assertEqual(result['stop_reason'], 'observation-invalid')
            self.assertIn('violations', result['error'])

    def test_malformed_display_rejection_count_is_invalid(self):
        for count in ('0', True, -1, 0.5, None):
            with self.subTest(count=count):
                observation = {'instructions': 1, 'stop_reason': 'virtual-limit',
                               'display': {'rejections': count}, 'cpu_faults': {'cfsr': 1, 'hfsr': 0}}
                self.assertEqual(probe.interpret_observation(observation), 'observation-invalid')

    def test_collector_rejects_malformed_display_rejections(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            exports = Path(folder) / 'exports'; exports.mkdir()
            (exports/'observation.json').write_text(json.dumps({'instructions': 1, 'stop_reason': 'virtual-limit',
                                                               'display': {'rejections': '0'}}))
            result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3)
            self.assertEqual(result['stop_reason'], 'observation-invalid')
            self.assertIn('rejections', result['error'])

    def test_valid_display_rejections_keep_failure_priority(self):
        base = {'instructions': 1, 'cpu_faults': {'cfsr': 1, 'hfsr': 0}}
        self.assertEqual(probe.interpret_observation(dict(base, display={'rejections': 0})), 'cpu-fault')
        self.assertEqual(probe.interpret_observation(dict(base, display={'rejections': 1})), 'model-fault')

    def test_malformed_cpu_fault_registers_are_invalid_observations(self):
        for key in ('cfsr', 'hfsr'):
            for value in (True, None, '1', -1, 0x100000000):
                with self.subTest(key=key, value=value):
                    observation = {'instructions': 1, 'stop_reason': 'virtual-limit', 'cpu_faults': {key: value}}
                    self.assertEqual(probe.interpret_observation(observation), 'observation-invalid')

    def test_collector_rejects_malformed_cpu_registers(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            exports = Path(folder) / 'exports'
            exports.mkdir()
            (exports / 'observation.json').write_text(json.dumps({'instructions': 1, 'stop_reason': 'virtual-limit', 'cpu_faults': {'cfsr': -1}}))
            result = probe.collect_observation(lambda *a, **k: None, [], Path(folder), 3)
            self.assertEqual(result['stop_reason'], 'observation-invalid')
            self.assertIn('cfsr', result['error'])

    def test_valid_cpu_fault_register_boundaries_remain_classified(self):
        self.assertEqual(probe.interpret_observation({'instructions': 1, 'cpu_faults': {'cfsr': 0, 'hfsr': 0}}), 'execution-observed')
        self.assertEqual(probe.interpret_observation({'instructions': 1, 'cpu_faults': {'cfsr': 0xffffffff, 'hfsr': 0}}), 'cpu-fault')

    def test_saved_lockup_reason_requires_lockup_signal(self):
        for signal in (None, False, 1):
            with self.subTest(signal=signal):
                observation = {'instructions': 1, 'stop_reason': 'cpu-lockup', 'lockup': signal}
                self.assertEqual(probe.interpret_observation(observation), 'observation-invalid')

    def test_zero_instructions_do_not_hide_machine_stop_or_cpu_fault(self):
        self.assertEqual(probe.interpret_observation({'instructions': 0, 'stop_reason': 'machine-stopped', 'paused': True}), 'machine-stopped')
        self.assertEqual(probe.interpret_observation({'instructions': 0, 'stop_reason': 'machine-stopped', 'cpu_faults': {'cfsr': 1}}), 'cpu-fault')
        self.assertEqual(probe.interpret_observation({'instructions': 0, 'stop_reason': 'host-limit'}), 'no-execution-observed')

    def test_explicit_lockup_is_not_confused_with_sleep_or_model_fault(self):
        self.assertEqual(probe.interpret_observation({'instructions':1,'lockup':True,'cpu_faults':{'cfsr':0,'hfsr':0}}), 'cpu-lockup')
        self.assertEqual(probe.interpret_observation({'instructions':1,'lockup':False,'stop_reason':'virtual-limit'}), 'execution-observed')
        self.assertEqual(probe.interpret_observation({'instructions':1,'lockup':True,'memory_policy_violations':1}), 'model-fault')

class PreStartFailureTests(unittest.TestCase):
    def test_pre_start_marker_takes_priority_over_missing_observation(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'exports').mkdir()
            (root / 'exports/pre-start-error.json').write_text(json.dumps({'stage': 'observer-setup', 'error': 'missing method'}))
            result = probe.collect_observation(lambda *a, **k: None, [], root, 3)
        self.assertEqual(result['stop_reason'], 'pre-start-failure')
        self.assertEqual(result['stage'], 'observer-setup')
        self.assertEqual(probe.interpret_observation(result), 'pre-start-failure')
        self.assertNotIn('instructions', result)

class IncompleteTouchScenarioTests(unittest.TestCase):
    def test_rejected_touch_without_error_field_is_not_success(self):
        observation = {'instructions': 4, 'stop_reason': 'virtual-limit',
                       'device_touch_scenario': {'attempted': True, 'ready': True, 'accepted': False}}
        self.assertEqual(probe.interpret_observation(observation), 'scenario-failure')
