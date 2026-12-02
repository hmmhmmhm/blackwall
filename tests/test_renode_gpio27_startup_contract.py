"""Verify generated GPIO27 startup and unchanged runtime semantics on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_gpio27 as gpio
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_GPIO27_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeGpio27StartupContract(unittest.TestCase):
    def test_qualified_startup_preserves_original_touch_budget(self):
        profile, stock = gpio.original.inputs()
        files = gpio.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallGpio27StartupContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'GPIO27_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-gpio27-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-gpio27-startup-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "gpio27-startup-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x48a7a4\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = gpio.original.execute(command, work, 'renode')
            record = gpio.boot.logged_json(log, 'GPIO27_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'default', 'missing-lineage', 'wrong-pc', 'wrong-caller', 'wrong-pin',
                'wrong-address-register', 'wrong-vtor', 'wrong-output-pointer', 'wrong-startup-caller',
                'wrong-pad', 'byte-width', 'halfword-width', 'quadword-width', 'one-startup-high',
                'repeat-startup', 'existing-runtime-low', 'original-budget-exhausted',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
