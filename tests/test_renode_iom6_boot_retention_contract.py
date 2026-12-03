"""Verify generated IOM6 retention and strict epoch conditions on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_iom6 as iom
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_IOM6_BOOT_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeIom6BootRetentionContract(unittest.TestCase):
    def test_qualified_retention_preserves_unknown_cq_and_disable_epochs(self):
        profile, stock = iom.original.inputs()
        files = iom.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallIom6BootRetentionContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'IOM6_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-iom6-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-iom6-boot-retention-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "iom6-boot-retention-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x57ab2a\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = iom.original.execute(command, work, 'renode')
            record = iom.boot.logged_json(log, 'IOM6_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'powered-off', 'host', 'wrong-pc', 'unaligned-handle', 'wrong-handle-module',
                'wrong-clock', 'wrong-cq-config', 'byte-width', 'halfword-width', 'quadword-width',
                'first-copy', 'same-epoch', 'duplicate-disable', 'new-disable-epoch',
                'second-epoch-exhausted',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
