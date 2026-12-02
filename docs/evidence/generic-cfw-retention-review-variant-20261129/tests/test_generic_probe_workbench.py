import hashlib
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import generic_probe_workbench as workbench


class GenericWorkbenchTests(unittest.TestCase):
    def fixture(self):
        info = {'sha256': 'a' * 64, 'entry': 'main-reset', 'entry_observer': True,
                'entry_observer_scope': 'main-reset', 'reset': 0x601a3f, 'stack': 0x2007fb00,
                'load_address': 0x438000, 'board': 'faceclaw38'}
        observation = {'instructions': 100, 'virtual_ticks': 5000, 'stop_reason': 'virtual-limit',
                       'virtual_limit_requested': True, 'cpu_faults': {'cfsr': 0, 'hfsr': 0},
                       'entry_observation': {'main_reset_hits': 1, 'dropped_events': 0,
                                             'context': {'pc': 0x601a3e, 'sp': 0x2007fb00, 'vector_table': 0x438000}},
                       'samples': [{'virtual_ticks': 2000, 'pc': 0x601a40, 'instructions': 20}]}
        return info, observation

    def test_observation_is_not_a_boot_success_claim(self):
        info, obs = self.fixture()
        model = workbench.build_model(info, obs)
        self.assertEqual(model['status_label'], 'Execution observed · boot unverified')
        self.assertEqual(model['points'][0]['name'], 'main-reset')
        self.assertEqual(model['timed'][0]['time_us'], 2)
        self.assertFalse(model['screen'])

    def test_reference_comparison_is_available_in_firmware_identity(self):
        info, obs = self.fixture()
        info['board_anchor_audit'] = {'counts': {'same-offset': 22, 'different': 0, 'outside-candidate': 0},
                                      'image_changes': {'changed_bytes': 4, 'added_bytes': 18,
                                                        'removed_bytes': 0, 'ranges_total': 1,
                                                        'ranges_truncated': False,
                                                        'ranges': [{'kind': 'changed', 'offset': '0x8c94e',
                                                                    'address': '0x4c494e', 'length': 4}]}}
        identity = workbench.build_model(info, obs)['identity']
        self.assertIn('0x4c494e', identity['reference_comparison'])
        self.assertIn('changed_bytes', identity['reference_comparison'])

    def test_host_limit_explains_virtual_target_and_observed_duration(self):
        info, obs = self.fixture()
        info.update(wall_seconds=1, virtual_seconds=120)
        obs.update(stop_reason='host-limit', virtual_ticks=382267500)
        model = workbench.build_model(info, obs)
        self.assertFalse(model['passed'])
        self.assertEqual(model['boundary'], 'virtual-limit-not-reached')
        self.assertIn('host limit 1 s', model['failure'])
        self.assertIn('target 120000000 µs', model['failure'])
        self.assertIn('observed 382267 µs', model['failure'])
        self.assertFalse(model['screen'])

    def test_device_touch_events_are_reported_without_invented_packet_times(self):
        info, obs = self.fixture()
        info['device_touch_screen'] = True
        obs['device_touch_scenario'] = {'accepted': True, 'start_ticks': 1000,
                                        'requests': ['0102'], 'followup_requests': ['0304'],
                                        'reply_bytes': '0506', 'schedule_reply_bytes': '0708'}
        model = workbench.build_model(info, obs)
        self.assertTrue(any('GPIO27' in event['text'] for event in model['timed']))
        self.assertEqual(len(model['untimed_packets']), 4)
        self.assertTrue(all('time unavailable' in packet for packet in model['untimed_packets']))

    def test_device_touch_failure_is_not_execution_success(self):
        info, obs = self.fixture()
        obs['device_touch_scenario'] = {'error': 'Virtual touch or UART is not ready'}
        model = workbench.build_model(info, obs)
        self.assertFalse(model['execution_passed'])
        self.assertEqual(model['boundary'], 'scenario-failure')

    def test_entry_without_frame_is_not_complete(self):
        info, obs = self.fixture()
        model = workbench.build_model(info, obs)
        self.assertTrue(model['execution_passed'])
        self.assertFalse(model['passed'])
        self.assertEqual(model['boundary'], 'frame-not-observed')
        self.assertIn('frame-not-observed', model['failure'])

    def test_format_only_frame_is_not_sram_verified(self):
        info, obs = self.fixture()
        raw = bytes([1]) + bytes(576 * 288 - 1)
        obs['frame_capture'] = {'status':'captured','sha256':hashlib.sha256(raw).hexdigest(),'validation':'frame-format-only'}
        model = workbench.build_model(info, obs, raw)
        self.assertTrue(model['screen'])
        self.assertFalse(model['passed'])
        self.assertEqual(model['boundary'], 'frame-provenance-unverified')

    def test_matching_guest_memory_allows_verified_frame(self):
        info, obs = self.fixture()
        raw = bytes([1]) + bytes(576 * 288 - 1)
        obs['frame_capture'] = {'status':'captured','sha256':hashlib.sha256(raw).hexdigest(),
                                'validation':'guest-sram-match','guest_address':0x20001000,
                                'guest_sha256':hashlib.sha256(raw).hexdigest()}
        obs['display'] = {'guest_address':0x20001000,'guest_snapshot':True}
        model = workbench.build_model(info, obs, raw, raw)
        self.assertTrue(model['screen'])
        self.assertTrue(model['passed'])
        self.assertEqual(model['boundary'], 'frame-guest-sram-verified')

    def test_guest_memory_mismatch_never_becomes_verified(self):
        info, obs = self.fixture()
        raw = bytes([1]) + bytes(576 * 288 - 1)
        obs['frame_capture'] = {'status':'captured','sha256':hashlib.sha256(raw).hexdigest(),
                                'validation':'guest-sram-match','guest_address':0x20001000,
                                'guest_sha256':hashlib.sha256(raw).hexdigest()}
        obs['display'] = {'guest_address':0x20001000,'guest_snapshot':True}
        with self.assertRaises(ValueError): workbench.build_model(info, obs, raw, bytes(len(raw)))
        with self.assertRaises(ValueError): workbench.build_model(info, obs, raw, None)
        obs['frame_capture']['guest_address'] = 0x1fffffff
        with self.assertRaises(ValueError): workbench.build_model(info, obs, raw, raw)
        obs['frame_capture']['guest_address'] = 0x20002000
        with self.assertRaises(ValueError): workbench.build_model(info, obs, raw, raw)

    def test_main_reset_context_must_match_stack_and_vector_table(self):
        info, obs = self.fixture()
        model = workbench.build_model(info, obs)
        self.assertTrue(any('Reset context verified' in stage['name'] for stage in model['stages']))
        for key in ('sp', 'vector_table'):
            info, obs = self.fixture()
            obs['entry_observation']['context'][key] ^= 4
            model = workbench.build_model(info, obs)
            self.assertFalse(model['passed'])
            self.assertEqual(model['boundary'], 'main-reset-context-mismatch')
        info, obs = self.fixture()
        del obs['entry_observation']['context']['sp']
        self.assertEqual(workbench.build_model(info, obs)['boundary'], 'main-reset-context-unavailable')

    def test_boot_without_main_handoff_is_not_a_pass(self):
        info, obs = self.fixture()
        info['entry'] = 'boot-reset'
        obs['entry_observation'] = {'main_reset_hits':0,'dropped_events':0,'context':None}
        model = workbench.build_model(info, obs)
        self.assertFalse(model['passed'])
        self.assertTrue(model['execution_passed'])
        self.assertIn('main-reset-not-observed', model['failure'])
        self.assertFalse(model['screen'])

    def test_boot_stage_requires_observed_matching_boot_context(self):
        info, obs = self.fixture();info['entry']='boot-reset'
        info['boot']={'reset':0x432cb3,'stack':0x2007fb00,'load_address':0x410000}
        obs['entry_observation'].update(boot_reset_hits=1,boot_first=1,main_first=2,
            boot_context={'pc':0x432cb2,'sp':0x2007fb00,'vector_table':0x410000})
        model=workbench.build_model(info,obs)
        self.assertTrue(any(p['name']=='boot-reset' for p in model['points']))
        obs['entry_observation']['boot_context']['pc'] ^= 2
        model=workbench.build_model(info,obs)
        self.assertFalse(any(p['name']=='boot-reset' for p in model['points']))
        self.assertIn('boot-reset-context-mismatch',model['failure'])

    def test_unavailable_entry_observation_is_not_a_pass(self):
        info, obs = self.fixture()
        obs.pop('entry_observation')
        model = workbench.build_model(info, obs)
        self.assertFalse(model['passed'])
        self.assertIn('main-reset-unavailable', model['failure'])

    def test_explicit_image_is_labeled_unreviewed(self):
        info, obs = self.fixture()
        info['renode_image_source']='explicit-unreviewed'
        info['renode_image_platform']={'os':'linux','architecture':'amd64'}
        model=workbench.build_model(info,obs)
        self.assertTrue(any('unreviewed' in text.lower() for text in model['limitations']))
        self.assertEqual(model['identity']['renode_image_platform']['architecture'],'amd64')

    def test_cpu_fault_does_not_claim_success(self):
        info, obs = self.fixture()
        obs['cpu_faults']['cfsr'] = 1
        model = workbench.build_model(info, obs)
        self.assertFalse(model['passed'])
        self.assertIn('cpu-fault', model['failure'])

    def test_cpu_lockup_reports_observed_registers_without_identifying_fault_instruction(self):
        info, obs = self.fixture()
        obs.update(stop_reason='cpu-lockup', lockup=True, pc=0xeffffffe,
                   cpu_faults={'cfsr': 0x10001, 'hfsr': 0x40000000})
        model = workbench.build_model(info, obs)
        self.assertFalse(model['passed'])
        self.assertIn('cpu-lockup', model['failure'])
        self.assertIn('observed stop PC 0xeffffffe', model['failure'])
        self.assertIn('CFSR 0x10001', model['failure'])
        self.assertIn('HFSR 0x40000000', model['failure'])
        self.assertNotIn('faulting instruction', model['failure'])

    def test_cpu_fault_ignores_invalid_register_values(self):
        info, obs = self.fixture()
        obs.update(pc=-1, cpu_faults={'cfsr': 1, 'hfsr': 'not a register'})
        failure = workbench.build_model(info, obs)['failure']
        self.assertIn('CFSR 0x1', failure)
        self.assertNotIn('HFSR', failure)
        self.assertNotIn('stop PC', failure)

    def test_model_fault_reports_guard_address_and_observed_stop_pc(self):
        info, obs = self.fixture()
        obs['stop_reason'] = 'machine-stopped'
        obs['pc'] = 0x48a7a4
        obs['unhandled_accesses'] = [{'name':'guard','operation':'read','address':0x40010414,'accesses':1,'value':0}]
        model = workbench.build_model(info, obs)
        self.assertEqual(model['boundary'],'model-fault')
        self.assertIn('read 0x40010414',model['failure'])
        self.assertIn('stop PC 0x48a7a4',model['failure'])
        self.assertFalse(model['passed'])

    def test_model_fault_names_recorder_without_claiming_peripheral(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', pc=0x4e92dc,
                   unhandled_accesses=[{'name': 'guard_iom7_tail', 'operation': 'read',
                                        'address': 0x400602b0}])
        model = workbench.build_model(info, obs)
        failure = model['failure']
        self.assertIn('read 0x400602b0', failure)
        self.assertIn('recorder guard_iom7_tail', failure)
        self.assertNotIn('device guard_iom7_tail', failure)
        self.assertTrue(any(stage.get('stopped') and stage['name'] == failure for stage in model['stages']))

    def test_model_fault_shows_non_read_write_reason_and_address(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', pc=0x582620,
                   unhandled_accesses=[{'name': 'iom6', 'operation': 'spi-peer-word-mismatch',
                                        'address': 0x4005610c}])
        failure = workbench.build_model(info, obs)['failure']
        self.assertIn('spi-peer-word-mismatch 0x4005610c', failure)
        self.assertIn('recorder iom6', failure)

    def test_model_fault_keeps_later_frame_error_as_additional_evidence(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', pc=0x42e572,
                   unhandled_accesses=[{'operation':'read', 'address':0x7fe000}],
                   frame_validation_error='bad frame length')
        model = workbench.build_model(info, obs)
        self.assertEqual(model['boundary'], 'model-fault')
        self.assertIn('0x7fe000', model['failure'])
        self.assertTrue(any('bad frame length' in item for item in model['trace_quality']))

    def test_rtc_fault_includes_device_reason_and_followup_scenario_error(self):
        info, obs = self.fixture()
        obs.update(stop_reason='virtual-limit', pc=0x4e87e8,
                   error='Device touch scenario: Display observation deadline failed',
                   device_touch_scenario={'error': 'Display observation deadline failed'},
                   unhandled_accesses=[{'name': 'rtc', 'operation': 'write',
                                        'address': 0x40004820,
                                        'error': 'counter-low-precondition'}])
        model = workbench.build_model(info, obs)
        self.assertEqual(model['boundary'], 'model-fault')
        self.assertIn('rtc', model['failure'])
        self.assertIn('counter-low-precondition', model['failure'])
        self.assertIn('write 0x40004820', model['failure'])
        self.assertIn('Display observation deadline failed', model['failure'])
        self.assertFalse(model['passed'])

    def test_iom4_fault_shows_observed_imu_state_without_claiming_cause(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', pc=0x58236c,
                   unhandled_accesses=[{'name':'iom4','operation':'peer-write','address':0x40054120}],
                   imu_diagnostic={'last_write_hex':'7c160001','feature_bytes':0})
        failure = workbench.build_model(info, obs)['failure']
        self.assertIn('observed IMU last write 7c160001', failure)
        self.assertIn('observed IMU feature bytes 0/375', failure)
        obs['imu_diagnostic'] = {'last_write_hex':'not hex','feature_bytes':999}
        self.assertNotIn('observed IMU', workbench.build_model(info, obs)['failure'])

    def test_imu_fixture_identity_is_visible_in_report(self):
        info, obs = self.fixture()
        info['imu_feature_fixture'] = {'source':'user-supplied', 'size':375, 'sha256':'a'*64,
                                       'compatibility':'unknown'}
        identity = workbench.build_model(info, obs)['identity']
        self.assertEqual(json.loads(identity['imu_feature_fixture']), info['imu_feature_fixture'])

    def test_frame_requires_matching_saved_hash(self):
        info, obs = self.fixture()
        raw = bytes([1]) + bytes(576 * 288 - 1)
        obs['frame_capture'] = {'status': 'captured', 'sha256': hashlib.sha256(raw).hexdigest()}
        model = workbench.build_model(info, obs, raw)
        self.assertTrue(model['screen'])
        self.assertTrue(any('SRAM' in x for x in model['limitations']))
        with self.assertRaises(ValueError):
            workbench.build_model(info, obs, bytes(len(raw)))

    def test_cli_renders_success_and_failure_without_masking_exit(self):
        import generic_main_probe
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_cli_test')['main']
        for failed in (False, True):
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'capture'
                info, obs = self.fixture()
                if failed:
                    obs['cpu_faults']['cfsr'] = 1
                def runner(*args):
                    output.mkdir()
                    (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                    if failed:
                        raise RuntimeError('cpu fault')
                    return output / 'index.html'
                argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output)]
                with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                    self.assertEqual(main(), 2 if failed else 0)
                raw = (output / 'dashboard/report-data.js').read_text()
                rendered = json.loads(raw.split('=', 1)[1].strip().removesuffix(';'))
                self.assertFalse(rendered['passed'])
                self.assertEqual(rendered['execution_passed'], not failed)

    def test_cli_can_require_imu_capture(self):
        import generic_main_probe
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_cli_imu_requirement_test')['main']
        for state in ('missing', 'missing-optional', 'captured', 'tampered'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'capture'
                info, obs = self.fixture()
                data = bytes(range(250)) + bytes(range(125))
                obs['imu_feature_capture'] = {'status': 'not-observed'} if state.startswith('missing') else {
                    'status': 'captured', 'size': 375, 'sha256': hashlib.sha256(data).hexdigest()}
                def runner(*args, **kwargs):
                    output.mkdir()
                    (output / 'exports').mkdir()
                    if not state.startswith('missing'):
                        (output / 'exports/imu-feature-observed.bin').write_bytes(data if state == 'captured' else bytes(375))
                    (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                    return output / 'index.html'
                argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output),
                        '--board', 'shared-experimental', '--observe-imu-feature']
                if state != 'missing-optional':
                    argv.append('--require-imu-feature')
                with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                    self.assertEqual(main(), 0 if state in ('captured', 'missing-optional') else 1)
                self.assertTrue((output / 'dashboard/index.html').is_file())

    def test_cli_can_require_observed_main_entry(self):
        import generic_main_probe
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_cli_requirement_test')['main']
        for observed in (False, True):
            with self.subTest(observed=observed), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'capture'
                info, obs = self.fixture()
                if not observed:
                    obs['entry_observation']['main_reset_hits'] = 0
                    obs['entry_observation']['context'] = None
                def runner(*args):
                    output.mkdir()
                    (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                    return output / 'index.html'
                argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output), '--require-main-entry']
                with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                    self.assertEqual(main(), 0 if observed else 1)
                self.assertTrue((output / 'dashboard/index.html').is_file())

    def test_required_boot_entry_checks_context_and_order(self):
        from generic_main_probe import main_entry_requirement
        info, obs = self.fixture()
        info.update(entry='boot-reset', boot={'reset': 0x432cb3, 'stack': 0x2007fb00, 'load_address': 0x410000})
        obs['entry_observation'].update(boot_reset_hits=1, boot_first=1, main_first=2,
                                        boot_context={'pc': 0x432cb2, 'sp': 0x2007fb00, 'vector_table': 0x410000})
        self.assertTrue(main_entry_requirement(info, obs))
        obs['entry_observation']['boot_first'] = 2
        self.assertFalse(main_entry_requirement(info, obs))
        obs['entry_observation']['boot_first'] = 1
        obs['entry_observation']['boot_context']['sp'] = 0
        self.assertFalse(main_entry_requirement(info, obs))

    def test_cli_can_require_a_guest_backed_frame(self):
        import generic_main_probe
        from frame_a8 import frame_png
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_cli_frame_requirement_test')['main']
        for captured in (False, True):
            with self.subTest(captured=captured), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'capture'
                info, obs = self.fixture()
                raw = bytes([1]) + bytes(576 * 288 - 1)
                if captured:
                    digest = hashlib.sha256(raw).hexdigest()
                    obs['frame_capture'] = {'status': 'captured', 'sha256': digest, 'validation': 'guest-sram-match',
                                            'guest_address': 0x20001000, 'guest_sha256': digest}
                    obs['display'] = {'guest_address': 0x20001000, 'guest_snapshot': True}
                def runner(*args):
                    output.mkdir()
                    if captured:
                        (output / 'exports').mkdir()
                        (output / 'exports/screen.bin').write_bytes(raw)
                        (output / 'exports/screen-sram.bin').write_bytes(raw)
                        (output / 'screen.png').write_bytes(frame_png(raw))
                    (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                    return output / 'index.html'
                argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output), '--require-frame']
                with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                    self.assertEqual(main(), 0 if captured else 1)
                self.assertTrue((output / 'dashboard/index.html').is_file())
    def test_cli_invalid_input_writes_failure_dashboard(self):
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            firmware = root / 'invalid.bin'
            firmware.write_bytes(b'bad')
            output = root / 'result'
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(firmware),
                                     '--output', str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['observation']['stop_reason'], 'pre-start-failure')
            self.assertIn('raw', report['observation']['error'].lower())
            dashboard = json.loads((output / 'dashboard/report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertFalse(dashboard['passed'])
            self.assertFalse(dashboard['screen'])
            self.assertFalse((output / 'main.bin').exists())

    def test_cli_never_writes_existing_output_after_input_error(self):
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            firmware = root / 'invalid.bin'
            firmware.write_bytes(b'bad')
            output = root / 'result'
            output.mkdir()
            (output / 'sentinel').write_text('preserve')
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(firmware),
                                     '--output', str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(sorted(x.name for x in output.iterdir()), ['sentinel'])

    def test_model_fault_explains_non_access_model_violations(self):
        info, obs = self.fixture()
        obs.update(memory_policy_violations=2,
                   system_control={'violations': 1, 'address': 0x40000010},
                   display={'rejections': 3, 'fault': 'bad-frame'},
                   unhandled_accesses=[])
        failure = workbench.build_model(info, obs)['failure']
        self.assertIn('memory policy violations 2', failure)
        self.assertIn('system control violations 1', failure)
        self.assertIn('display rejections 3', failure)
        self.assertIn('display fault bad-frame', failure)

    def test_imu_capture_is_distinguished_from_device_load(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', unhandled_accesses=[{'name': 'iom4', 'operation': 'peer-write', 'address': 0x40054120}],
                   imu_diagnostic={'loaded': False, 'feature_bytes': 0, 'dispatcher_bytes': 25, 'key_bytes': 4, 'ireg_address': 72},
                   imu_feature_capture={'status': 'captured', 'size': 375, 'matches': 1, 'compatibility': 'unknown'})
        failure = workbench.build_model(info, obs)['failure']
        self.assertIn('IMU loaded false', failure)
        self.assertIn('guest request captured 375 bytes', failure)
        self.assertIn('sensor acceptance unknown', failure)
        self.assertIn('dispatcher bytes 25', failure)
        self.assertIn('key bytes 4', failure)
        self.assertIn('IREG 0x48', failure)
        self.assertNotIn('rejected by sensor', failure)

    def test_invalid_artifact_fallback_preserves_model_failure(self):
        info, obs = self.fixture()
        obs.update(stop_reason='machine-stopped', unhandled_accesses=[{'name': 'iom4', 'operation': 'peer-write', 'address': 0x40054120}],
                   frame_capture={'status': 'captured', 'sha256': '0' * 64})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); capture = root / 'capture'; capture.mkdir()
            (capture / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
            output = root / 'dashboard'
            workbench.build_validation_failure(capture, output, 'Captured frame hash mismatch')
            model = json.loads((output / 'report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertFalse(model['passed'])
            self.assertFalse(model['screen'])
            self.assertEqual(model['boundary'], 'artifact-validation-failed')
            self.assertIn('Captured frame hash mismatch', model['failure'])
            self.assertIn('peer-write', model['failure'])

    def test_cli_failure_with_invalid_artifact_keeps_failure_dashboard(self):
        import generic_main_probe
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_corrupt_artifact_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'capture'
            info, obs = self.fixture()
            obs.update(stop_reason='machine-stopped', unhandled_accesses=[{'name': 'iom4', 'operation': 'peer-write', 'address': 0x40054120}],
                       frame_capture={'status': 'captured', 'sha256': '0' * 64})
            def runner(*args, **kwargs):
                output.mkdir(); (output / 'exports').mkdir()
                (output / 'exports/screen.bin').write_bytes(b'invalid')
                (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                raise RuntimeError('original model failure')
            argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output)]
            with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                self.assertEqual(main(), 2)
            model = json.loads((output / 'dashboard/report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertFalse(model['passed'])
            self.assertEqual(model['boundary'], 'artifact-validation-failed')
            self.assertIn('peer-write', model['failure'])

    def test_cli_success_with_corrupt_frame_is_failure_not_pass(self):
        import generic_main_probe
        cli = Path(__file__).resolve().parents[1] / 'blackwall'
        main = runpy.run_path(str(cli), run_name='blackwall_corrupt_success_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'capture'; info, obs = self.fixture()
            obs['frame_capture'] = {'status': 'captured', 'sha256': '0' * 64}
            def runner(*args, **kwargs):
                output.mkdir(); (output / 'exports').mkdir()
                (output / 'exports/screen.bin').write_bytes(b'invalid')
                (output / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
                return output / 'index.html'
            argv = ['blackwall', 'probe-main', '--main-image', 'candidate.bin', '--output', str(output)]
            with patch.object(sys, 'argv', argv), patch.object(generic_main_probe, 'run', side_effect=runner):
                self.assertEqual(main(), 2)
            model = json.loads((output / 'dashboard/report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertFalse(model['passed'])
            self.assertEqual(model['boundary'], 'artifact-validation-failed')
            self.assertNotIn('recorded execution boundary: frame-not-observed', model['failure'])

    def test_precise_timer_uses_only_valid_observed_tick(self):
        info, obs = self.fixture()
        info['precise_input_start'] = True
        obs['precise_input_timer'] = {'fired': True, 'fired_ticks': 3000}
        model = workbench.build_model(info, obs)
        events = [x for x in model['timed'] if x['text'] == '[TIMER] Precise input deadline fired']
        self.assertEqual(events, [{'time_us': 3, 'text': '[TIMER] Precise input deadline fired'}])
        for timer in ({'fired': False, 'fired_ticks': 3000}, {'fired': True, 'fired_ticks': 5001},
                      {'fired': True, 'fired_ticks': True}, {'fired': True}):
            obs['precise_input_timer'] = timer
            self.assertFalse(any(x['text'].startswith('[TIMER]') for x in workbench.build_model(info, obs)['timed']))
        info['precise_input_start'] = False
        obs['precise_input_timer'] = {'fired': True, 'fired_ticks': 3000}
        self.assertFalse(any(x['text'].startswith('[TIMER]') for x in workbench.build_model(info, obs)['timed']))

    def test_generic_report_adjusts_preview_without_changing_raw_frame(self):
        from frame_a8 import frame_png
        info, obs = self.fixture()
        raw = bytes([0, 3, 7]) + bytes(576 * 288 - 3)
        obs['frame_capture'] = {'status': 'captured', 'sha256': hashlib.sha256(raw).hexdigest()}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); capture = root / 'capture'; capture.mkdir(); (capture / 'exports').mkdir()
            (capture / 'report.json').write_text(json.dumps({'input': info, 'observation': obs}))
            (capture / 'exports/screen.bin').write_bytes(raw)
            (capture / 'screen.png').write_bytes(frame_png(raw))
            output = root / 'dashboard'; workbench.build(capture, output)
            model = json.loads((output / 'report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertTrue(model['enhanced'])
            self.assertEqual((output / 'screen.png').read_bytes(), frame_png(raw))
            adjusted = bytes([0, 3 * 255 // 7, 255]) + bytes(576 * 288 - 3)
            self.assertEqual((output / 'screen-enhanced.png').read_bytes(), frame_png(adjusted))
            self.assertEqual((capture / 'exports/screen.bin').read_bytes(), raw)

    def test_base_fixture_identity_is_visible_without_path(self):
        info, obs = self.fixture()
        info['imu_base_fixture'] = {'source': 'user-supplied', 'size': 375, 'sha256': 'a' * 64}
        identity = workbench.build_model(info, obs)['identity']
        self.assertEqual(json.loads(identity['imu_base_fixture']), info['imu_base_fixture'])


if __name__ == '__main__':
    unittest.main()


class BoardSelectionIdentityTests(unittest.TestCase):
    def test_dashboard_records_board_selection_origin(self):
        fixture = GenericWorkbenchTests().fixture()
        info, observation = fixture[0], fixture[1]
        info['board_selection'] = 'default'
        self.assertEqual(workbench.build_model(info, observation)['identity']['board_selection'], 'default')

class MissingScenarioDashboardTests(unittest.TestCase):
    def test_requested_touch_without_result_is_not_execution_success(self):
        info, observation = GenericWorkbenchTests().fixture()
        info['device_touch_screen'] = True
        model = workbench.build_model(info, observation)
        self.assertFalse(model['execution_passed'])
        self.assertEqual(model['boundary'], 'scenario-failure')
