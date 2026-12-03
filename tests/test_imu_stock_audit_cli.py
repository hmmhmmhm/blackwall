"""Contract tests for read-only IMU pair re-auditing."""

import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import imu_stock_scenario
spec = importlib.util.spec_from_loader('blackwall_imu_audit_cli', SourceFileLoader('blackwall_imu_audit_cli', str(ROOT / 'blackwall')))
blackwall_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blackwall_module)


class ImuStockAuditCliTests(unittest.TestCase):
    def make_pair(self, root):
        workspace = root / 'workspace'
        workspace.mkdir(mode=0o700)
        workspace = workspace.resolve()
        (workspace / 'recovery').mkdir(mode=0o700)
        (workspace / 'simulator').mkdir(mode=0o700)
        locations = {
            'boot': workspace / 'recovery' / 'boot.bin',
            'main': workspace / 'simulator' / 'main.bin',
            'sram': workspace / 'simulator' / 'sram-fill.bin',
            'itcm': workspace / 'simulator' / 'itcm-fill.bin',
        }
        for location in locations.values():
            location.write_bytes(b'asset')
        pair = workspace / 'run' / 'pair'
        pair.mkdir(mode=0o700, parents=True)
        profile = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text())
        assets = {name: dict(spec, path=str(locations[name]))
                  for name, spec in profile['assets'].items()}
        component_names = set(profile['components'])
        source_names = {'runner-source.py', 'execute-source.py', 'process-source.py'}
        for lane in ('input', 'control'):
            capture = pair / lane / 'capture'
            (capture / 'exports').mkdir(parents=True)
            (capture / 'exports' / 'marker.json').write_text('{}\n')
            for name in component_names | source_names:
                (capture / name).write_text('fixture\n')
            manifest = {'profile': profile, 'assets': assets,
                        'components': {name: '0' * 64 for name in component_names},
                        'host_sources': {name: '0' * 64 for name in source_names}}
            (capture / 'manifest.json').write_text(json.dumps(manifest))
        return pair

    def test_command_reuses_pair_audit_writes_standard_report_and_returns_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            output = pair / 'audit-cli'
            expected = dict(schema=1, input={}, control={}, checks={'both_lanes_passed': True},
                            passed=True, execution_passed=True)
            def write_report(*args, **kwargs):
                output.mkdir(mode=0o700)
                (output / 'imu-paired-audit.json').write_text(json.dumps(expected))
                return expected
            with patch.object(imu_stock_scenario, 'audit_pair', side_effect=write_report) as audit:
                status = blackwall_module.audit_imu_stock_pair(pair, output)
            self.assertEqual(status, 0)
            args, kwargs = audit.call_args
            self.assertEqual(tuple(path.resolve() for path in args),
                             ((pair / 'input' / 'capture').resolve(), (pair / 'control' / 'capture').resolve(), output.resolve()))
            self.assertEqual(kwargs, {'workspace': pair.resolve()})
            self.assertEqual(json.loads((output / 'imu-paired-audit.json').read_text()), expected)

    def test_semantic_failure_preserves_report_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            output = pair / 'audit-cli'
            failed = dict(schema=1, input={}, control={}, checks={'both_lanes_passed': False},
                          passed=False, execution_passed=True)
            def write_failed(*args, **kwargs):
                output.mkdir(mode=0o700)
                (output / 'imu-paired-audit.json').write_text(json.dumps(failed))
                return failed
            with patch.object(imu_stock_scenario, 'audit_pair', side_effect=write_failed):
                status = blackwall_module.audit_imu_stock_pair(pair, output)
            self.assertEqual(status, 1)
            self.assertEqual(json.loads((output / 'imu-paired-audit.json').read_text()), failed)

    def test_rejects_existing_output_before_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            output = pair / 'existing'
            output.mkdir()
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'new output'):
                    blackwall_module.audit_imu_stock_pair(pair, output)
            audit.assert_not_called()

    def test_rejects_manifest_asset_outside_private_run_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            external = root / 'outside-firmware.bin'
            external.write_bytes(b'private')
            manifest_path = pair / 'input' / 'capture' / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['assets']['boot']['path'] = str(external)
            manifest_path.write_text(json.dumps(manifest))
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'inside the private run workspace'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_symlink_manifest_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            workspace = pair.parent.parent
            boot = workspace / 'recovery' / 'boot.bin'
            original = workspace / 'recovery' / 'boot-original.bin'
            boot.rename(original)
            boot.symlink_to(original)
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'cannot traverse symlinks'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_non_regular_manifest_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            boot = pair.parent.parent / 'recovery' / 'boot.bin'
            boot.unlink()
            os.mkfifo(boot, 0o600)
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'regular files'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_oversized_manifest_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            with patch.object(blackwall_module, 'MAX_IMU_CAPTURE_FILE_BYTES', 4), \
                    patch.object(blackwall_module, '_validate_imu_capture_tree', return_value=0), \
                    patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'asset exceeds'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_artifact_manifest_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            artifact_path = pair / 'input' / 'capture' / 'artifacts.json'
            artifact_path.write_text(json.dumps({'../../outside.bin': '0' * 64}))
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'unsafe relative file reference'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_symlink_capture_and_does_not_follow_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            outside = root / 'outside'
            outside.mkdir()
            (outside / 'private.json').write_text('{}')
            capture = pair / 'input' / 'capture'
            (capture / 'exports' / 'linked.json').symlink_to(outside / 'private.json')
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'symlink'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_symlink_lane_parent_before_inspecting_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            outside_lane = root / 'outside-input'
            (pair / 'input').rename(outside_lane)
            (pair / 'input').symlink_to(outside_lane, target_is_directory=True)
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'real directory'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_non_regular_capture_entry_before_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            fifo = pair / 'control' / 'capture' / 'exports' / 'pipe'
            os.mkfifo(fifo, 0o600)
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'regular files'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_oversized_capture_file_before_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            oversize = pair / 'input' / 'capture' / 'exports' / 'large.bin'
            oversize.write_bytes(b'x' * (blackwall_module.MAX_IMU_CAPTURE_FILE_BYTES + 1))
            with patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'size limit'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_rejects_pair_over_combined_size_limit_before_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair = self.make_pair(root)
            with patch.object(blackwall_module, 'MAX_IMU_CAPTURE_TOTAL_BYTES', 5), \
                    patch.object(imu_stock_scenario, 'audit_pair') as audit:
                with self.assertRaisesRegex(ValueError, 'combined size limit'):
                    blackwall_module.audit_imu_stock_pair(pair, pair / 'audit-cli')
            audit.assert_not_called()
            self.assertFalse((pair / 'audit-cli').exists())

    def test_help_exposes_audit_without_enabling_report_capture_mode(self):
        import subprocess
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'blackwall'),
                                 'imu-stock-audit', '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--pair', result.stdout)
        self.assertIn('--output', result.stdout)
        with patch.object(blackwall_module, 'audit_imu_stock_pair', return_value=0) as dispatch:
            self.assertEqual(blackwall_module.main(['imu-stock-audit', '--pair', '/tmp/pair',
                                                    '--output', '/tmp/pair/audit']), 0)
            dispatch.assert_called_once()
        rejected = subprocess.run([sys.executable, '-B', str(ROOT / 'blackwall'), 'report',
                                   '--scenario', 'imu-stock', '--capture', '/tmp/capture'],
                                  capture_output=True, text=True)
        self.assertEqual(rejected.returncode, 2)
        self.assertIn('requires a fresh pinned volume', rejected.stderr)


if __name__ == '__main__':
    unittest.main()
