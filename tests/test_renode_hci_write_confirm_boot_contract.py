"""Verify generated HCI header and strict readiness context on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_write_confirm as hci
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_HCI_WRITE_CONFIRM_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeHciWriteConfirmBootContract(unittest.TestCase):
    def test_confirm_requires_first_sample_and_exact_context(self):
        profile, stock = hci.original.inputs()
        files = hci.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallHciWriteConfirmBootContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'HCI_WRITE_CONFIRM_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-hci-write-confirm-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-hci-write-confirm-boot-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b''.join(opcode for _,opcode in hci.ready.THUMB_STEPS))
            (work / 'literal.bin').write_bytes(hci.ready.ADDRESS.to_bytes(4,'little'))
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "hci-write-confirm-boot-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x549fce\n'
                'sysbus LoadBinary @/work/literal.bin 0x54abf0\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = hci.original.execute(command, work, 'renode')
            self.assertIn('HCI_WRITE_CONFIRM_BOOT_CONTRACT_TEST ', log)
            record = hci.boot.logged_json(log, 'HCI_WRITE_CONFIRM_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'no-current-cpu','unreleased','short-reset','unknown-cs','queued-high','queued-rejected',
                'configured-cs-low','header-shape','payload-ready-rejected','frame-awaits-cs-release','consumed-high',
                'consumed-cs-high','assert-write-cs','missing-initial-high','first-original-high','missing-lineage',
                'wrong-caller','wrong-pc','wrong-r0','wrong-vtor','wrong-pad','wrong-command-hash','wrong-address',
                'byte-width','halfword-width','quadword-width','one-confirm-high','repeat-confirm',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
