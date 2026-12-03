"""Drive the real BLE init observer to its two synthetic Thumb endpoints."""

import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import compare_original_boot_ble_init as init


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_BLE_INIT_UNIT')=='1','requires pinned Renode image')
class RenodeBleInit(unittest.TestCase):
    def test_unrelated_hit_cannot_start_and_each_terminal_halts_before_instruction(self):
        for end in (init.END,init.UPDATE):
            with self.subTest(end=end):
                self.run_fixture(end)

    def run_fixture(self,end):
        profile,components=init.original.inputs()
        model=init.derive(profile,components,'faceclaw38')
        with tempfile.TemporaryDirectory(prefix='blackwall-ble-init-unit-') as tmp:
            work=Path(tmp).resolve()
            for name in ('strict.cs','board.repl'):
                (work/name).write_bytes(model[name])
            with (work/'strict.cs').open('ab') as source:
                source.write(b'''
namespace Antmicro.Renode.Peripherals.Miscellaneous {
    public static class DriverFixtureCpu {
        public static void StartAt(Antmicro.Renode.Peripherals.CPU.CortexM cpu) {
            cpu.PC=0x54b3e6;
        }
    }
}
''')
            # Thumb LDR literal / BX. The first fragment crosses store/return hooks before the checkpoint.
            for name,target in (('start',init.START),('checkpoint',end)):
                (work/f'{name}.bin').write_bytes(b'\x01\x48\x00\x47\x00\xbf'+struct.pack('<I',target|1))
            # The explicit terminal must halt before this MOVS can overwrite R0.
            (work/'end.bin').write_bytes(b'\x09\x20\xfe\xe7')
            (work/'unit.resc').write_text(
                'include @/work/strict.cs\nmach create "driver-return-unit"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/start.bin 0x54b3e6\n'
                'sysbus LoadBinary @/work/checkpoint.bin 0x4c9706\n'
                f'sysbus LoadBinary @/work/end.bin {end:#x}\ninclude @/work/unit.py\nquit\n')
            (work/'unit.py').write_text("""import clr,json,time
from System import Console
from System.Diagnostics import Stopwatch
from Antmicro.Renode.Utilities import TypeManager
from Antmicro.Renode.Core import EmulationManager
clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallOriginalBootBleInit').Assembly)
from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootBleInit,DriverFixtureCpu
m=monitor.Machine
cpu=m['sysbus.cpu']
cpu.VectorTableOffset=0x438000
observer=BlackwallOriginalBootBleInit(m,cpu,m['sysbus.guard'])
DriverFixtureCpu.StartAt(cpu)
EmulationManager.Instance.CurrentEmulation.StartAll()
deadline=time.time()+8
while not cpu.IsHalted and time.time()<deadline:time.sleep(0.001)
m.Pause()
initial_result=dict(halted=bool(cpu.IsHalted),aborted=bool(m.IsAborted),fired=False)
initial_wall=Stopwatch.StartNew()
DRIVER_REASON_LINE
Console.WriteLine('DRIVER_FIXTURE '+json.dumps(dict(reason=driver_initial_stop_reason,pc=int(cpu.PC.RawValue),r0=int(cpu.GetRegister(0).RawValue),halted=bool(cpu.IsHalted),rows=[[int(value) for value in row] for row in observer.Rows],dropped=int(observer.Dropped))))
""")
            path=work/'unit.py'
            reason=next(line for line in model['run.py'].decode().splitlines()
                        if line.startswith('driver_initial_stop_reason='))
            path.write_text(path.read_text().replace('DRIVER_REASON_LINE',reason))
            cmd=['docker','run','--rm','--network','none','--memory','512m','--cpus','1',
                 '--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges',
                 '--mount',f'type=bind,source={work},target=/work,readonly',profile['image_id'],
                 '--disable-gui','--console','-p','-e','quit','/work/unit.resc']
            log=init.original.execute(cmd,work,'renode')
            self.assertIn('DRIVER_FIXTURE ',log)
            result=init.boot.logged_json(log,'DRIVER_FIXTURE ')
            self.assertEqual((result['pc'],result['r0'],result['halted']),
                             (end,end|1,True))
            self.assertEqual(result['reason'],'halted')
            self.assertEqual([row[0] for row in result['rows']],[init.START,end])
            with self.assertRaises(ValueError):
                init.verify_trace(result,dict(events_dropped=0,instructions=100,virtual_ticks=10**10),None)
