"""Verify generated HCI header and strict readiness context on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_reply_idle as hci
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_HCI_REPLY_IDLE_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeHciReplyIdleBootContract(unittest.TestCase):
    def test_reply_idle_requires_qualified_phase_on_real_bus(self):
        profile, stock = hci.original.inputs()
        files = hci.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallHciReplyIdleBootContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'HCI_REPLY_IDLE_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-hci-reply-idle-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-hci-reply-idle-boot-contract.cs')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture.read_bytes())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "hci-reply-idle-boot-contract"\n'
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
            self.assertIn('HCI_REPLY_IDLE_BOOT_CONTRACT_TEST ', log)
            record = hci.boot.logged_json(log, 'HCI_REPLY_IDLE_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'])
            self.assertEqual([
                'no-current-cpu','unreleased','unknown-cs','initial-cs-low','initial-payload-ready',
                'initial-payload-rejected','reply-queued-known-high','reply-queued-rejected','reply-ready','header-ready',
                'reply-header','reply-payload-phase','payload-high','reply-awaits-release','reply-not-released',
                'reply-consumed','missing-original-receive','wrong-edge-lineage','wrong-pc','wrong-caller',
                'wrong-rx-descriptor','wrong-pad','wrong-delivered-hash','wrong-length','byte-width','halfword-width',
                'quadword-width','one-low-read','repeated-read',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()
