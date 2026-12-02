"""Recover retained virtual observations without changing their source capture."""
import hashlib
import json
import platform
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generic_capture_recovery import write_manifest, recover


class CaptureRecoveryTests(unittest.TestCase):
    def fixture(self, directory, touch=False):
        capture = (Path(directory) / 'capture').resolve()
        capture.mkdir()
        (capture / 'exports').mkdir()
        files = {'strict.cs': b'strict', 'board.repl': b'board', 'activation.cs': b'activation',
                 'probe.resc': b'probe', 'run.py': b'runner', 'runtime.json': b'{}',
                 'main.bin': b'main', 'sram-fill.bin': b'sram', 'itcm-fill.bin': b'itcm'}
        if touch:
            files['device-touch.py'] = b'device-touch'
        for name, data in files.items():
            (capture / name).write_bytes(data)
        digest = lambda x: hashlib.sha256(x).hexdigest()
        info = {'sha256': digest(files['main.bin']), 'model_sha256': {'strict.cs': digest(files['strict.cs']),
                'board.repl': digest(files['board.repl'])}, 'runtime_sha256': digest(files['run.py']),
                'probe_sha256': digest(files['probe.resc']), 'entry': 'main-reset', 'entry_observer': False,
                'board': 'faceclaw38', 'renode_image': 'sha256:' + 'a'*64}
        if touch:
            info['device_touch_screen'] = True
            info['device_touch_sha256'] = digest(files['device-touch.py'])
        write_manifest(info, capture, 'main.bin')
        (capture / 'renode.process.json').write_text(json.dumps({'schema': 1, 'token': 'a'*32, 'owner_pid': 999999999, 'owner_host': platform.node(), 'status': 'removed', 'directory': str(capture),
                                                                  'container': 'blackwall-m55-probe-' + 'a'*32}))
        (capture / 'exports/observation.json').write_text(json.dumps({'instructions': 4, 'stop_reason': 'virtual-limit',
                                                                    'virtual_ticks': 10, 'virtual_limit_requested': True}))
        return capture

    def observer_fixture(self, directory, prefixes=1):
        from generic_main_probe import MAIN_BASE

        capture = self.fixture(directory)
        manifest_path = capture / 'capture-input.json'
        manifest = json.loads(manifest_path.read_text())
        prefix = bytes(range(32))
        payload = struct.pack('<IIH', 0x20001000, MAIN_BASE + 9, 0xbf00) + prefix * prefixes + bytes(32)
        pc = MAIN_BASE + 10
        signature = hashlib.sha256(prefix).hexdigest()
        runtime = json.dumps({'imu_feature_observer_pc': pc}).encode()
        strict = (capture / 'strict.cs').read_bytes()
        (capture / 'main.bin').write_bytes(payload)
        (capture / 'runtime.json').write_bytes(runtime)
        manifest['files']['main.bin'] = hashlib.sha256(payload).hexdigest()
        manifest['files']['runtime.json'] = hashlib.sha256(runtime).hexdigest()
        manifest['input'].update(board='shared-experimental', sha256=manifest['files']['main.bin'])
        manifest['input']['imu_feature_observer'] = {
            'candidate_pc': pc, 'signature_sha256': signature,
            'observer_size': len(strict), 'observer_sha256': hashlib.sha256(strict).hexdigest(),
        }
        manifest_path.write_text(json.dumps(manifest))
        return capture, manifest, payload, signature

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_binds_observer_pc_to_unique_retained_prefix(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture, manifest, _, signature = self.observer_fixture(root)
            with patch('imu_loader_preflight.KNOWN_PREFIX_SHA256', signature):
                result = recover(capture, root / 'valid')
                self.assertEqual(result['classification'], 'execution-observed')
                observer = manifest['input']['imu_feature_observer']
                observer['candidate_pc'] += 2
                runtime = json.dumps({'imu_feature_observer_pc': observer['candidate_pc']}).encode()
                (capture / 'runtime.json').write_bytes(runtime)
                manifest['files']['runtime.json'] = hashlib.sha256(runtime).hexdigest()
                (capture / 'capture-input.json').write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, 'IMU observer anchor'):
                    recover(capture, root / 'wrong-pc')
                self.assertFalse((root / 'wrong-pc').exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_rejects_missing_ambiguous_or_unreviewed_observer_prefix(self, _absent):
        for prefixes, reviewed in ((0, True), (2, True), (1, False)):
            with self.subTest(prefixes=prefixes, reviewed=reviewed), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                capture, _, _, signature = self.observer_fixture(root, prefixes)
                with patch('imu_loader_preflight.KNOWN_PREFIX_SHA256', signature if reviewed else '0' * 64):
                    with self.assertRaisesRegex(ValueError, 'IMU observer anchor'):
                        recover(capture, root / 'invalid')
                self.assertFalse((root / 'invalid').exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_checks_observer_prefix_in_cleaned_main_payload_at_original_offset(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture, manifest, payload, signature = self.observer_fixture(root)
            header = bytes(range(32)) + b'package-header'
            original = root / 'original-main.bin'
            original.write_bytes(header + payload)
            manifest['input'].update(offset=len(header), source_sha256=hashlib.sha256(header + payload).hexdigest())
            (capture / 'capture-input.json').write_text(json.dumps(manifest))
            (capture / 'main.bin').unlink()
            events = [{'event': 'removed', 'name': 'main.bin', 'sha256': manifest['files']['main.bin']},
                      {'event': 'finished'}]
            (capture / 'generated-input-cleanup.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
            with patch('imu_loader_preflight.KNOWN_PREFIX_SHA256', signature):
                result = recover(capture, root / 'recovered', main_image=original)
                report = json.loads(Path(result['report']).read_text())
                self.assertEqual(report['recovery']['verified_cleaned_inputs'], ['main.bin'])
                original.write_bytes(b'P' + header[1:] + payload)
                with self.assertRaisesRegex(ValueError, 'source hash'):
                    recover(capture, root / 'changed-header', main_image=original)
                self.assertFalse((root / 'changed-header').exists())
            self.assertFalse((capture / 'main.bin').exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_current_capture_recovery_rejects_missing_cpu_faults(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            path = capture / 'capture-input.json'
            manifest = json.loads(path.read_text())
            manifest['input']['cpu_faults_required'] = True
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'cpu_faults'):
                recover(capture, Path(directory) / 'recovered')

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_rejects_altered_imu_export_when_prior_digest_exists(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture = self.fixture(root)
            payload = bytes(range(250)) + bytes(range(125))
            exported = capture / 'exports/imu-feature-observed.bin'
            exported.write_bytes(payload)
            original = {'observation': {'imu_feature_capture': {'status': 'captured', 'size': 375,
                        'sha256': hashlib.sha256(payload).hexdigest()}}}
            (capture / 'report.json').write_text(json.dumps(original))
            result = recover(capture, root / 'valid')
            restored = json.loads(Path(result['report']).read_text())
            self.assertEqual(restored['recovery']['imu_capture_digest_reference'], 'original-report')
            exported.write_bytes(bytes(375))
            with self.assertRaisesRegex(ValueError, 'IMU capture.*digest'):
                recover(capture, root / 'tampered')
            self.assertFalse((root / 'tampered').exists())
            exported.unlink()
            with self.assertRaisesRegex(ValueError, 'IMU capture'):
                recover(capture, root / 'missing')
            self.assertFalse((root / 'missing').exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_bootstrap_recovery_requires_base_digest_without_original_report(self, _absent):
        from shared_board import IMU_BOOTSTRAP_FEATURE, assemble

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture, manifest, _, signature = self.observer_fixture(root)
            _, board = assemble((ROOT / 'models/stock24/strict.cs').read_bytes(),
                                (ROOT / 'models/stock24/board.repl').read_bytes(), imu_bootstrap=True)
            (capture / 'board.repl').write_bytes(board)
            board_hash = hashlib.sha256(board).hexdigest()
            manifest['files']['board.repl'] = board_hash
            manifest['input']['model_sha256']['board.repl'] = board_hash
            manifest['input']['imu_feature_fixture'] = {
                'source': 'diagnostic-zero', 'size': 375, 'compatibility': 'unknown',
                'sha256': hashlib.sha256(IMU_BOOTSTRAP_FEATURE).hexdigest(),
            }
            (capture / 'capture-input.json').write_text(json.dumps(manifest))
            observation_path = capture / 'exports/observation.json'
            observation = json.loads(observation_path.read_text())
            observation['imu_feature_observation'] = {
                'matches': 1, 'address': 0x20000200, 'captured': True,
            }
            observation_path.write_text(json.dumps(observation))
            exported = capture / 'exports/imu-feature-observed.bin'
            payload = b'x' * 375
            with patch('imu_loader_preflight.KNOWN_PREFIX_SHA256', signature), patch(
                    'imu_base_template.BASE_FIXTURE_SHA256', hashlib.sha256(payload).hexdigest()):
                exported.write_bytes(IMU_BOOTSTRAP_FEATURE)
                with self.assertRaisesRegex(ValueError, 'IMU bootstrap capture digest'):
                    recover(capture, root / 'tampered')
                self.assertFalse((root / 'tampered').exists())

                exported.write_bytes(payload)
                result = recover(capture, root / 'valid')
                report = json.loads(Path(result['report']).read_text())
                self.assertEqual(report['recovery']['imu_capture_digest_reference'], 'known-base-fixture')
                self.assertEqual(report['observation']['imu_feature_capture']['status'], 'captured')
                self.assertEqual((root / 'valid/exports/imu-feature-observed.bin').read_bytes(), payload)

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_rejects_fixture_metadata_that_disagrees_with_board(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            board = b'    patchFeatureHex: "' + (b'01' * 375) + b'"\n'
            (capture / 'board.repl').write_bytes(board)
            manifest_path = capture / 'capture-input.json'
            manifest = json.loads(manifest_path.read_text())
            board_hash = hashlib.sha256(board).hexdigest()
            manifest['files']['board.repl'] = board_hash
            manifest['input']['model_sha256']['board.repl'] = board_hash
            manifest['input']['imu_feature_fixture'] = {'source':'user-supplied', 'size':375,
                'sha256':hashlib.sha256(bytes([1])*375).hexdigest(), 'compatibility':'unknown'}
            manifest_path.write_text(json.dumps(manifest))
            result = recover(capture, Path(directory) / 'valid')
            self.assertEqual(result['classification'], 'execution-observed')
            manifest['input']['imu_feature_fixture']['sha256'] = '0' * 64
            manifest_path.write_text(json.dumps(manifest))
            output = Path(directory) / 'invalid'
            with self.assertRaisesRegex(ValueError, 'IMU fixture digest'):
                recover(capture, output)
            self.assertFalse(output.exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recover_writes_new_report_without_modifying_capture(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            before = {str(p.relative_to(capture)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in capture.rglob('*') if p.is_file()}
            output = Path(directory) / 'recovered'
            result = recover(capture, output)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(result['classification'], 'execution-observed')
            self.assertTrue(report['recovery']['reconstructed'])
            self.assertEqual(report['recovery']['imu_capture_digest_reference'], 'unavailable')
            self.assertTrue((output / 'dashboard/index.html').is_file())
            for name in ('strict.cs', 'board.repl', 'run.py', 'probe.resc'):
                self.assertEqual((output / name).read_bytes(), (capture / name).read_bytes())
            self.assertFalse((output / 'main.bin').exists())
            self.assertEqual(before, {str(p.relative_to(capture)): hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in capture.rglob('*') if p.is_file()})

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_cleaned_inputs_recover_only_with_matching_originals(self, _absent):
        import struct
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture = self.fixture(root)
            main = root/'original-main.bin'
            boot = root/'original-boot.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            boot.write_bytes(struct.pack('<IIH', 0x20001000, 0x410009, 0xbf00))
            sha = lambda data: hashlib.sha256(data).hexdigest()
            manifest_path = capture/'capture-input.json'
            manifest = json.loads(manifest_path.read_text())
            info, files = manifest['input'], manifest['files']
            info.update(sha256=sha(main.read_bytes()), source_sha256=sha(main.read_bytes()), offset=0,
                        boot={'sha256':sha(boot.read_bytes())})
            files.update({'main.bin':info['sha256'], 'boot.bin':info['boot']['sha256'],
                          'sram-fill.bin':sha(b'\xa5'*3670016), 'itcm-fill.bin':sha(b'\xa5'*262144)})
            manifest_path.write_text(json.dumps(manifest))
            for name in ('main.bin', 'sram-fill.bin', 'itcm-fill.bin'):
                (capture/name).unlink()
            removed = [{'event':'removed','name':n,'sha256':files[n]} for n in
                       ('main.bin','boot.bin','sram-fill.bin','itcm-fill.bin')]
            (capture/'generated-input-cleanup.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in removed + [{'event':'finished'}]))
            with self.assertRaisesRegex(ValueError, 'original main image'):
                recover(capture, root/'missing')
            with self.assertRaisesRegex(ValueError, 'original boot image'):
                recover(capture, root/'missing-boot', main_image=main)
            bad = root/'wrong-main.bin'
            bad.write_bytes(main.read_bytes() + b'\x00')
            with self.assertRaisesRegex(ValueError, 'source hash'):
                recover(capture, root/'wrong', main_image=bad, boot_image=boot)
            result = recover(capture, root/'recovered', main_image=main, boot_image=boot)
            recovered = json.loads(Path(result['report']).read_text())
            self.assertEqual(recovered['recovery']['verified_cleaned_inputs'],
                             ['boot.bin','itcm-fill.bin','main.bin','sram-fill.bin'])
            self.assertFalse((capture/'main.bin').exists())
            (capture/'generated-input-cleanup.jsonl').write_text('{"event":"planned"}\n')
            with self.assertRaisesRegex(ValueError, 'cleanup is incomplete'):
                recover(capture, root/'incomplete', main_image=main, boot_image=boot)
            self.assertFalse((root/'incomplete').exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_missing_touch_result_recovers_as_failure(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory, touch=True)
            output = Path(directory) / 'recovered'
            result = recover(capture, output)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(result['classification'], 'scenario-failure')
            self.assertEqual(report['observation']['device_touch_scenario']['error'], 'result unavailable')
            self.assertTrue((output / 'dashboard/index.html').is_file())
            from generic_probe_workbench import load_capture_model
            model, _ = load_capture_model(output)
            self.assertFalse(model['passed'])
            self.assertEqual(model['boundary'], 'scenario-failure')

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_does_not_hide_unspecified_execution_error(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            observation = {'instructions': 4, 'stop_reason': 'virtual-limit', 'virtual_ticks': 10,
                           'virtual_limit_requested': True, 'error': 'unexpected diagnostic failure'}
            (capture / 'exports/observation.json').write_text(json.dumps(observation))
            output = Path(directory) / 'recovered'
            result = recover(capture, output)
            self.assertEqual(result['classification'], 'execution-error')
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['observation']['error'], 'unexpected diagnostic failure')

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_cli_returns_nonzero_for_missing_touch_result(self, _absent):
        import contextlib, io, runpy
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory, touch=True)
            output = Path(directory) / 'recovered'
            args = [str(ROOT / 'blackwall'), 'recover-main', '--capture', str(capture), '--output', str(output)]
            with patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as exited:
                    runpy.run_path(str(ROOT / 'blackwall'), run_name='__main__')
            self.assertEqual(exited.exception.code, 2)
            self.assertTrue((output / 'dashboard/index.html').is_file())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_tampered_input_is_rejected_without_creating_output(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            (capture/'strict.cs').write_bytes(b'changed')
            output = Path(directory) / 'recovered'
            with self.assertRaisesRegex(ValueError, 'hash'):
                recover(capture, output)
            self.assertFalse(output.exists())

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_running_or_missing_observation_is_rejected(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            journal = capture/'renode.process.json'
            journal.write_text(json.dumps({'schema': 1, 'token': 'a'*32, 'owner_pid': 999999999, 'owner_host': platform.node(), 'status': 'prepared', 'directory': str(capture),
                                           'container': 'blackwall-m55-probe-' + 'a'*32}))
            with self.assertRaisesRegex(ValueError, 'finished'):
                recover(capture, Path(directory)/'one')
            journal.write_text(json.dumps({'schema': 1, 'token': 'a'*32, 'owner_pid': 999999999, 'owner_host': platform.node(), 'status': 'removed', 'directory': str(capture),
                                           'container': 'blackwall-m55-probe-' + 'a'*32}))
            (capture/'exports/observation.json').unlink()
            with self.assertRaisesRegex(ValueError, 'observation'):
                recover(capture, Path(directory)/'two')

    @patch('generic_capture_recovery.ensure_container_absent')
    @patch('native_process_recovery.owner_is_alive', return_value=True)
    def test_running_owner_is_rejected(self, _alive, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            with self.assertRaisesRegex(ValueError, 'owner is still running'):
                recover(capture, Path(directory) / 'recovered')

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_existing_output_is_not_overwritten(self, _absent):
        with tempfile.TemporaryDirectory() as directory:
            capture = self.fixture(directory)
            output = Path(directory) / 'existing'
            output.mkdir()
            (output / 'keep').write_text('keep')
            with self.assertRaisesRegex(ValueError, 'new independent'):
                recover(capture, output)
            self.assertEqual((output / 'keep').read_text(), 'keep')

class PrimaryErrorReportingTests(unittest.TestCase):
    @patch('generic_main_probe.render_report', return_value='report')
    def test_export_access_failure_preserves_execution_result(self, _render):
        from generic_main_probe import finish_observation, interpret_observation

        errors = (
            ('imu-feature-observed.bin', 'lstat', 'invalid-imu-capture'),
            ('imu-feature-observed.bin', 'read_bytes', 'invalid-imu-capture'),
            ('screen.bin', 'stat', 'invalid-frame'),
            ('screen.bin', 'read_bytes', 'invalid-frame'),
            ('screen-sram.bin', 'stat', 'invalid-frame'),
            ('screen-sram.bin', 'read_bytes', 'invalid-frame'),
        )
        outcomes = (
            ('cpu-lockup', {'stop_reason': 'cpu-lockup', 'lockup': True, 'pc': 0xeffffffe}),
            ('model-fault', {'stop_reason': 'machine-stopped', 'memory_policy_violations': 1}),
            ('host-timeout', {'stop_reason': 'host-timeout', 'error': 'Deadline elapsed'}),
            ('execution-error', {'stop_reason': 'virtual-limit', 'error': 'Execution failed'}),
            (None, {'stop_reason': 'virtual-limit'}),
        )
        for filename, operation, capture_status in errors:
            original = getattr(Path, operation)

            def fail_capture(path, *args, **kwargs):
                if path == inaccessible:
                    raise PermissionError('injected access failure')
                return original(path, *args, **kwargs)

            for primary_status, outcome in outcomes:
                with self.subTest(file=filename, operation=operation, outcome=primary_status):
                    with tempfile.TemporaryDirectory() as directory:
                        output = Path(directory)
                        exports = output / 'exports'
                        exports.mkdir()
                        inaccessible = exports / filename
                        frame = bytes(576 * 288)
                        (exports / 'screen.bin').write_bytes(frame)
                        (exports / 'screen-sram.bin').write_bytes(frame)
                        (exports / 'imu-feature-observed.bin').write_bytes(bytes(375))
                        observation = dict(outcome, instructions=5, display={
                            'has_detail': True, 'guest_address': 0x20000000, 'guest_snapshot': True,
                        }, imu_feature_observation={'matches': 1, 'captured': True, 'address': 0x20000000})
                        observation['frame_capture'] = {'status': 'captured', 'validation': 'guest-sram-match',
                                                        'guest_sha256': 'stale'}
                        expected = primary_status or capture_status
                        with patch.object(Path, operation, fail_capture):
                            with self.assertRaisesRegex(RuntimeError, 'ended with ' + expected) as raised:
                                finish_observation({'imu_feature_observer': True}, output, observation, 'main.bin')
                        result = json.loads((output / 'report.json').read_text())['observation']
                        self.assertEqual(interpret_observation(result), expected)
                        self.assertEqual(result.get('error'), outcome.get('error'))
                        if primary_status == 'cpu-lockup':
                            self.assertIn('observed stop PC 0xeffffffe', str(raised.exception))
                        elif primary_status == 'host-timeout':
                            self.assertIn('Deadline elapsed', str(raised.exception))
                        elif primary_status == 'execution-error':
                            self.assertIn('Execution failed', str(raised.exception))
                        if capture_status == 'invalid-imu-capture':
                            capture = result['imu_feature_capture']
                            self.assertEqual(capture['status'], 'invalid-capture')
                            self.assertNotIn('sha256', capture)
                            self.assertEqual(result['frame_capture']['validation'], 'guest-sram-match')
                            detail = capture['validation_error']
                        else:
                            capture = result.get('frame_capture', {})
                            self.assertNotIn('guest_sha256', capture)
                            self.assertNotEqual(capture.get('validation'), 'guest-sram-match')
                            self.assertEqual(result['imu_feature_capture']['status'], 'captured')
                            detail = result['frame_validation_error']
                        self.assertIn(filename, detail)
                        self.assertIn('injected access failure', detail)

    @patch('generic_main_probe.render_report', return_value='report')
    def test_cpu_stop_context_precedes_followup_touch_failure(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'cpu-lockup', 'lockup': True, 'pc': 0xeffffffe,
                           'cpu_faults': {'cfsr': 0x10001, 'hfsr': 0x40000000},
                           'device_touch_scenario': {'attempted': False, 'error': 'Startup did not reach the requested virtual limit'}}
            with self.assertRaises(RuntimeError) as error:
                finish_observation({'device_touch_screen': True}, output, observation, 'main.bin')
            message = str(error.exception)
            self.assertIn('observed stop PC 0xeffffffe', message)
            self.assertIn('CFSR 0x10001', message)
            self.assertLess(message.index('observed stop PC'), message.index('Device touch scenario'))
            self.assertEqual(json.loads((output / 'report.json').read_text())['observation']['stop_reason'], 'cpu-lockup')

    @patch('generic_main_probe.render_report', return_value='report')
    def test_cpu_stop_ignores_invalid_registers(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'cpu-lockup', 'lockup': True, 'pc': True,
                           'cpu_faults': {'cfsr': -1, 'hfsr': 0x100000000}}
            with self.assertRaises(RuntimeError) as error:
                finish_observation({}, output, observation, 'main.bin')
            self.assertNotIn('observed stop PC', str(error.exception))
            self.assertNotIn('CFSR', str(error.exception))
            self.assertNotIn('HFSR', str(error.exception))

    @patch('generic_main_probe.render_report', return_value='report')
    def test_cpu_fault_keeps_existing_error(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'machine-stopped', 'pc': 0x601a3e,
                           'cpu_faults': {'cfsr': 1, 'hfsr': 0}, 'error': 'Existing diagnostic'}
            with self.assertRaises(RuntimeError) as error:
                finish_observation({}, output, observation, 'main.bin')
            message = str(error.exception)
            self.assertIn('cpu-fault', message)
            self.assertIn('observed stop PC 0x601a3e', message)
            self.assertIn('Existing diagnostic', message)
            self.assertEqual(json.loads((output / 'report.json').read_text())['observation']['error'], 'Existing diagnostic')

    @patch('generic_main_probe.render_report', return_value='report')
    def test_runner_error_is_not_replaced_by_unavailable_touch(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'runner-error', 'error': 'Docker daemon unavailable'}
            with self.assertRaisesRegex(RuntimeError, 'Docker daemon unavailable'):
                finish_observation({'device_touch_screen': True}, output, observation, 'main.bin')
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['observation']['error'], 'Docker daemon unavailable')
            self.assertEqual(report['observation']['stop_reason'], 'runner-error')

    @patch('generic_main_probe.render_report', return_value='report')
    def test_missing_touch_result_is_still_an_error_after_execution(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'virtual-limit', 'instructions': 5}
            with self.assertRaisesRegex(RuntimeError, 'Device touch scenario: result unavailable'):
                finish_observation({'device_touch_screen': True}, output, observation, 'main.bin')
            self.assertEqual(json.loads((output / 'report.json').read_text())['observation']['error'],
                             'Device touch scenario: result unavailable')

    @patch('generic_main_probe.render_report', return_value='report')
    def test_later_frame_error_does_not_replace_primary_error(self, _render):
        from generic_main_probe import finish_observation
        for capture_exists in (True, False):
            with self.subTest(capture_exists=capture_exists), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                exports = output / 'exports'
                exports.mkdir()
                if capture_exists:
                    (exports / 'screen.bin').write_bytes(b'bad frame')
                observation = {'stop_reason': 'runner-error', 'error': 'Docker execution failed',
                               'display': {'has_detail': True}}
                with self.assertRaisesRegex(RuntimeError, 'Docker execution failed'):
                    finish_observation({}, output, observation, 'main.bin')
                result = json.loads((output / 'report.json').read_text())['observation']
                self.assertEqual(result['error'], 'Docker execution failed')
                self.assertIn('frame', result['frame_validation_error'].lower())

    @patch('generic_main_probe.render_report', return_value='report')
    def test_frame_failure_without_primary_error_remains_a_failure(self, _render):
        from generic_main_probe import finish_observation
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            (output / 'exports/screen.bin').write_bytes(b'bad frame')
            observation = {'stop_reason': 'virtual-limit', 'instructions': 5, 'display': {'has_detail': True}}
            with self.assertRaisesRegex(RuntimeError, 'Invalid captured display frame'):
                finish_observation({}, output, observation, 'main.bin')
            result = json.loads((output / 'report.json').read_text())['observation']
            self.assertIn('Invalid captured display frame', result['frame_validation_error'])

    @patch('generic_main_probe.render_report', return_value='report')
    def test_rejected_touch_is_reported_before_precise_timing(self, _render):
        from generic_main_probe import finish_observation
        required = ('attempted', 'ready', 'accepted', 'released', 'deadline_fired',
                    'reply_accepted', 'followup_timer', 'schedule_reply_accepted',
                    'cadence_registers_time_unchanged', 'display_timer', 'display_detail')
        scenario = {key: True for key in required}
        scenario['accepted'] = False
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / 'exports').mkdir()
            observation = {'stop_reason': 'virtual-limit', 'instructions': 5,
                           'device_touch_scenario': scenario}
            with self.assertRaisesRegex(RuntimeError, 'accepted'):
                finish_observation({'device_touch_screen': True, 'precise_input_start': True,
                                    'virtual_seconds': 30}, output, observation, 'main.bin')

    @patch('generic_capture_recovery.ensure_container_absent')
    def test_recovery_rejects_tampered_base_fixture_metadata(self, _absent):
        from imu_base_template import BASE_FIXTURE_SHA256
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture = CaptureRecoveryTests().fixture(root)
            path = capture / 'capture-input.json'
            manifest = json.loads(path.read_text())
            manifest['input']['imu_base_fixture'] = {'source': 'user-supplied', 'size': 375,
                                                     'sha256': BASE_FIXTURE_SHA256}
            path.write_text(json.dumps(manifest))
            recovered = recover(capture, root / 'valid')
            report = json.loads(Path(recovered['report']).read_text())
            self.assertEqual(report['input']['imu_base_fixture']['sha256'], BASE_FIXTURE_SHA256)
            original = dict(manifest['input']['imu_base_fixture'])
            for field, value in [('sha256', '0' * 64), ('size', 374), ('source', 'board-default')]:
                manifest['input']['imu_base_fixture'] = dict(original, **{field: value})
                path.write_text(json.dumps(manifest))
                output = root / ('invalid-' + field)
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'IMU base fixture metadata'):
                    recover(capture, output)
                self.assertFalse(output.exists())
