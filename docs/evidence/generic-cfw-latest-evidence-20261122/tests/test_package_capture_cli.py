import contextlib
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import extract_evenota_main
import generic_capture_cleanup
import generic_capture_recovery
import generic_main_probe
import json
import os


class PackageCaptureCliTests(unittest.TestCase):
    def test_unknown_package_start_failure_retains_package_identity(self):
        import hashlib
        import struct
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='unknown_package_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            extracted = []
            raw = struct.pack('<II', 0x2007fb00, 0x438009) + b'\x00\xbf'
            def extract(package, destination, component='main'):
                extracted.append(Path(destination))
                data = raw if component == 'main' else b'boot'
                Path(destination).write_bytes(data)
                return {'package_sha256': 'a'*64, 'component_sha256': 'b'*64,
                        'raw_sha256': hashlib.sha256(data).hexdigest()}
            argv = ['blackwall', 'probe-main', '--package', str(root/'package'), '--package-boot', '--output', str(root/'capture')]
            with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract):
                with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(), 2)
            report = json.loads((root/'capture/report.json').read_text())
            self.assertEqual(report['package']['package_sha256'], 'a'*64)
            self.assertEqual(report['package']['boot_raw_sha256'], hashlib.sha256(b'boot').hexdigest())
            self.assertEqual(report['input']['sha256'], hashlib.sha256(raw).hexdigest())
            self.assertTrue(all(not p.exists() for p in extracted))

    def test_metadata_write_failure_preserves_existing_report(self):
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='package_report_integrity_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def extract(package, destination, component='main'):
                Path(destination).write_bytes(b'main')
                return {'package_sha256': 'a'*64, 'component_sha256': 'b'*64, 'raw_sha256': 'c'*64}
            def runner(main_image, output, *args, **kwargs):
                output = Path(output).resolve(); output.mkdir(); kwargs['on_output_created'](output)
                (output/'report.json').write_text(json.dumps({'marker': 'original'}))
                raise RuntimeError('original execution failure')
            argv = ['blackwall', 'probe-main', '--package', str(root/'package'), '--output', str(root/'capture')]
            with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract), \
                    patch.object(generic_main_probe, 'run', side_effect=runner), patch.object(os, 'replace', side_effect=OSError('write failed')), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(), 2)
            self.assertEqual(json.loads((root/'capture/report.json').read_text()), {'marker': 'original'})

    def test_package_metadata_failure_does_not_mask_execution_error(self):
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='package_primary_error_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def extract(package, destination, component='main'):
                Path(destination).write_bytes(b'main')
                return {'package_sha256': 'a'*64, 'component_sha256': 'b'*64, 'raw_sha256': 'c'*64}
            def runner(main_image, output, *args, **kwargs):
                output = Path(output).resolve()
                output.mkdir()
                kwargs['on_output_created'](output)
                (output/'report.json').write_text('{invalid json')
                raise RuntimeError('original execution failure')
            stderr = io.StringIO()
            argv = ['blackwall', 'probe-main', '--package', str(root/'package'), '--output', str(root/'capture')]
            with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract), \
                    patch.object(generic_main_probe, 'run', side_effect=runner), contextlib.redirect_stderr(stderr):
                self.assertEqual(main(), 2)
            self.assertIn('Blackwall: original execution failure', stderr.getvalue())
            self.assertIn('package metadata', stderr.getvalue().lower())

    def test_package_metadata_failure_after_success_is_an_error(self):
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='package_metadata_error_test')['main']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def extract(package, destination, component='main'):
                Path(destination).write_bytes(b'main')
                return {'package_sha256': 'a'*64, 'component_sha256': 'b'*64, 'raw_sha256': 'c'*64}
            def runner(main_image, output, *args, **kwargs):
                output = Path(output).resolve()
                output.mkdir()
                kwargs['on_output_created'](output)
                (output/'report.json').write_text('{invalid json')
                return output/'index.html'
            stderr = io.StringIO()
            argv = ['blackwall', 'probe-main', '--package', str(root/'package'), '--output', str(root/'capture')]
            with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract), \
                    patch.object(generic_main_probe, 'run', side_effect=runner), contextlib.redirect_stderr(stderr):
                self.assertEqual(main(), 2)
            self.assertIn('Expecting property name', stderr.getvalue())

    def test_package_components_live_only_during_cleanup_or_recovery(self):
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='package_capture_cli_test')['main']
        for command in ('clean-capture', 'recover-main'):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                extracted = []
                def extract(package, destination, component='main'):
                    destination = Path(destination)
                    destination.write_bytes(component.encode())
                    extracted.append(destination)
                    return {'package_sha256': 'a' * 64}
                def action(capture, *args, **kwargs):
                    if command == 'clean-capture':
                        main_image, boot_image = args
                    else:
                        main_image, boot_image = kwargs['main_image'], kwargs['boot_image']
                    self.assertEqual(Path(main_image).read_bytes(), b'main')
                    self.assertEqual(Path(boot_image).read_bytes(), b'boot')
                    return {'classification': 'execution-observed'}
                argv = ['blackwall', command, '--capture', str(root/'capture'), '--package', str(root/'package'), '--package-boot']
                if command == 'recover-main':
                    argv += ['--output', str(root/'report')]
                target = generic_capture_cleanup if command == 'clean-capture' else generic_capture_recovery
                name = 'clean' if command == 'clean-capture' else 'recover'
                with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract), \
                        patch.object(target, name, side_effect=action), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(), 0)
                self.assertEqual(len(extracted), 2)
                self.assertTrue(all(not p.exists() for p in extracted))

    def test_package_changed_between_components_never_calls_cleanup(self):
        main = runpy.run_path(str(ROOT / 'blackwall'), run_name='package_capture_race_test')['main']
        def extract(package, destination, component='main'):
            Path(destination).write_bytes(b'data')
            return {'package_sha256': ('a' if component == 'main' else 'b') * 64}
        argv = ['blackwall', 'clean-capture', '--capture', '/tmp/capture', '--package', '/tmp/package', '--package-boot']
        with patch.object(sys, 'argv', argv), patch.object(extract_evenota_main, 'extract', side_effect=extract), \
                patch.object(generic_capture_cleanup, 'clean') as clean, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(), 2)
            clean.assert_not_called()


if __name__ == '__main__':
    unittest.main()
