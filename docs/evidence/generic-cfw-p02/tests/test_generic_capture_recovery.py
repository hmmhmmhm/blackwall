"""Recover retained virtual observations without changing their source capture."""
import hashlib
import json
import platform
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generic_capture_recovery import write_manifest, recover


class CaptureRecoveryTests(unittest.TestCase):
    def fixture(self, directory):
        capture = (Path(directory) / 'capture').resolve()
        capture.mkdir()
        (capture / 'exports').mkdir()
        files = {'strict.cs': b'strict', 'board.repl': b'board', 'activation.cs': b'activation',
                 'probe.resc': b'probe', 'run.py': b'runner', 'runtime.json': b'{}',
                 'main.bin': b'main', 'sram-fill.bin': b'sram', 'itcm-fill.bin': b'itcm'}
        for name, data in files.items():
            (capture / name).write_bytes(data)
        digest = lambda x: hashlib.sha256(x).hexdigest()
        info = {'sha256': digest(files['main.bin']), 'model_sha256': {'strict.cs': digest(files['strict.cs']),
                'board.repl': digest(files['board.repl'])}, 'runtime_sha256': digest(files['run.py']),
                'probe_sha256': digest(files['probe.resc']), 'entry': 'main-reset', 'entry_observer': False,
                'board': 'faceclaw38', 'renode_image': 'sha256:' + 'a'*64}
        write_manifest(info, capture, 'main.bin')
        (capture / 'renode.process.json').write_text(json.dumps({'schema': 1, 'token': 'a'*32, 'owner_pid': 999999999, 'owner_host': platform.node(), 'status': 'removed', 'directory': str(capture),
                                                                  'container': 'blackwall-m55-probe-' + 'a'*32}))
        (capture / 'exports/observation.json').write_text(json.dumps({'instructions': 4, 'stop_reason': 'virtual-limit',
                                                                    'virtual_ticks': 10, 'virtual_limit_requested': True}))
        return capture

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
            self.assertTrue((output / 'dashboard/index.html').is_file())
            self.assertEqual(before, {str(p.relative_to(capture)): hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in capture.rglob('*') if p.is_file()})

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
