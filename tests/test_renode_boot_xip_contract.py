"""Exercise the existing XIP rejections on the generated candidate board."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_xip as xip
from verify_missing_font_headers import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_XIP_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeBootXipContract(unittest.TestCase):
    def test_generated_board_keeps_finite_profile_and_strict_bus(self):
        profile, stock = xip.original.inputs()
        files = xip.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('pc0=0x47605a;pc1=0x476134', 'pc0=0x47132c;pc1=0x47140c')
        with tempfile.TemporaryDirectory(prefix='blackwall-xip-unit-') as directory:
            work = Path(directory).resolve()
            (work / 'strict.cs').write_bytes(files['strict.cs'])
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "xip-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = xip.original.execute(command, work, 'renode')
            record = xip.boot.logged_json(log, 'BLACKWALL_MISSING_FONT_UNIT ')
            self.assertTrue(record['passed'])
            self.assertEqual(33, record['count'])
            self.assertIn('wrong-consumer', record['checks'])
            self.assertIn('wrong-base-register', record['checks'])
            self.assertIn('second-before-first', record['checks'])
            self.assertIn('exhausted', record['checks'])
            self.assertIn('host-read', record['checks'])
            self.assertIn('quad-read', record['checks'])


if __name__ == '__main__':
    unittest.main()
