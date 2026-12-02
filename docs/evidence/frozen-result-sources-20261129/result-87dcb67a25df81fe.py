import json
from System import Console
m = monitor.Machine
g = m['sysbus.guard']
fixture = None
if hasattr(g, 'PowerReads'):
    fixture = dict(power_reads=int(g.PowerReads),latch_reads=int(g.LatchReads),
        latch_writes=int(g.LatchWrites),latch_value=int(g.LatchValue),verified=bool(g.HardwareVerified))
prefetch = dict(initialized=bool(g.PrefetchInitialized),value=int(g.PrefetchValue) if g.PrefetchInitialized else None,reads=int(g.PrefetchReads),writes=int(g.PrefetchWrites)) if hasattr(g,'PrefetchStorage') and g.PrefetchStorage else None
status = dict(code=int(g.BuckStatusFixture),reads=int(g.BuckStatusReads)) if hasattr(g,'BuckStatusFixture') and g.BuckStatusFixture != -1 else None
response = dict(profile=int(g.BuckResponse),phase=str(g.BuckResponsePhase),reads=int(g.BuckResponseReads),transitions=int(g.BuckResponseTransitions)) if hasattr(g,'BuckResponse') and g.BuckResponse != -1 else None
adc_timer = dict(source_hz=int(g.AdcInternalTrigger.SourceHz),phase=str(g.AdcInternalTrigger.Phase),word=int(g.AdcInternalTrigger.Word) if g.AdcInternalTrigger.StartRequests else None,divider=int(g.AdcInternalTrigger.Divider),tick_limit=int(g.AdcInternalTrigger.TickLimit),start_requests=int(g.AdcInternalTrigger.StartRequests),trigger_events=int(g.AdcInternalTrigger.TriggerEvents)) if hasattr(g,'AdcInternalTrigger') and g.AdcInternalTrigger is not None else None
adc_enable = dict(enable_requests=int(g.AdcDisabledConfig.EnableRequests),cfg_bit_set=bool(g.AdcDisabledConfig.Enabled) if g.AdcDisabledConfig.Values.ContainsKey(0x40038000) else None) if hasattr(g,'AdcDisabledConfig') and g.AdcDisabledConfig is not None and g.AdcDisabledConfig.EnableLatch else None
adc_config = dict(values={hex(int(a)):int(g.AdcDisabledConfig.Values[a]) for a in g.AdcDisabledConfig.Values.Keys},reads=int(g.AdcDisabledConfig.Reads),writes=int(g.AdcDisabledConfig.Writes),power_blocks=int(g.AdcDisabledConfig.PowerBlocks)) if hasattr(g,'AdcDisabledConfig') and g.AdcDisabledConfig is not None else None
adc_trigger = dict(configured=bool(g.AdcTriggerConfigured),value=int(g.AdcTriggerConfig.Value) if g.AdcTriggerConfigured else None,reads=int(g.AdcTriggerConfig.Reads),writes=int(g.AdcTriggerConfig.Writes),power_blocks=int(g.AdcTriggerPowerBlocks)) if hasattr(g,'AdcTriggerConfig') and g.AdcTriggerConfig is not None else None
adc_power = dict(profile=int(g.AdcPower.Profile),phase=str(g.AdcPower.Phase),request_word=int(g.AdcPower.RequestWord),status_word=int(g.AdcPower.StatusWord),requests=int(g.AdcPower.Requests),cancellations=int(g.AdcPower.Cancellations),transitions=int(g.AdcPower.Transitions),responses=int(g.AdcPower.Responses)) if hasattr(g,'AdcPower') and g.AdcPower is not None else None
adc_cal_control = dict(initial_word=int(g.AdcCalibrationControl.InitialValue),value=int(g.AdcCalibrationControl.Value),reads=int(g.AdcCalibrationControl.Reads),writes=int(g.AdcCalibrationControl.Writes)) if hasattr(g,'AdcCalibrationControl') and g.AdcCalibrationControl is not None else None
adc_info = [int(g.AdcInfo.Reads[i]) for i in range(5)] if hasattr(g,'AdcInfo') and g.AdcInfo is not None else None
gpio_output = dict(words=[int(g.GpioOutput.Words[i]) for i in range(7)],reads=int(g.GpioOutput.Reads),direct_writes=int(g.GpioOutput.DirectWrites),set_writes=int(g.GpioOutput.SetWrites),clear_writes=int(g.GpioOutput.ClearWrites)) if hasattr(g,'GpioOutput') and g.GpioOutput is not None else None
gpio_idle = dict(enable_words=[int(g.GpioInterrupts.EnableWords[i]) for i in range(14)],clear_requests=[int(g.GpioInterrupts.ClearRequests[i]) for i in range(14)],enable_reads=int(g.GpioInterrupts.EnableReads),enable_writes=int(g.GpioInterrupts.EnableWrites),status_reads=int(g.GpioInterrupts.StatusReads),clear_writes=int(g.GpioInterrupts.ClearWrites)) if hasattr(g,'GpioInterrupts') and g.GpioInterrupts is not None else None
gpio_config = dict(unlocked=bool(g.GpioConfig.Unlocked),key_writes=int(g.GpioConfig.KeyWrites),config_writes=int(g.GpioConfig.ConfigWrites),config_reads=int(g.GpioConfig.ConfigReads),values={hex(int(a)):int(g.GpioConfig.Values[a]) for a in g.GpioConfig.Values.Keys}) if hasattr(g,'GpioConfig') and g.GpioConfig is not None else None
gpu_off_sequence = dict(steps_completed=int(g.GpuOffSequence.StepsCompleted),complete=bool(g.GpuOffSequence.Complete),original_core_word=int(g.GpuOffSequence.OriginalCoreWord),boost_delta=int(g.GpuOffSequence.BoostDelta)) if hasattr(g,'GpuOffSequence') and g.GpuOffSequence is not None else None
gpu_off = dict(profile=int(g.GpuPower.OffProfile),epoch_retired=bool(g.GpuPower.EpochRetired),requests=int(g.GpuPower.OffRequests)) if hasattr(g,'GpuPower') and g.GpuPower is not None and int(g.GpuPower.OffProfile)!=-1 else None
gpu_status = dict(profile=int(g.GpuInitialStatusHypothesis),reads=int(g.GpuInitialStatusReads)) if hasattr(g,'GpuInitialStatusHypothesis') and g.GpuInitialStatusHypothesis!=-1 else None
gpu_config = dict(low_reads=int(g.GpuConfigLowReads),high_reads=int(g.GpuConfigHighReads),high_hypothesis=int(g.GpuConfigHighHypothesis)) if hasattr(g,'GpuConfigLowResponse') and g.GpuConfigLowResponse else None
gpu_raster = bool(g.GpuRasterInitStored) if hasattr(g,'GpuRasterInitStorage') and g.GpuRasterInitStorage else None
gpu_reset = dict(steps_completed=int(g.GpuReset.StepsCompleted),command_processor_resets=int(g.GpuReset.CommandProcessorResets),gpu_resets=int(g.GpuReset.GpuResets),ring_requires_revalidation=bool(g.GpuReset.RingRequiresRevalidation)) if hasattr(g,'GpuReset') and g.GpuReset is not None else None
gpu_identity = dict(profile=int(g.GpuIdentityProfile),reads=int(g.GpuIdentityReads)) if hasattr(g,'GpuIdentityProfile') and g.GpuIdentityProfile!=-1 else None
gpu_ring = dict(steps_completed=int(g.GpuRing.StepsCompleted),request_word=int(g.GpuRing.RequestWord),base_address=int(g.GpuRing.BaseAddress),byte_length=int(g.GpuRing.ByteLength)) if hasattr(g,'GpuRing') and g.GpuRing is not None else None
gpu_id = bool(g.GpuIdInitialized) if hasattr(g,'GpuIdInitialization') and g.GpuIdInitialization else None
gpu_irq_clear = int(g.GpuInterruptClears) if hasattr(g,'GpuInterruptClear') and g.GpuInterruptClear else None
power = dict(profile=int(g.GpuPower.Profile),phase=str(g.GpuPower.Phase),request_word=int(g.GpuPower.RequestWord),status_word=int(g.GpuPower.StatusWord),enable_reads=int(g.GpuPower.EnableReads),status_reads=int(g.GpuPower.StatusReads),enable_writes=int(g.GpuPower.EnableWrites),transitions=int(g.GpuPower.Transitions)) if hasattr(g,'GpuPower') and g.GpuPower is not None else None
preparation = dict(steps_completed=int(g.GpuPreparation.StepsCompleted),complete=bool(g.GpuPreparation.Complete),original_core_word=int(g.GpuPreparation.OriginalCoreWord),boost_delta=int(g.GpuPreparation.BoostDelta)) if hasattr(g,'GpuPreparation') and g.GpuPreparation is not None else None
gfx = dict(selection=int(g.GfxPower.Selection),request=int(g.GfxPower.Request),selection_reads=int(g.GfxPower.SelectionReads),request_reads=int(g.GfxPower.RequestReads),selection_writes=int(g.GfxPower.SelectionWrites),request_writes=int(g.GfxPower.RequestWrites)) if hasattr(g,'GfxPower') and g.GfxPower is not None else None
clock = dict(profile=int(g.McuClock.Profile),phase=str(g.McuClock.Phase),mode_word=int(g.McuClock.ModeWord),force_writes=int(g.McuClock.ForceWrites),clock_reads=int(g.McuClock.ClockReads),mode_reads=int(g.McuClock.ModeReads),mode_writes=int(g.McuClock.ModeWrites),transitions=int(g.McuClock.Transitions),misc_word=int(g.McuClock.MiscWord),enabled=bool(g.McuClock.Enabled),ready=bool(g.McuClock.Ready)) if hasattr(g,'McuClock') and g.McuClock is not None else None
tempco = dict(applied=bool(g.VddfTempco.Applied),original_word=int(g.VddfTempco.OriginalWord),reduced_trim=int(g.VddfTempco.ReducedTrim)) if hasattr(g,'VddfTempco') and g.VddfTempco is not None else None
memldo = dict(steps_completed=int(g.MemLdo.StepsCompleted)) if hasattr(g,'MemLdo') and g.MemLdo is not None else None
coreldo = None
if hasattr(g,'CoreLdo') and g.CoreLdo is not None:
    coreldo=dict(applied=bool(g.CoreLdo.Applied),cache_witness=bool(g.CoreLdo.CacheWitness),
        original_word=int(g.CoreLdo.OriginalWord),expected_word=(int(g.CoreLdo.OriginalWord)&~0x3ff)|int(g.CoreLdo.ReducedTrim))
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
    fixture=fixture,controls=controls,information=information,silicon=silicon,memory=memory,hal=hal,mram=mram,buck=buck,start=start,coreldo=coreldo,memldo=memldo,status=status,prefetch=prefetch,response=response,tempco=tempco,clock=clock,gfx=gfx,preparation=preparation,power=power,gpu_irq_clear=gpu_irq_clear,gpu_id=gpu_id,gpu_ring=gpu_ring,gpu_identity=gpu_identity,gpu_reset=gpu_reset,gpu_raster=gpu_raster,gpu_config=gpu_config,gpu_status=gpu_status,gpu_off=gpu_off,gpu_off_sequence=gpu_off_sequence,gpio_config=gpio_config,gpio_idle=gpio_idle,gpio_output=gpio_output,adc_info=adc_info,adc_cal_control=adc_cal_control,adc_power=adc_power,adc_trigger=adc_trigger,adc_config=adc_config,adc_enable=adc_enable,adc_timer=adc_timer)))
