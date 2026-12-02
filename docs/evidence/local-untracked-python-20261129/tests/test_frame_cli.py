import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import runpy

CLI = Path(__file__).resolve().parents[1] / 'blackwall'
sys.path.insert(0, str(CLI.parent / 'tools'))


class FrameCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), 'frame', *map(str, args)], capture_output=True, text=True)

    def test_help_describes_explicit_version_and_boot_image(self):
        result = self.run_cli('--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('faceclaw38', result.stdout)
        self.assertIn('--boot-image', result.stdout)
        self.assertIn('--display-wait-ms', result.stdout)

    def test_frame_preflight_checks_static_fixture_without_running_emulator(self):
        import json
        import faceclaw39_frame_experiment as exp
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        with tempfile.TemporaryDirectory() as folder:
            argv=['blackwall','frame','--variant','reference-candidate','--reference','ref.bin',
                  '--main-image','candidate.bin','--preflight']
            def prepare(*args, **kwargs):
                out=args[3];out.mkdir();(out/'experiment-manifest.json').write_text(json.dumps({'candidate_sha256':'a'*64,'model_sha256':{}}));return out
            with patch.object(sys,'argv',argv),patch.object(exp,'prepare',side_effect=prepare),patch('subprocess.run') as docker:
                self.assertEqual(main(),0)
                docker.assert_not_called()

    def test_frame_requires_output_without_preflight(self):
        result=self.run_cli('--variant','stock24','--main-image','missing')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('output',result.stderr.lower())

    def test_unknown_or_invalid_input_never_creates_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = root / 'invalid.bin'
            image.write_bytes(b'invalid')
            output = root / 'result'
            result = self.run_cli('--variant', 'faceclaw38', '--main-image', image, '--output', output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('reviewed', result.stderr.lower())
            self.assertNotIn('Traceback', result.stderr)
            self.assertFalse(output.exists())

    def test_other_variants_require_explicit_reference_and_patch(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'result'
            result = self.run_cli('--variant', 'faceclaw39', '--main-image', Path(folder) / 'missing', '--output', output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('reference', result.stderr.lower())
            self.assertFalse(output.exists())

    def test_reference_candidate_requires_reference_and_passes_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'result'
            result = self.run_cli('--variant', 'reference-candidate', '--main-image', 'candidate.bin', '--output', output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('reference', result.stderr.lower())
            self.assertFalse(output.exists())
        main = runpy.run_path(str(CLI), run_name='blackwall_cli_test')['main']
        argv = ['blackwall', 'frame', '--variant', 'reference-candidate', '--reference', 'reference.bin',
                '--main-image', 'candidate.bin', '--output', 'new-output']
        with patch.object(sys, 'argv', argv), patch('subprocess.run', return_value=SimpleNamespace(returncode=0)) as call:
            self.assertEqual(main(), 0)
        command = call.call_args.args[0]
        self.assertIn('reference-candidate', command)
        self.assertIn('reference.bin', command)
        self.assertIn('candidate.bin', command)
        self.assertNotIn('--patch-json', command)

    def test_faceclaw39_candidate_requires_and_passes_exact_baseline(self):
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        argv=['blackwall','frame','--variant','faceclaw39-candidate','--reference','ref38.bin',
              '--baseline','base39.bin','--patch-json','patch.json','--main-image','candidate.bin','--output','new-output']
        with patch.object(sys,'argv',argv),patch('subprocess.run',return_value=SimpleNamespace(returncode=0)) as call:
            self.assertEqual(main(),0)
        self.assertIn('--baseline',call.call_args.args[0])
        self.assertIn('base39.bin',call.call_args.args[0])
        result=self.run_cli('--variant','faceclaw39-candidate','--reference','ref38.bin',
                            '--patch-json','patch.json','--main-image','candidate.bin','--output','unused')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('baseline',result.stderr.lower())

    def test_stock_variant_rejects_invalid_image_without_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = root / 'invalid.bin'
            image.write_bytes(b'invalid')
            output = root / 'output'
            result = self.run_cli('--variant', 'stock24', '--main-image', image, '--output', output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('reviewed stock', result.stderr.lower())
            self.assertFalse(output.exists())

    def test_frame_package_extracts_temporary_main_and_cleans_it(self):
        import stock_main_frame
        from test_extract_main import main_payload
        from test_package import bundle
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'package.bin'; source.write_bytes(bundle(main_payload(),'ota/s200_firmware_ota.bin',0))
            argv=['blackwall','frame','--variant','stock24','--package',str(source),'--output',str(Path(folder)/'out')]
            seen=[]
            def runner(path,output):
                seen.append(path)
                self.assertEqual(path.read_bytes(),main_payload()[32:])
                return Path('report.html')
            with patch.object(sys,'argv',argv),patch.object(stock_main_frame,'run',side_effect=runner):
                self.assertEqual(main(),0)
            self.assertEqual(len(seen),1)
            self.assertFalse(seen[0].exists())

    def test_frame_package_boot_conflicts_with_raw_boot(self):
        result=self.run_cli('--variant','stock24','--package','missing','--package-boot',
                            '--boot-image','boot.bin','--output','unused')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('cannot combine',result.stderr.lower())

    def test_frame_explicit_offset_records_source_and_payload_hashes(self):
        import hashlib, json, struct
        import stock_main_frame
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); raw=struct.pack('<II',0x2007fb00,0x438009)+b'\x00\xbf'*4
            source=root/'prefixed.bin';source.write_bytes(b'prefix!!'+raw);out=root/'out';seen=[]
            argv=['blackwall','frame','--variant','stock24','--main-image',str(source),'--main-offset','0x8','--output',str(out)]
            def runner(path,output):
                seen.append(path);self.assertEqual(path.read_bytes(),raw);output.mkdir();return Path('report.html')
            with patch.object(sys,'argv',argv),patch.object(stock_main_frame,'run',side_effect=runner):
                self.assertEqual(main(),0)
            meta=json.loads((out/'frame-input.json').read_text())
            self.assertEqual(meta['offset'],8)
            self.assertEqual(meta['source_sha256'],hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(meta['payload_sha256'],hashlib.sha256(raw).hexdigest())
            self.assertFalse(seen[0].exists())

    def test_frame_package_cannot_combine_with_explicit_offset(self):
        result=self.run_cli('--variant','stock24','--package','missing','--main-offset','0xa0','--output','unused')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('offset',result.stderr.lower())

    def test_stock_rejects_unsupported_startup_wait_override(self):
        result = self.run_cli('--variant', 'stock24', '--main-image', 'unused', '--output', 'unused', '--startup-wait-seconds', '5')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('fixed model and observation timing', result.stderr)

    def test_stock_boot_variant_passes_both_images_to_boot_runner(self):
        import stock_boot_frame
        main = runpy.run_path(str(CLI), run_name='blackwall_cli_test')['main']
        argv = ['blackwall', 'frame', '--variant', 'stock24', '--main-image', 'main.bin',
                '--boot-image', 'boot.bin', '--output', 'new-output']
        with patch.object(sys, 'argv', argv), patch.object(stock_boot_frame, 'run', return_value=Path('report.html')) as run:
            self.assertEqual(main(), 0)
        run.assert_called_once_with(Path('main.bin'), Path('boot.bin'), Path('new-output'))

    def test_glassly_scenario_passes_user_selected_inputs_to_runner(self):
        main = runpy.run_path(str(CLI), run_name='blackwall_cli_test')['main']
        argv = ['blackwall', 'frame', '--variant', 'glassly', '--main-image', 'candidate.bin',
                '--reference', 'reference.bin', '--patch-json', 'patch.json', '--source', 'source',
                '--boot-image', 'boot.bin', '--shared-iom', '--display-wait-ms', '600', '--output', 'result']
        with patch.object(sys, 'argv', argv), patch('subprocess.run', return_value=SimpleNamespace(returncode=0)) as call:
            self.assertEqual(main(), 0)
        command = call.call_args.args[0]
        for value in ('glassly', 'candidate.bin', 'reference.bin', 'patch.json', 'source', 'boot.bin', '--shared-iom', '600', 'result'):
            self.assertIn(value, command)

    def test_frame_forwards_explicit_image_and_stock_rejects_override(self):
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        image='sha256:'+'a'*64
        argv=['blackwall','frame','--variant','faceclaw38','--main-image','candidate.bin',
              '--renode-image',image,'--output','new-output']
        with patch.object(sys,'argv',argv),patch('subprocess.run',return_value=SimpleNamespace(returncode=0)) as call:
            self.assertEqual(main(),0)
        command=call.call_args.args[0]
        self.assertEqual(command[command.index('--renode-image')+1],image)
        result=self.run_cli('--variant','stock24','--main-image','unused','--renode-image',image,'--output','unused')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('fixed model',result.stderr)

    def test_frame_rejects_mutable_image_tag_before_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'result'
            result=self.run_cli('--variant','faceclaw38','--main-image','missing.bin',
                                '--renode-image','untrusted:latest','--output',output)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('immutable',result.stderr.lower())
            self.assertFalse(output.exists())

    def test_custom_pc_observers_are_forwarded(self):
        main=runpy.run_path(str(CLI),run_name='blackwall_cli_test')['main']
        argv=['blackwall','frame','--variant','faceclaw38','--main-image','candidate.bin',
              '--observe-pc','0x601a6c','--observe-after-pc','0x601a70','--output','new-output']
        with patch.object(sys,'argv',argv),patch('subprocess.run',return_value=SimpleNamespace(returncode=0)) as call:
            self.assertEqual(main(),0)
        command=call.call_args.args[0]
        self.assertEqual(command[command.index('--observe-pc')+1],'0x601a6c')
        self.assertEqual(command[command.index('--observe-after-pc')+1],'0x601a70')

    def test_failed_scenario_builds_dashboard_without_changing_failure_exit(self):
        import frame_workbench
        main = runpy.run_path(str(CLI), run_name='blackwall_cli_test')['main']
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run';out.mkdir();(out/'frame-witness.json').write_text('{}')
            argv=['blackwall','frame','--variant','faceclaw38','--main-image','candidate.bin','--output',str(out)]
            with patch.object(sys,'argv',argv), patch('subprocess.run',return_value=SimpleNamespace(returncode=1)), \
                 patch.object(frame_workbench,'build',return_value=out/'dashboard/index.html') as build:
                self.assertEqual(main(),1)
            build.assert_called_once_with(out.resolve(),out.resolve()/'dashboard')

    def test_dashboard_failure_is_reported_without_masking_scenario_status(self):
        import frame_workbench
        main = runpy.run_path(str(CLI), run_name='blackwall_cli_test')['main']
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'run'
            out.mkdir()
            (out / 'frame-witness.json').write_text('{}')
            argv = ['blackwall', 'frame', '--variant', 'faceclaw38', '--main-image', 'candidate.bin', '--output', str(out)]
            for scenario_status, expected in ((0, 2), (1, 1)):
                with self.subTest(scenario_status=scenario_status), patch.object(sys, 'argv', argv), \
                     patch('subprocess.run', return_value=SimpleNamespace(returncode=scenario_status)), \
                     patch.object(frame_workbench, 'build', side_effect=ValueError('invalid capture')):
                    self.assertEqual(main(), expected)


if __name__ == '__main__':
    unittest.main()
