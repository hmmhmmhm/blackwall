import json
from System import Console
m = monitor.Machine
g = m['sysbus.guard']
fixture = None
if hasattr(g, 'PowerReads'):
    fixture = dict(power_reads=int(g.PowerReads),latch_reads=int(g.LatchReads),
        latch_writes=int(g.LatchWrites),latch_value=int(g.LatchValue),verified=bool(g.HardwareVerified))
controls = None
if hasattr(g,'StartupControls') and g.StartupControls:
    controls = dict(device_reads=int(g.DevicePowerReads),device_writes=int(g.DevicePowerWrites),
        debug_reads=int(g.DebugReads),debug_writes=int(g.DebugWrites),core_reads=int(g.CorePowerReads),
        core_writes=int(g.CorePowerWrites),wic_reads=int(g.WicReads),wic_writes=int(g.WicWrites),wic_value=int(g.WicValue))
Console.WriteLine('BLACKWALL_GUARD '+json.dumps(dict(address=int(g.LastAddress),width=int(g.LastWidth),
    operation=str(g.LastOperation),value=int(g.LastValue),accesses=int(g.AccessCount),
    sentinel=int(m.SystemBus.ReadDoubleWord(0x20000000)),returned=int(m.SystemBus.ReadDoubleWord(0x20000004)),
    fixture=fixture,controls=controls)))
