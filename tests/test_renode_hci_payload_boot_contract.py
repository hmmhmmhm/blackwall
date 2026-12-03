"""Verify generated HCI header and strict readiness context on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_payload as hci
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_HCI_PAYLOAD_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeHciPayloadBootContract(unittest.TestCase):
    def test_payload_requires_completed_header_and_exact_ready_phase(self):
        profile, stock = hci.original.inputs()
        files = hci.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallHciPayloadBootContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'HCI_PAYLOAD_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-hci-payload-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-hci-payload-boot-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "hci-payload-boot-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x54a388\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = hci.original.execute(command, work, 'renode')
            record = hci.boot.logged_json(log, 'HCI_PAYLOAD_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'no-current-cpu','unreleased','short-reset','unknown-cs','configured-cs-high','wrong-cs-high','configured-cs-low',
                'queued-model-would-return-high','queued','active-model-would-return-high','header-active',
                'header-fifo-not-drained','original-header-shape','wrong-stack-header','missing-lineage',
                'wrong-caller','wrong-pc','wrong-r8','wrong-vtor','wrong-pad','byte-width','halfword-width','quadword-width',
                'one-payload-ready-read','repeat-ready-read',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
