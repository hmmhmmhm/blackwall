"""Verify generated HCI header and strict readiness context on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_idle as hci
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_HCI_IDLE_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeHciIdleBootContract(unittest.TestCase):
    def test_idle_requires_consumed_frame_hash_and_no_pending_irq(self):
        profile, stock = hci.original.inputs()
        files = hci.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallHciIdleBootContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'HCI_IDLE_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-hci-idle-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-hci-idle-boot-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "hci-idle-boot-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x54a408\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = hci.original.execute(command, work, 'renode')
            record = hci.boot.logged_json(log, 'HCI_IDLE_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'no-current-cpu','unreleased','short-reset','unknown-cs','queued-high','queued-rejected',
                'configured-cs-low','header-shape','payload-ready-rejected','frame-awaits-cs-release','consumed-high',
                'wrong-payload-hash','wrong-direction','missing-lineage','wrong-caller','wrong-pc','wrong-r8','wrong-vtor',
                'wrong-pad','mark-pending-irq','pending-irq','clear-pending-irq','byte-width','halfword-width',
                'quadword-width','one-idle-low-read','repeat-idle-read',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
