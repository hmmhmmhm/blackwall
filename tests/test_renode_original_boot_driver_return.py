"""Drive the actual passive observer with synthetic Thumb branches."""

import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import compare_original_boot_driver_return as driver


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_DRIVER_RETURN_UNIT')=='1','requires pinned Renode image')
class RenodeDriverReturn(unittest.TestCase):
    def test_unrelated_hit_cannot_start_and_terminal_halts_before_instruction(self):
        profile,components=driver.original.inputs()
        model=driver.derive(profile,components,'faceclaw38')
        with tempfile.TemporaryDirectory(prefix='blackwall-driver-return-unit-') as tmp:
            work=Path(tmp).resolve()
            for name in ('strict.cs','board.repl'):
                (work/name).write_bytes(model[name])
            with (work/'strict.cs').open('ab') as source:
                source.write(b'''
namespace Antmicro.Renode.Peripherals.Miscellaneous {
    public static class DriverFixtureCpu {
        public static void StartAt(Antmicro.Renode.Peripherals.CPU.CortexM cpu) {
            cpu.PC=0x54ae28;
        }
    }
}
''')
            # Thumb LDR literal / BX. The first fragment crosses store/return hooks before the checkpoint.
            for name,target in (('start',0x549f08),('checkpoint',driver.END)):
                (work/f'{name}.bin').write_bytes(b'\x00\x48\x00\x47'+struct.pack('<I',target|1))
            # The explicit terminal must halt before this MOVS can overwrite R0.
            (work/'end.bin').write_bytes(b'\x09\x20\xfe\xe7')
            (work/'unit.resc').write_text(
                'include @/work/strict.cs\nmach create "driver-return-unit"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/start.bin 0x54ae28\n'
                'sysbus LoadBinary @/work/checkpoint.bin 0x549f08\n'
                'sysbus LoadBinary @/work/end.bin 0x4c9706\ninclude @/work/unit.py\nquit\n')
            (work/'unit.py').write_text("""import clr,json,time
from System import Console
from System.Diagnostics import Stopwatch
from Antmicro.Renode.Utilities import TypeManager
from Antmicro.Renode.Core import EmulationManager
clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallOriginalBootDriverReturn').Assembly)
from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootDriverReturn,DriverFixtureCpu
m=monitor.Machine
cpu=m['sysbus.cpu']
cpu.VectorTableOffset=0x438000
observer=BlackwallOriginalBootDriverReturn(m,cpu,m['sysbus.iom6'])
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
            log=driver.original.execute(cmd,work,'renode')
            self.assertIn('DRIVER_FIXTURE ',log)
            result=driver.boot.logged_json(log,'DRIVER_FIXTURE ')
            self.assertEqual((result['pc'],result['r0'],result['halted']),
                             (driver.END,driver.END|1,True))
            self.assertEqual(result['reason'],'halted')
            self.assertEqual([row[0] for row in result['rows']],[0x549f08,driver.END])
            with self.assertRaises(ValueError):
                driver.verify_observations(result,dict(events_dropped=0,instructions=100,virtual_ticks=10**10))
