"""Ensure IMU private-workspace platform limits fail before creating output."""

from contextlib import redirect_stderr
import importlib.util
from importlib.machinery import SourceFileLoader
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import imu_stock_scenario
spec = importlib.util.spec_from_loader(
    'blackwall_imu_owner_cli', SourceFileLoader('blackwall_imu_owner_cli', str(ROOT / 'blackwall')))
blackwall = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blackwall)


class ImuOwnerPlatformPreflightTests(unittest.TestCase):
    def test_imu_run_rejects_missing_uid_api_before_output_or_volume_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'new-run'
            args = types.SimpleNamespace(scenario='imu-stock', capture=None, scenario_file=None,
                port=8765, output=output, volume='test-assets', boot_image=None, main_image=None, serve=False)
            with patch.object(imu_stock_scenario, 'os', types.SimpleNamespace()), \
                    patch.object(blackwall, 'extract_volume') as extract:
                with self.assertRaisesRegex(ValueError, 'os.getuid.*native Windows'):
                    blackwall.report(args)
            extract.assert_not_called()
            self.assertFalse(output.exists())

    def test_saved_pair_audit_reports_missing_uid_api_as_exit_two(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / 'workspace'
            workspace.mkdir(mode=0o700)
            pair = workspace / 'run' / 'pair'
            pair.mkdir(mode=0o700, parents=True)
            output = pair / 'new-audit'
            stderr = io.StringIO()
            with patch.object(imu_stock_scenario, 'os', types.SimpleNamespace()), \
                    redirect_stderr(stderr):
                status = blackwall.main(['imu-stock-audit', '--pair', str(pair), '--output', str(output)])
            self.assertEqual(status, 2)
            self.assertIn('os.getuid', stderr.getvalue())
            self.assertNotIn('Traceback', stderr.getvalue())
            self.assertFalse(output.exists())

    def test_posix_owner_and_private_mode_validation_remain_active(self):
        with tempfile.TemporaryDirectory() as temporary:
            private = Path(temporary) / 'private'
            private.mkdir(mode=0o700)
            accepted = imu_stock_scenario.private_report_workspace(private)
            self.assertEqual(accepted, private.resolve())
            shared = Path(temporary) / 'shared'
            shared.mkdir(mode=0o755)
            with self.assertRaisesRegex(ValueError, 'owner-private report workspace'):
                imu_stock_scenario.private_report_workspace(shared)


if __name__ == '__main__':
    unittest.main()
