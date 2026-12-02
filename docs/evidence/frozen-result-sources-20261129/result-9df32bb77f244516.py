import json
from System import Console
m = monitor.Machine
g = m['sysbus.guard']
fixture = None
if hasattr(g, 'PowerReads'):
    fixture = dict(power_reads=int(g.PowerReads),latch_reads=int(g.LatchReads),
        latch_writes=int(g.LatchWrites),latch_value=int(g.LatchValue),verified=bool(g.HardwareVerified))
start = None
if hasattr(g,'BuckStart') and g.BuckStart is not None:
    start=dict(steps_completed=int(g.BuckStart.StepsCompleted),enable_requested=bool(g.BuckStart.EnableRequested),registers={
        hex(int(a)):dict(value=int(g.BuckStart.Registers[a].Value),reads=int(g.BuckStart.Registers[a].Reads),writes=int(g.BuckStart.Registers[a].Writes))
        for a in g.BuckStart.Registers.Keys})
buck = None
if hasattr(g,'BuckOverrideStorage') and g.BuckOverrideStorage:
    buck=dict(steps_completed=int(g.BuckOverrideStep),complete=bool(g.BuckOverrideComplete))
mram = None
if hasattr(g,'MramControlStorage') and g.MramControlStorage:
    mram=dict(value=int(g.MramValue),reads=int(g.MramReads),writes=int(g.MramWrites))
hal = None
if hasattr(g,'HalStorage') and g.HalStorage is not None:
    hal=dict(catalog_sha256=str(g.HalStorage.TrimCatalogSha256),valid_calibration=False,registers={
        hex(int(address)):dict(value=int(g.HalStorage.Registers[address].Value),
            reads=int(g.HalStorage.Registers[address].Reads),writes=int(g.HalStorage.Registers[address].Writes))
        for address in g.HalStorage.Registers.Keys})
memory = None
if hasattr(g,'MemoryStartup') and g.MemoryStartup is not None:
    memory=dict(rom_disables=int(g.MemoryStartup.RomDisables),registers={
        hex(int(address)):dict(value=int(g.MemoryStartup.Registers[address].Value),
            reads=int(g.MemoryStartup.Registers[address].Reads),writes=int(g.MemoryStartup.Registers[address].Writes))
        for address in g.MemoryStartup.Registers.Keys})
silicon = None
if hasattr(g,'ChipRevision') and (g.ChipRevision != -1 or g.SpotStorage):
    silicon = dict(revision=int(g.ChipRevision),revision_reads=int(g.ChipRevisionReads),
        acrg_value=int(g.AcrgValue),acrg_reads=int(g.AcrgReads),acrg_writes=int(g.AcrgWrites),
        vrctrl_value=int(g.VrctrlValue),vrctrl_reads=int(g.VrctrlReads),vrctrl_writes=int(g.VrctrlWrites),
        analog_power=str(g.AnalogPower),hardware_verified=bool(g.HardwareVerified))
information = None
if hasattr(g,'ShadowInfo1') and (g.ShadowInfo1 != 'none' or g.Info1Metadata != 'none'):
    information = dict(source=str(g.ShadowInfo1), metadata=str(g.Info1Metadata),
        shadow_reads=int(g.ShadowReads),tracker_reads=int(g.TrackerReads),
        revision_reads=int(g.TrimRevisionReads),ft1_reads=int(g.Ft1Reads),valid_calibration=bool(g.ValidCalibration))
controls = None
if hasattr(g,'StartupControls') and g.StartupControls:
    controls = dict(device_reads=int(g.DevicePowerReads),device_writes=int(g.DevicePowerWrites),
        debug_reads=int(g.DebugReads),debug_writes=int(g.DebugWrites),core_reads=int(g.CorePowerReads),
        core_writes=int(g.CorePowerWrites),wic_reads=int(g.WicReads),wic_writes=int(g.WicWrites),wic_value=int(g.WicValue))
Console.WriteLine('BLACKWALL_GUARD '+json.dumps(dict(address=int(g.LastAddress),width=int(g.LastWidth),
    operation=str(g.LastOperation),value=int(g.LastValue),accesses=int(g.AccessCount),
    sentinel=int(m.SystemBus.ReadDoubleWord(0x20000000)),returned=int(m.SystemBus.ReadDoubleWord(0x20000004)),
    fixture=fixture,controls=controls,information=information,silicon=silicon,memory=memory,hal=hal,mram=mram,buck=buck,start=start)))
