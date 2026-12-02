import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from post_screen_report import validate_post_screen_comparison
import post_screen_report


class PostScreenReportTests(unittest.TestCase):
    def test_cli_exposes_paired_report_inputs(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, str(root / 'blackwall'), 'post-screen-report', '--help'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('--pair', result.stdout)
        self.assertIn('--baseline', result.stdout)

    def test_standalone_report_rejects_invalid_private_paths_without_traceback(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, str(root / 'tools/post_screen_report.py'),
            '--pair', '/missing-pair', '--baseline', '/missing-baseline', '--output', '/missing-output'],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('Post-screen report failed:', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.capture = Path(self.temp.name) / 'capture'
        self.exports = self.capture / 'exports'
        self.exports.mkdir(parents=True)
        before = bytes(576 * 288)
        after = bytearray(before); after[31] = 1
        final = bytearray(after); final[32] = 1
        self.frames = [
            {'file': 'post-screen-touch-frame-000.bin', 'ticks': 10, 'bytes': len(before), 'index': 0},
            {'file': 'post-screen-touch-frame-001.bin', 'ticks': 20, 'bytes': len(before), 'index': 1},
            {'file': 'post-screen-touch-frame-002.bin', 'ticks': 30, 'bytes': len(before), 'index': 2},
        ]
        for item, data in zip(self.frames, (before, after, final)):
            (self.exports / item['file']).write_bytes(data)
        (self.exports / 'post-screen-before.bin').write_bytes(before)
        (self.exports / 'post-screen-after.bin').write_bytes(final)
        self.record = {'mode': 'touch', 'hardware_accessed': False, 'guest_writes': False,
            'reload_accepted': True, 'edge_accepted': True,
            'input_edge': {'accepted': True, 'before': {'ticks': 15}},
            'before': {'file': 'post-screen-before.bin', 'ticks': 10, 'bytes': len(before)},
            'after': {'file': 'post-screen-after.bin', 'ticks': 30, 'bytes': len(final)},
            'observed_frames': self.frames}
        post = self.exports / 'post-screen-touch.json'
        post.write_text(json.dumps(self.record))
        pins = {f'exports/{p.name}': hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.exports.iterdir()}
        artifacts = self.capture / 'artifacts.json'
        artifacts.write_text(json.dumps(pins))
        required = ('boot_path_and_wake_preserved', 'post_screen_exports_pinned',
            'native_post_screen_log_matches', 'ordered_frame_evidence', 'full_observation_window',
            'injection_preserved_guest_state', 'no_cpu_or_gpu_fault', 'no_observer_overflow',
            'mode_matches', 'touch_report_reloaded', 'gpio_edge_accepted', 'pulse_released',
            'original_observation_after_input', 'original_report_consumed', 'original_ui_event',
            'uart_replies_accepted')
        paired = ('same_model_and_assets', 'same_experiment_settings', 'same_first_screen',
            'same_input_start', 'untouched_baseline_passed', 'same_settled_frame', 'integration_viable')
        control_checks = ('boot_path_and_wake_preserved', 'post_screen_exports_pinned',
            'native_post_screen_log_matches', 'ordered_frame_evidence', 'full_observation_window',
            'injection_preserved_guest_state', 'no_cpu_or_gpu_fault', 'no_observer_overflow',
            'mode_matches', 'no_touch_in_control', 'no_control_gpio_edges', 'no_control_report', 'no_control_pixel_change')
        self.audit = {'passed': True, 'control': {'passed': True, 'different_pixels': 0, 'checks': dict.fromkeys(control_checks, True)},
            'paired': dict.fromkeys(paired, True), 'touch': {'passed': True,
            'checks': dict.fromkeys(required, True), 'post_screen': self.record,
            'artifacts_sha256': hashlib.sha256(artifacts.read_bytes()).hexdigest(),
            'post_screen_sha256': hashlib.sha256(post.read_bytes()).hexdigest(),
            'nearest_frame_comparison': {'before': self.frames[0], 'after': self.frames[1], 'different_pixels': 1},
            'final_frame_comparison': {'before': self.record['before'], 'after': self.record['after'], 'different_pixels': 2}}}

    def test_strict_frames_and_distinct_final_difference(self):
        result = validate_post_screen_comparison(self.capture, self.audit)
        self.assertEqual(result['tick'], 15)
        self.assertEqual(result['nearest_pixels'], 1)
        self.assertEqual(result['final_pixels'], 2)
        self.assertEqual((result['before']['ticks'], result['after']['ticks']), (10, 20))

    def test_zero_changed_pixels_remain_a_valid_observation(self):
        before = (self.exports / self.frames[0]['file']).read_bytes()
        for name in (self.frames[1]['file'], self.frames[2]['file'], 'post-screen-after.bin'):
            (self.exports / name).write_bytes(before)
        artifacts = self.capture / 'artifacts.json'
        pins = {f'exports/{p.name}': hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.exports.iterdir()}
        artifacts.write_text(json.dumps(pins))
        self.audit['touch']['artifacts_sha256'] = hashlib.sha256(artifacts.read_bytes()).hexdigest()
        self.audit['touch']['nearest_frame_comparison']['different_pixels'] = 0
        self.audit['touch']['final_frame_comparison']['different_pixels'] = 0
        result = validate_post_screen_comparison(self.capture, self.audit)
        self.assertEqual((result['nearest_pixels'], result['final_pixels']), (0, 0))

    def test_rejects_stale_artifact_or_failed_control(self):
        self.audit['control']['passed'] = False
        with self.assertRaises(ValueError):
            validate_post_screen_comparison(self.capture, self.audit)
        self.audit['control']['passed'] = True
        (self.exports / self.frames[1]['file']).write_bytes(bytes(576 * 288))
        with self.assertRaises(ValueError):
            validate_post_screen_comparison(self.capture, self.audit)

    def test_rejects_misreported_nearest_pixel_count(self):
        self.audit['touch']['nearest_frame_comparison']['different_pixels'] = 0
        with self.assertRaises(ValueError):
            validate_post_screen_comparison(self.capture, self.audit)

    def test_rejects_inconsistent_passed_control(self):
        self.audit['control']['different_pixels'] = 1
        with self.assertRaises(ValueError):
            validate_post_screen_comparison(self.capture, self.audit)

    def test_rejects_control_without_no_input_evidence(self):
        del self.audit['control']['checks']['no_control_report']
        with self.assertRaises(ValueError):
            validate_post_screen_comparison(self.capture, self.audit)

    def test_report_preserves_wake_and_shows_audited_post_screen_event(self):
        boot_audit = Path(self.temp.name) / 'boot-audit'
        boot_audit.mkdir()
        (boot_audit / 'report.json').write_text(json.dumps({'schema': 2, 'scenario': 'normal',
            'boundary_kind': 'bounded-capture', 'passed': True, 'execution_passed': True,
            'observed': {'virtual_ticks': 10, 'events': []}, 'semantic_validation': {'checks': []}}))
        (self.exports / 'wire-activation.json').write_text(json.dumps({'touch': {'accepted': True,
            'before': {'ticks': 5}}}))
        output = Path(self.temp.name) / 'report'
        model = post_screen_report.render_post_screen_report(self.capture, boot_audit, output, self.audit)
        self.assertEqual(model['touch_comparison']['tick'], 15)
        self.assertEqual(model['touch_comparison']['different_pixels'], 1)
        self.assertEqual(model['touch_comparison']['final_different_pixels'], 2)
        self.assertEqual(model['touch_comparison']['control_different_pixels'], 0)
        self.assertTrue(any(row['text'] == '[INPUT] Touch accepted' for row in model['timed']))
        self.assertEqual(output.stat().st_mode & 0o777, 0o700)
        html = (output / 'index.html').read_text()
        self.assertNotIn('https://cdn.jsdelivr.net/', html)
        self.assertIn("connect-src 'none'", html)
        for name in ('touch-before.png', 'touch-after.png', 'touch-difference.png',
                     'touch-final.png', 'touch-final-difference.png'):
            self.assertTrue((output / name).is_file())
