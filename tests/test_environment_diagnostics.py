import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from environment_diagnostics import diagnose

IMAGE = 'sha256:e840c2b9a83dbf9be060047839aaaf6d434e7d4c52635191319afc14f4217649'

def result(output='', code=0, error=''):
    return subprocess.CompletedProcess([], code, output, error)

class EnvironmentDiagnosticsTests(unittest.TestCase):
    def test_explicit_amd64_image_checks_its_own_platform(self):
        image = 'sha256:' + 'a' * 64
        responses = [result('{"Os":"linux","Arch":"arm64"}'),
                     result(json.dumps({'Id':image,'Os':'linux','Architecture':'amd64'})), result(), result('Renode v1.17.0\n')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses) as run:
            report = diagnose(image)
        self.assertEqual(report['status'], 'ready')
        self.assertEqual(report['image_source'], 'explicit-unreviewed')
        self.assertIn('linux/amd64', run.call_args_list[2].args[0])
        self.assertEqual(run.call_args_list[2].args[0][-1], image)

    def test_explicit_image_requires_full_immutable_id(self):
        with patch('environment_diagnostics.subprocess.run') as run:
            self.assertEqual(diagnose('latest')['status'], 'image-id-invalid')
            run.assert_not_called()

    def test_cli_rejects_mutable_image_name(self):
        root = Path(__file__).resolve().parents[1]
        process = subprocess.run([sys.executable, str(root / 'blackwall'), 'environment', '--renode-image', 'latest'],
                                 capture_output=True, text=True)
        self.assertEqual(process.returncode, 1)
        self.assertEqual(json.loads(process.stdout)['status'], 'image-id-invalid')

    def test_missing_explicit_image_does_not_recommend_default_pull(self):
        with patch('environment_diagnostics.subprocess.run', side_effect=[result('{"Os":"linux","Arch":"amd64"}'), result(code=1)]):
            report = diagnose('sha256:' + 'a' * 64)
        self.assertEqual(report['status'], 'image-unavailable')
        self.assertNotIn('docker pull', report['message'])

    def test_success_identifies_engine_image_and_runtime(self):
        responses = [result(json.dumps({'Os':'linux','Arch':'arm64'})),
                     result(json.dumps({'Id':IMAGE,'Os':'linux','Architecture':'arm64'})), result(), result('Renode v1.17.0\n')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses) as run:
            report = diagnose()
        self.assertEqual(report['status'], 'ready')
        self.assertEqual(report['engine'], {'os':'linux','architecture':'arm64'})
        self.assertEqual(report['image']['id'], IMAGE)
        self.assertEqual(report['runtime'], 'passed')
        self.assertEqual(report['renode_version'], 'Renode v1.17.0')
        self.assertIn('--network', run.call_args_list[2].args[0])
        self.assertIn('none', run.call_args_list[2].args[0])

    def test_missing_renode_does_not_claim_ready(self):
        responses = [result('{"Os":"linux","Arch":"arm64"}'),
                     result(json.dumps({'Id':IMAGE,'Os':'linux','Architecture':'arm64'})),
                     result(), result(code=1, error='executable missing')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses):
            report = diagnose()
        self.assertEqual(report['status'], 'renode-unavailable')
        self.assertIn('executable missing', report['message'])

    def test_unexpected_version_output_does_not_claim_ready(self):
        responses = [result('{"Os":"linux","Arch":"arm64"}'),
                     result(json.dumps({'Id':IMAGE,'Os':'linux','Architecture':'arm64'})),
                     result(), result('not renode')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses):
            self.assertEqual(diagnose()['status'], 'renode-unavailable')

    def test_missing_docker_is_actionable(self):
        with patch('environment_diagnostics.subprocess.run', side_effect=FileNotFoundError()):
            report = diagnose()
        self.assertEqual(report['status'], 'docker-unavailable')
        self.assertIn('Docker', report['message'])

    def test_missing_image_does_not_run_container(self):
        with patch('environment_diagnostics.subprocess.run', side_effect=[result('{"Os":"linux","Arch":"amd64"}'), result(code=1, error='not found')]) as run:
            report = diagnose()
        self.assertEqual(report['status'], 'image-unavailable')
        self.assertIn('docker pull --platform linux/arm64', report['message'])
        self.assertEqual(run.call_count, 2)

    def test_container_failure_does_not_claim_ready(self):
        responses = [result('{"Os":"linux","Arch":"amd64"}'),result(json.dumps({'Id':IMAGE,'Os':'linux','Architecture':'arm64'})),result(code=1,error='exec format error')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses):
            report = diagnose()
        self.assertEqual(report['status'], 'runtime-unavailable')
        self.assertIn('exec format error', report['message'])

    def test_wrong_image_identity_is_rejected(self):
        responses = [result('{"Os":"linux","Arch":"arm64"}'), result('{"Id":"sha256:wrong","Os":"linux","Architecture":"arm64"}')]
        with patch('environment_diagnostics.subprocess.run', side_effect=responses) as run:
            report = diagnose()
        self.assertEqual(report['status'], 'image-mismatch')
        self.assertEqual(run.call_count, 2)

    def test_timeout_is_not_ready(self):
        with patch('environment_diagnostics.subprocess.run', side_effect=subprocess.TimeoutExpired('docker', 15)):
            report = diagnose()
        self.assertEqual(report['status'], 'docker-timeout')

if __name__ == '__main__':
    unittest.main()
