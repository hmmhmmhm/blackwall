"""Execute the real Renode GPIO model against synthetic accesses without firmware."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import compare_original_boot_gpio156 as gpio

DRIVER = """import clr,json,time
from System import Console
from Antmicro.Renode.Utilities import TypeManager
from Antmicro.Renode.Core import EmulationManager
clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallGpio156ContractTest').Assembly)
from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallGpio156ContractTest
test=BlackwallGpio156ContractTest()
test.Attach(monitor.Machine)
EmulationManager.Instance.CurrentEmulation.StartAll()
deadline=time.time()+8
while not test.Finished and time.time()<deadline:time.sleep(0.001)
monitor.Machine.Pause()
Console.WriteLine('GPIO156_CONTRACT_TEST '+json.dumps(dict(finished=bool(test.Finished),error=test.Error,checks=[str(check) for check in test.Checks])))
"""


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_GPIO156_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeGpioContractTests(unittest.TestCase):
    def test_actual_bus_rejections_leave_five_accepted_samples(self):
        profile, stock = gpio.original.inputs()
        components = gpio.derive(profile, stock, 'stock24')
        with tempfile.TemporaryDirectory(prefix='blackwall-gpio156-unit-') as temp:
            work = Path(temp).resolve()
            driver = ROOT / 'tests' / 'renode-gpio156-contract.cs'
            (work / 'strict.cs').write_bytes(components['strict.cs'] + b'\n' + driver.read_bytes())
            (work / 'board.repl').write_bytes(components['board.repl'])
            (work / 'run.py').write_text(DRIVER)
            (work / 'nop.bin').write_bytes(b'\x00\xbf\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "gpio156-unit"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x49668c\n'
                'include @/work/run.py\nquit\n'
            )
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = gpio.original.execute(command, work, 'renode')
            prefix = 'GPIO156_CONTRACT_TEST '
            rows = [json.loads(line[len(prefix):]) for line in log.splitlines() if line.startswith(prefix)]
            self.assertEqual(len(rows), 1, log)
            self.assertTrue(rows[0]['finished'], log)
            self.assertIsNone(rows[0]['error'], log)
            self.assertEqual(rows[0]['checks'], [
                'missing-original-boot', 'wrong-caller', 'wrong-pin', 'wrong-config',
                'byte-width', 'halfword-width', 'quadword-width', 'accepted-low-1',
                'accepted-low-2', 'accepted-low-3', 'accepted-low-4', 'accepted-low-5',
                'exhausted-budget',
            ])


if __name__ == '__main__':
    unittest.main()
