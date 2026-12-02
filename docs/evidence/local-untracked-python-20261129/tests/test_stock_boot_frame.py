import sys
import tempfile
import unittest
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import stock_boot_frame as stock


class StockBootFrameTests(unittest.TestCase):
    def test_invalid_images_do_not_create_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            main, boot, output = root / 'main', root / 'boot', root / 'out'
            main.write_bytes(b'bad')
            boot.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                stock.run(main, boot, output)
            self.assertFalse(output.exists())

    def test_runner_failure_keeps_dashboard_and_returns_error(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            main, boot, output = root / 'main', root / 'boot', root / 'out'
            main.write_bytes(b'main')
            boot.write_bytes(b'boot')
            profile = root / 'profile.json'
            profile.write_text(json.dumps({'assets': {'main': {'path': 'ref/main.bin'},
                'boot': {'path': 'ref/boot.bin'}, 'sram': {'path': 'ref/sram.bin', 'bytes': 16},
                'itcm': {'path': 'ref/itcm.bin', 'bytes': 8}}}))
            def checked(root, spec, override):
                return Path(override)
            def runner(cmd, **kwargs):
                report = output / 'run/report'
                report.mkdir(parents=True)
                (report / 'index.html').write_text('failure report')
                return SimpleNamespace(returncode=1, stdout='failure', stderr='')
            with patch.object(stock, 'PROFILE', profile), patch.object(stock, 'validate_profile'), \
                 patch.object(stock, 'checked_asset', side_effect=checked), \
                 patch.object(stock.subprocess, 'run', side_effect=runner):
                with self.assertRaisesRegex(RuntimeError, 'failed'):
                    stock.run(main, boot, output)
            self.assertEqual((output / 'dashboard/index.html').read_text(), 'failure report')


if __name__ == '__main__':
    unittest.main()
