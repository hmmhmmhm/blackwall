import json
from System import Console
m = monitor.Machine
c = m['sysbus.cpu']
guards = []
for name in ('iom7.pointerProbe', 'rstgen', 'guard', 'wdt', 'guard_high', 'ppb_guard', 'iom2', 'iom4', 'iom5', 'iom7', 'guard_iom2_tail', 'guard_iom4_tail', 'guard_iom5_tail', 'guard_iom7_tail', 'xip_guard'):
    g = m['sysbus.'+name]
    guards.append(dict(name=name, accesses=int(g.AccessCount), address=int(g.LastAddress),
                       width=int(g.LastWidth), operation=str(g.LastOperation), value=int(g.LastValue)))
g = m['sysbus.guard']
def guard_node(name):return g.Rtc if name=='rtc' else m['sysbus.'+name]
if hasattr(g,'Rtc') and g.Rtc is not None:
    r=g.Rtc
    guards.append(dict(name='rtc',accesses=int(r.AccessCount),address=int(r.LastAddress),width=int(r.LastWidth),operation=str(r.LastOperation),value=int(r.LastValue)))
def uart_report(module):
    if not hasattr(g,'Uarts') or not g.Uarts.ContainsKey(module):return None
    uart=g.Uarts[module];power=g.UartPowers[module]
    return dict(module=module,base_address=int(uart.BaseAddress),irq_number=int(uart.IrqNumber),off_profile=int(power.OffProfile),off_requests=int(power.OffRequests),power_cycles=int(power.PowerCycles),power_downs=int(uart.PowerDowns),quiescent=bool(uart.Quiescent),power_profile=int(power.Profile),phase=str(power.Phase),request_word=int(power.RequestWord),status_word=int(power.StatusWord),requests=int(power.Requests),responses=int(power.Responses),reads=int(uart.Reads),writes=int(uart.Writes),power_blocks=int(uart.PowerBlocks),clock_spare_clears=int(uart.ClockSpareClears),control=int(uart.Control),virtual_baud=int(uart.VirtualBaud),tx_bytes=[int(b) for b in uart.TxBytes],clock_hypothesis_hz=24000000,tx_timing='instant-empty',interrupts_enabled=bool(uart.InterruptsEnabled),interrupt_mask=int(uart.InterruptMask),raw_interrupts=int(uart.RawInterrupts),masked_interrupts=int(uart.MaskedInterrupts),irq_level=bool(uart.IRQ.IsSet),irq_assertions=int(uart.IRQAssertions),irq_transitions=int(uart.IRQTransitions),interrupt_clears=int(uart.InterruptClears),interrupt_mask_writes=int(uart.InterruptMaskWrites),tx_completions=int(uart.TxCompletions),irq_handler_address=int(uart.IrqHandlerAddress),irq_handler_entries=int(uart.IrqHandlerEntries),irq_exception_entries=int(uart.IrqExceptionEntries),last_active_vector=int(uart.LastActiveVector),rx_dma_implemented=False,hardware_verified=False)
gpu_configured_ring_snapshot = None
if hasattr(g,'GpuRing') and g.GpuRing is not None and int(g.GpuRing.StepsCompleted)==3:
    ring_base = int(g.GpuRing.BaseAddress)
    ring_length = int(g.GpuRing.ByteLength)
    if ring_base%8==0 and ring_length%16==0 and 16<=ring_length<=65536 and 0x20000000<=ring_base<=0x20380000-ring_length:
        gpu_configured_ring_snapshot = dict(base_address=ring_base,byte_length=ring_length,
            words=[int(m.SystemBus.ReadDoubleWord(ring_base+4*i)) for i in range(ring_length//4)],
            scope='post-stop bounded host SRAM snapshot; not allocation validation or GPU execution')
gpu_ring_capture = None
if hasattr(g,'GpuIdInitialization') and g.GpuIdInitialization:
    blocked = [entry for entry in guards if entry['accesses']]
    if len(blocked)==1 and blocked[0]['address']==0x400900ec and blocked[0]['operation']=='write' and blocked[0]['width']==4:
        r4 = int(c.GetRegister(4).RawValue)
        def sram_words(address, count):
            if address % 4 or not 0x20000000 <= address <= 0x20380000-4*count:
                return None
            return [int(m.SystemBus.ReadDoubleWord(address+4*i)) for i in range(count)]
        request = blocked[0]['value']
        descriptor = sram_words(r4,8)
        tails = {}
        if descriptor is not None:
            for unit,multiplier in [('bytes',1),('words',4)]:
                length = descriptor[4]*multiplier
                if 16 <= length <= 65536 and length%4==0:
                    address = (request&~7)+length-16
                    tails[unit] = dict(hypothetical_length_bytes=length,address=address,words=sram_words(address,4))
        gpu_ring_capture = dict(descriptor_candidate_address=r4,descriptor_words=descriptor,
            request_word=request,request_low_bits=request&7,ring_candidate_address=request&~7,
            ring_prefix_words=sram_words(request&~7,16),tail_unit_hypotheses=tails,lr=int(c.GetRegister(14).RawValue),
            scope='post-abort host inspection, bounded SRAM only; inferred descriptor/ring pointers, not DMA or GPU execution')
fixture = None
if hasattr(g, 'PowerReads'):
    fixture = dict(power_mode=str(g.PowerMode), power_reads=int(g.PowerReads),
        latch_value=int(g.LatchValue), latch_reads=int(g.LatchReads), latch_writes=int(g.LatchWrites),
        hardware_verified=bool(g.HardwareVerified), power_transitions=str(g.PowerTransitions),
        latch_meaning=str(g.LatchMeaning))
watchdog = None
if 'wdt' in [item['name'] for item in guards]:
    w = m['sysbus.wdt']
    watchdog = dict(cfg=int(w.Configuration), count=int(w.ReadDoubleWord(12)),
        cfg_reads=int(w.ConfigurationReads), cfg_writes=int(w.ConfigurationWrites),
        restarts=int(w.Restarts), irq_events=int(w.InterruptEvents), pending=bool(w.InterruptPending),
        reset_due=bool(w.ResetDue), source_clock=str(w.SourceClock),reset_propagation=str(w.ResetPropagation),
        reset_gating_evaluated=bool(w.ResetGatingEvaluated),reset_allowed_by_gate=bool(w.ResetAllowedByGate),
        hardware_verified=bool(w.HardwareVerified))
reset_controller = None
if 'rstgen' in [item['name'] for item in guards]:
    r = m['sysbus.rstgen']
    reset_controller = dict(cfg=int(r.Configuration),cfg_reads=int(r.ConfigurationReads),
        cfg_writes=int(r.ConfigurationWrites),wdren=bool(r.WatchdogResetEnabled),
        propagation=str(r.ResetPropagation),hardware_verified=bool(r.HardwareVerified))
def iom_report(module):
    if module not in (2, 4, 5, 7):return None
    w=m['sysbus.iom'+str(module)];p=w.Power
    return dict(module=module,base_address=int(w.BaseAddress),irq_number=6+module,
        engine='source-derived-fifo-corrected',i2c_config_storage_only=True,
        i2c_configuration=int(w.I2CConfiguration),last_i2c_configuration=int(w.LastI2CConfiguration),i2c_configuration_writes=int(w.I2CConfigurationWrites),
        power_profile=int(p.Profile),power_phase=str(p.Phase),request_word=int(p.RequestWord),status_word=int(p.StatusWord),power_requests=int(p.Requests),power_responses=int(p.Responses),
        cq=dict(configuration=int(w.CommandQueue.Configuration),address=int(w.CommandQueue.Address),software_flags=int(w.CommandQueue.SoftwareFlags),current_index=int(w.CommandQueue.CurrentIndex),end_index=int(w.CommandQueue.EndIndex),pause_enable=int(w.CommandQueue.PauseEnable),known_flags=int(w.CommandQueue.KnownFlags),known_flags_mask=0x80ff,mock_input_levels=int(w.CommandQueue.InputLevels),effective_flags=int(w.CommandQueue.EffectiveFlags),available_flags_mask=int(w.CommandQueue.AvailableFlagsMask),unknown_external_flags_mask=(0x7f00 if w.CommandQueue.InputLevels<0 else 0),status=int(w.CommandQueue.Status),pairs=int(w.CommandQueue.Pairs),last_pair_address=int(w.CommandQueue.LastPairAddress),last_target=int(w.CommandQueue.LastTarget),last_data=int(w.CommandQueue.LastData),last_error=str(w.CommandQueue.LastError),mock_external_inputs_assumed=(w.CommandQueue.InputLevels>=0),physical_flags_verified=False,execution_scope='bounded SRAM/own IOM with explicit mock pins when set; no physical inputs/timing'),dma_trigger_storage=int(w.DmaTrigger),
        reads=int(w.Reads),writes=int(w.Writes),commands=int(w.Commands),power_downs=int(w.PowerDowns),clock_configuration=int(w.ClockConfiguration),fifo_control=int(w.FifoControl),submodule_control=int(w.SubmoduleControl),irq=bool(w.IRQ.IsSet),hardware_verified=False,peer_attached=(int(w.Module)==7),dma_execution_implemented=False,dma_and_cq_implemented=False,timing_implemented=False)

Console.WriteLine('BLACKWALL_REPORT '+json.dumps(dict(pc=int(c.PC.RawValue),
    instructions=int(c.ExecutedInstructions),
    machine_paused_before_host=globals().get('blackwall_paused_before_host',None),
    prefetch_storage=dict(initialized=bool(m['sysbus.ppb_guard'].PrefetchInitialized),
        value=int(m['sysbus.ppb_guard'].PrefetchValue) if m['sysbus.ppb_guard'].PrefetchInitialized else None,
        reads=int(m['sysbus.ppb_guard'].PrefetchReads),writes=int(m['sysbus.ppb_guard'].PrefetchWrites),
        hardware_verified=False,prefetch_timing_and_transactions="not-modeled")
        if hasattr(m['sysbus.ppb_guard'],'PrefetchStorage') and m['sysbus.ppb_guard'].PrefetchStorage else None,
    gpu_config_response=(dict(initial_status_hypothesis=int(g.GpuInitialStatusHypothesis) if g.GpuInitialStatusHypothesis!=-1 else None,initial_status_reads=int(g.GpuInitialStatusReads),initial_status_evidence='explicit-unverified-initial-state' if g.GpuInitialStatusHypothesis!=-1 else 'unknown-read-blocked',low_value=0xf4030105,low_reads=int(g.GpuConfigLowReads),high_reads=int(g.GpuConfigHighReads),high_value=int(g.GpuConfigHighHypothesis) if g.GpuConfigHighHypothesis!=-1 else None,high_evidence='explicit-unverified-hypothesis' if g.GpuConfigHighHypothesis!=-1 else 'unknown-read-blocked',trace_only=True,hardware_verified=False,implemented_gpu_features=False) if hasattr(g,'GpuConfigLowResponse') and g.GpuConfigLowResponse else None),
    gpu_raster_init_storage=(dict(stored=bool(g.GpuRasterInitStored),value=1 if g.GpuRasterInitStored else None,interpretation='opaque-observed-initial-word; rendering effect unimplemented',trace_only=True,rendering_effect_implemented=False,hardware_verified=False) if hasattr(g,'GpuRasterInitStorage') and g.GpuRasterInitStorage else None),
    gpu_initial_resets=(dict(steps_completed=int(g.GpuReset.StepsCompleted),command_processor_resets=int(g.GpuReset.CommandProcessorResets),gpu_resets=int(g.GpuReset.GpuResets),ring_requires_revalidation=bool(g.GpuReset.RingRequiresRevalidation),scope='initial quiescent control resets only; programmed ring record retained, validity unknown; no active GPU reset propagation',hardware_verified=False) if hasattr(g,'GpuReset') and g.GpuReset is not None else None),
    gpu_identity_response=(dict(profile='source-reset' if g.GpuIdentityProfile==1 else 'absent',reads=int(g.GpuIdentityReads),value=0x86362000 if g.GpuIdentityProfile==1 else 0,hardware_verified=False) if hasattr(g,'GpuIdentityProfile') and g.GpuIdentityProfile!=-1 else None),
    gpu_configured_ring_snapshot=gpu_configured_ring_snapshot,
    gpu_ring_configuration=(dict(steps_completed=int(g.GpuRing.StepsCompleted),request_word=int(g.GpuRing.RequestWord),base_address=int(g.GpuRing.BaseAddress),byte_length=int(g.GpuRing.ByteLength),effects='configuration latches only; no DMA or GPU commands',hardware_verified=False) if hasattr(g,'GpuRing') and g.GpuRing is not None else None),
    gpu_ring_capture=gpu_ring_capture,
    gpu_id_initialization=(dict(initialized=bool(g.GpuIdInitialized),semantics='assumed-initial-command-list-ID-zero-only',hardware_verified=False) if hasattr(g,'GpuIdInitialization') and g.GpuIdInitialization else None),
    gpu_interrupt_clear=(dict(clears=int(g.GpuInterruptClears),initial_irq='assumed-idle',commands_executed=0,hardware_verified=False) if hasattr(g,'GpuInterruptClear') and g.GpuInterruptClear else None),
    gpu_power_response=(dict(profile='active' if g.GpuPower.Profile==1 else 'stuck-off',phase=str(g.GpuPower.Phase),request_word=int(g.GpuPower.RequestWord),status_word=int(g.GpuPower.StatusWord),enable_reads=int(g.GpuPower.EnableReads),status_reads=int(g.GpuPower.StatusReads),enable_writes=int(g.GpuPower.EnableWrites),transitions=int(g.GpuPower.Transitions),hardware_verified=False,completion_latency='assumed-zero-at-first-status-read',effects='GPU bit18 digital response only; off requires separate option; no physical power or GPU execution') if hasattr(g,'GpuPower') and g.GpuPower is not None else None),
    adc_constant_scan=(dict(functional_scan_implemented=True,analog_conversion_implemented=False,raw_code=int(g.AdcScan.RawCode),primed=bool(g.AdcScan.Primed),scans=int(g.AdcScan.Scans),samples=int(g.AdcScan.Samples),pops=int(g.AdcScan.Pops),peeks=int(g.AdcScan.Peeks),count=int(g.AdcScan.Count),pending=int(g.AdcScan.Pending),blocked=str(g.AdcScan.Blocked),software_triggers=int(g.AdcScan.SoftwareTriggers),conversion_latency='assumed-zero',fifo_pop_count='assumed-post-pop',physical_sensor=False,irq_generation_implemented=False) if hasattr(g,'AdcScan') and g.AdcScan is not None else None),
    adc_internal_trigger=(dict(source_hz=int(g.AdcInternalTrigger.SourceHz),phase=str(g.AdcInternalTrigger.Phase),word=int(g.AdcInternalTrigger.Word) if g.AdcInternalTrigger.StartRequests else None,divider=int(g.AdcInternalTrigger.Divider),tick_limit=int(g.AdcInternalTrigger.TickLimit),start_requests=int(g.AdcInternalTrigger.StartRequests),trigger_events=int(g.AdcInternalTrigger.TriggerEvents),clock_hypothesis=True,conversion_counter_scope='simulated post-average slot results',first_interval_hypothesis='TIMERMAX ticks',adc_conversions=int(g.AdcScan.Samples) if g.AdcScan is not None else 0,fifo_generated=int(g.AdcScan.Samples) if g.AdcScan is not None else 0,adc_irq_generated=0,hardware_verified=False) if hasattr(g,'AdcInternalTrigger') and g.AdcInternalTrigger is not None else None),
    adc_enable_latch=(dict(enable_requests=int(g.AdcDisabledConfig.EnableRequests),cfg_bit_set=bool(g.AdcDisabledConfig.Enabled) if g.AdcDisabledConfig.Values.ContainsKey(0x40038000) else None,physical_adc_ready_implemented=False,adc_conversion_implemented=False,hardware_verified=False) if hasattr(g,'AdcDisabledConfig') and g.AdcDisabledConfig is not None and g.AdcDisabledConfig.EnableLatch else None),
    adc_disabled_config=(dict(scope='configuration storage only; functional scan is separate',values={hex(int(a)):int(g.AdcDisabledConfig.Values[a]) for a in g.AdcDisabledConfig.Values.Keys},reads=int(g.AdcDisabledConfig.Reads),writes=int(g.AdcDisabledConfig.Writes),power_blocks=int(g.AdcDisabledConfig.PowerBlocks),initial_values_known=bool(g.AdcDisabledConfig.SourceReset),adc_enabled=bool(g.AdcDisabledConfig.Enabled) if g.AdcDisabledConfig.Values.ContainsKey(0x40038000) else None,adc_conversion_implemented=False,hardware_verified=False) if hasattr(g,'AdcDisabledConfig') and g.AdcDisabledConfig is not None else None),
    adc_trigger_config=(dict(configured=bool(g.AdcTriggerConfigured),value=int(g.AdcTriggerConfig.Value) if g.AdcTriggerConfigured else None,reads=int(g.AdcTriggerConfig.Reads),writes=int(g.AdcTriggerConfig.Writes),power_blocks=int(g.AdcTriggerPowerBlocks),initial_value_known=False,timer_execution_implemented=bool(g.AdcInternalTrigger is not None),adc_conversion_implemented=False,hardware_verified=False) if hasattr(g,'AdcTriggerConfig') and g.AdcTriggerConfig is not None else None),
    iom2=iom_report(2),
    ioms=[iom_report(module) for module in (2, 4, 5, 7)],
    uart1=uart_report(1),
    uarts=([uart_report(int(module)) for module in g.Uarts.Keys] if hasattr(g,'Uarts') else []),
    adc_power_off_response=(dict(profile=int(g.AdcPower.OffProfile),requests=int(g.AdcPower.OffRequests),epoch_retired=bool(g.AdcPower.EpochRetired),physical_power_implemented=False) if hasattr(g,'AdcPower') and g.AdcPower is not None and g.AdcPower.OffProfile!=-1 else None),
    adc_power_response=(dict(profile=int(g.AdcPower.Profile),phase=str(g.AdcPower.Phase),request_word=int(g.AdcPower.RequestWord),status_word=int(g.AdcPower.StatusWord),requests=int(g.AdcPower.Requests),cancellations=int(g.AdcPower.Cancellations),transitions=int(g.AdcPower.Transitions),responses=int(g.AdcPower.Responses),hardware_verified=False,physical_power_implemented=False,adc_conversion_implemented=False,response_latency='assumed-zero-at-first-status-read') if hasattr(g,'AdcPower') and g.AdcPower is not None else None),
    adc_calibration_control=(dict(initial_word=int(g.AdcCalibrationControl.InitialValue),value=int(g.AdcCalibrationControl.Value),reads=int(g.AdcCalibrationControl.Reads),writes=int(g.AdcCalibrationControl.Writes),calibrated=False,calibration_execution_implemented=False,adc_conversion_implemented=False,hardware_verified=False) if hasattr(g,'AdcCalibrationControl') and g.AdcCalibrationControl is not None else None),
    sram_windows=[dict(base=address,bytes=[int(m['sysbus'].ReadByte(address+i)) for i in range(size)]) for address,size in [(537393796, 64)]],
    adc_info_zero=[dict(name=item['name'],word_reads=[int(guard_node(item['name']).AdcInfo.Reads[i]) for i in range(5)],valid_calibration=False,hardware_verified=False,profile='explicit-zero-fallback') for item in guards if hasattr(guard_node(item['name']),'AdcInfo') and guard_node(item['name']).AdcInfo is not None],
    register_context=({('r'+str(i)):int(c.GetRegister(i).RawValue) for i in range(16)} if True else None),
    stack_context=(dict(base=int(c.GetRegister(13).RawValue),words=[int(m['sysbus'].ReadDoubleWord(int(c.GetRegister(13).RawValue)+i*4)) for i in range(32)]) if True and 0x20000000<=int(c.GetRegister(13).RawValue)<=0x20380000-128 and int(c.GetRegister(13).RawValue)%4==0 else None),
    itcm_prefix=([int(m['sysbus'].ReadByte(i)) for i in range(256)] if True else None),
    gpio_output_latch=(dict(words=[int(g.GpioOutput.Words[i]) for i in range(7)],reads=int(g.GpioOutput.Reads),direct_writes=int(g.GpioOutput.DirectWrites),set_writes=int(g.GpioOutput.SetWrites),clear_writes=int(g.GpioOutput.ClearWrites),hardware_verified=False,pad_behavior_implemented=False,external_devices_implemented=False,initial_words='source-diagram-zero-assumption') if hasattr(g,'GpioOutput') and g.GpioOutput is not None else None),
    gpio_interrupt_idle=(dict(enable_words=[int(g.GpioInterrupts.EnableWords[i]) for i in range(14)],clear_requests=[int(g.GpioInterrupts.ClearRequests[i]) for i in range(14)],enable_reads=int(g.GpioInterrupts.EnableReads),enable_writes=int(g.GpioInterrupts.EnableWrites),status_reads=int(g.GpioInterrupts.StatusReads),clear_writes=int(g.GpioInterrupts.ClearWrites),hardware_verified=False,events_implemented=False,irq_generation_implemented=False,profile='explicit-initial-idle') if hasattr(g,'GpioInterrupts') and g.GpioInterrupts is not None else None),
    gpio_config=(dict(unlocked=bool(g.GpioConfig.Unlocked),key_writes=int(g.GpioConfig.KeyWrites),config_writes=int(g.GpioConfig.ConfigWrites),config_reads=int(g.GpioConfig.ConfigReads),values={hex(int(a)):int(g.GpioConfig.Values[a]) for a in g.GpioConfig.Values.Keys},hardware_verified=False,effects='guest-written configuration storage only; no pin functions, signals, IRQ or electrical behavior') if hasattr(g,'GpioConfig') and g.GpioConfig is not None else None),
    gpu_off_sequence=(dict(steps_completed=int(g.GpuOffSequence.StepsCompleted),complete=bool(g.GpuOffSequence.Complete),original_core_word=int(g.GpuOffSequence.OriginalCoreWord),boost_delta=int(g.GpuOffSequence.BoostDelta),hardware_verified=False,effects='ordered digital fields only; no analog settling or GPU re-enable') if hasattr(g,'GpuOffSequence') and g.GpuOffSequence is not None else None),
    gpu_power_off_response=(dict(profile=int(g.GpuPower.OffProfile),requests=int(g.GpuPower.OffRequests),epoch_retired=bool(g.GpuPower.EpochRetired),re_enable_supported=False,retention_verified=False,hardware_verified=False) if hasattr(g,'GpuPower') and g.GpuPower is not None and int(g.GpuPower.OffProfile)!=-1 else None),
    gpu_power_preparation=(dict(steps_completed=int(g.GpuPreparation.StepsCompleted),complete=bool(g.GpuPreparation.Complete),original_core_word=int(g.GpuPreparation.OriginalCoreWord),boost_delta=int(g.GpuPreparation.BoostDelta),hardware_verified=False,effects='ordered fields only; no physical rails, settling, power or GPU engine') if hasattr(g,'GpuPreparation') and g.GpuPreparation is not None else None),
    gfx_power_storage=(dict(selection=int(g.GfxPower.Selection),request=int(g.GfxPower.Request),selection_reads=int(g.GfxPower.SelectionReads),request_reads=int(g.GfxPower.RequestReads),selection_writes=int(g.GfxPower.SelectionWrites),request_writes=int(g.GfxPower.RequestWrites),hardware_verified=False,effects='field storage only; no GPU execution, voltage, frequency or settling model') if hasattr(g,'GfxPower') and g.GfxPower is not None else None),
    chip_info=(dict(profile='source-reset-zero-ids',registers=[dict(address=hex(int(a)),value=int(g.ChipInfo.GetValue(a)),reads=int(g.ChipInfo.GetReads(a))) for a in g.ChipInfo.Addresses],unique_ids='synthetic-zero-not-device-identifiers',revision_source='shared-chip-revision-fixture',jedec_implemented=bool(g.ChipInfo.JedecMockEnabled),jedec_mock=(dict(part=int(g.ChipInfo.JedecMockPart),cid=int(g.ChipInfo.JedecMockCid),actual_device_verified=False) if g.ChipInfo.JedecMockEnabled else None),hardware_verified=False,source_reset_is_device_state=False) if hasattr(g,'ChipInfo') and g.ChipInfo is not None else None),
    rtc=(dict(profile='epoch2000-100hz',initial_epoch='2000-01-01T00:00:00.00',virtual_counter_hz=100,virtual_date=str(g.Rtc.VirtualDate),control=int(g.Rtc.Control),reads=int(g.Rtc.Reads),writes=int(g.Rtc.Writes),commits=int(g.Rtc.Commits),late_reads=int(g.Rtc.LateReads),write_pending=bool(g.Rtc.WritePending),pair_pending=bool(g.Rtc.PairPending),irq=bool(g.Rtc.IRQ.IsSet),counter_write_profile=('hal-low-upper' if g.Rtc.CounterWritesProfile else 'unsupported'),last_error=str(g.Rtc.LastError),hardware_verified=False,physical_oscillator_verified=False,century_rollover_implemented=False,read_window_assumption='10ms virtual elapsed with held upper',write_latency='staged lower; synchronous validated upper commit') if hasattr(g,'Rtc') and g.Rtc is not None else None),
    rtc_osel_storage=(dict(initial_request=int(g.RtcOsel.InitialValue),request_word=int(g.RtcOsel.Value),reads=int(g.RtcOsel.Reads),writes=int(g.RtcOsel.Writes),effective_source=None,oscillator_implemented=False,rtc_time_implemented=False,silicon_revision_effects_implemented=False,hardware_verified=False,profile='explicit-request-latch-only') if hasattr(g,'RtcOsel') and g.RtcOsel is not None else None),
    mcu_clock_response=(dict(profile=('nominal','hfrc2-unready','no-ack','denied')[int(g.McuClock.Profile)],phase=str(g.McuClock.Phase),
        mode_word=int(g.McuClock.ModeWord),misc_word=int(g.McuClock.MiscWord),hfrc_force_control=bool(g.McuClock.HfrcForceControl),hfrc_forced=bool(g.McuClock.HfrcForced),hfrc2_enabled=bool(g.McuClock.Enabled),hfrc2_ready=bool(g.McuClock.Ready),
        force_writes=int(g.McuClock.ForceWrites),clock_reads=int(g.McuClock.ClockReads),mode_reads=int(g.McuClock.ModeReads),
        mode_writes=int(g.McuClock.ModeWrites),transitions=int(g.McuClock.Transitions),hardware_verified=False,completion_latency='assumed-zero')
        if hasattr(g,'McuClock') and g.McuClock is not None else None),
    buck_response=(dict(profile='active' if g.BuckResponse==3 else 'stuck-off',phase=str(g.BuckResponsePhase),reads=int(g.BuckResponseReads),
        transitions=int(g.BuckResponseTransitions),hardware_verified=False,completion_latency='assumed-zero-after-setup')
        if hasattr(g,'BuckResponse') and g.BuckResponse!=-1 else None),
    vddf_tempco_storage=(dict(applied=bool(g.VddfTempco.Applied),original_word=int(g.VddfTempco.OriginalWord),
        reduced_trim=int(g.VddfTempco.ReducedTrim),hardware_verified=False) if hasattr(g,'VddfTempco') and g.VddfTempco is not None else None),
    coherent_dcache=(dict(enabled=bool(system_control.DataCache.Enabled),selected=bool(system_control.DataCache.Selected),
        selector_reads=int(system_control.DataCache.SelectorReads),selector_writes=int(system_control.DataCache.SelectorWrites),
        geometry_reads=int(system_control.DataCache.GeometryReads),initialized_lines=int(system_control.DataCache.InitializedLines),
        invalidate_set_way=int(system_control.DataCache.Invalidations),clean_set_way=int(system_control.DataCache.Cleans),
        clean_invalidate_set_way=int(system_control.DataCache.CleanInvalidations),ccsidr=0xf03fe019,hardware_verified=False)
        if system_control.DataCache is not None else None),
    system_control=dict(functional_icache=bool(system_control.FunctionalICache),enabled=bool(system_control.ICacheEnabled),
        invalidations=int(system_control.Invalidations),ccr_reads=int(system_control.CcrReads),ccr_writes=int(system_control.CcrWrites),
        violations=int(system_control.Violations),operation=str(system_control.LastOperation),address=int(system_control.LastAddress),
        width=int(system_control.LastWidth),value=int(system_control.LastValue),pc=int(system_control.LastPC),hardware_verified=False,
        cache_latency_eviction_and_power="not-modeled"),
    memory_policy=dict(violations=int(memory_policy.Violations),operation=str(memory_policy.LastOperation),
        address=int(memory_policy.LastAddress),width=int(memory_policy.LastWidth),pc=int(memory_policy.LastPC),
        written_bytes=int(memory_policy.WrittenBytes)), guards=guards, startup_fixture=fixture, watchdog=watchdog,
    reset_controller=reset_controller,
    buck_status_fixture=dict(value=int(g.BuckStatusFixture)<<4,reads=int(g.BuckStatusReads),budget=1,
        other_status_fields="assumed zero",hardware_verified=False,analog_transitions_and_timing="not-modeled")
        if hasattr(g,'BuckStatusFixture') and g.BuckStatusFixture != -1 else None,
    memldo_setup=dict(steps_completed=int(g.MemLdo.StepsCompleted),hardware_verified=False,
        effects="ordered field storage only; analog power and readiness unprovided")
        if hasattr(g,'MemLdo') and g.MemLdo is not None else None,
    coreldo_reduction=dict(applied=bool(g.CoreLdo.Applied),original_word=int(g.CoreLdo.OriginalWord),
        reduced_trim=int(g.CoreLdo.ReducedTrim),cache_witness=bool(g.CoreLdo.CacheWitness),hardware_verified=False,
        effects="one field reduction only; voltage and real calibration not modeled") if hasattr(g,'CoreLdo') and g.CoreLdo is not None else None,
    buck_start=dict(steps_completed=int(g.BuckStart.StepsCompleted),enable_requested=bool(g.BuckStart.EnableRequested),
        hardware_verified=False,power_ready_feedback="automatic readiness unprovided; optional single diagnostic sample reported separately",registers={
        hex(int(a)):dict(value=int(g.BuckStart.Registers[a].Value),reads=int(g.BuckStart.Registers[a].Reads),writes=int(g.BuckStart.Registers[a].Writes))
        for a in g.BuckStart.Registers.Keys}) if hasattr(g,'BuckStart') and g.BuckStart is not None else None,
    buck_override=dict(steps_completed=int(g.BuckOverrideStep),sequence_length=10,complete=bool(g.BuckOverrideComplete),
        hardware_verified=False,effects="ordered VRCTRL storage only; voltage/switching/deep-sleep not modeled")
        if hasattr(g,'BuckOverrideStorage') and g.BuckOverrideStorage else None,
    mram_control=dict(initial=2,value=int(g.MramValue),reads=int(g.MramReads),writes=int(g.MramWrites),
        hardware_verified=False,effects="storage only; MRAM wakeup/latency/power/recall/contents not modeled")
        if hasattr(g,'MramControlStorage') and g.MramControlStorage else None,
    hal_storage=dict(hardware_verified=False,valid_calibration=False,
        effects="storage only; clocks/analog voltage/TON/switching/clock-mux recovery not modeled",
        catalog_sha256=str(g.HalStorage.TrimCatalogSha256),registers={
        hex(int(address)):dict(value=int(g.HalStorage.Registers[address].Value),
            reads=int(g.HalStorage.Registers[address].Reads),writes=int(g.HalStorage.Registers[address].Writes))
        for address in g.HalStorage.Registers.Keys}) if hasattr(g,'HalStorage') and g.HalStorage is not None else None,
    memory_startup=dict(hardware_verified=False,
        transitions="one ROM disable with zero latency; other power/sleep/retention effects not modeled",
        rom_disables=int(g.MemoryStartup.RomDisables),registers={
        hex(int(address)):dict(value=int(g.MemoryStartup.Registers[address].Value),
            reads=int(g.MemoryStartup.Registers[address].Reads),writes=int(g.MemoryStartup.Registers[address].Writes))
        for address in g.MemoryStartup.Registers.Keys}) if hasattr(g,'MemoryStartup') and g.MemoryStartup is not None else None,
    silicon=dict(revision=int(g.ChipRevision),revision_reads=int(g.ChipRevisionReads),
        acrg_value=int(g.AcrgValue),acrg_reads=int(g.AcrgReads),acrg_writes=int(g.AcrgWrites),
        vrctrl_value=int(g.VrctrlValue),vrctrl_reads=int(g.VrctrlReads),vrctrl_writes=int(g.VrctrlWrites),
        analog_power=str(g.AnalogPower),hardware_verified=bool(g.HardwareVerified))
        if hasattr(g,'ChipRevision') and (g.ChipRevision != -1 or g.SpotStorage) else None,
    information=[dict(name=item['name'],source=str(guard_node(item['name']).ShadowInfo1),
        metadata=str(guard_node(item['name']).Info1Metadata),
        shadow_reads=int(guard_node(item['name']).ShadowReads),
        tracker_reads=int(guard_node(item['name']).TrackerReads),
        revision_reads=int(guard_node(item['name']).TrimRevisionReads),
        ft1_reads=int(guard_node(item['name']).Ft1Reads),
        valid_calibration=bool(guard_node(item['name']).ValidCalibration)) for item in guards
        if hasattr(guard_node(item['name']), 'ShadowInfo1') and
        (guard_node(item['name']).ShadowInfo1 != 'none' or guard_node(item['name']).Info1Metadata != 'none')],
    controls=[dict(name=name,
        device_reads=int(m['sysbus.'+name].DevicePowerReads), device_writes=int(m['sysbus.'+name].DevicePowerWrites),
        debug_reads=int(m['sysbus.'+name].DebugReads), debug_writes=int(m['sysbus.'+name].DebugWrites),
        core_reads=int(m['sysbus.'+name].CorePowerReads), core_writes=int(m['sysbus.'+name].CorePowerWrites),
        wic_reads=int(m['sysbus.'+name].WicReads), wic_writes=int(m['sysbus.'+name].WicWrites),
        wic_value=int(m['sysbus.'+name].WicValue)) for name in ('guard','ppb_guard')
        if hasattr(m['sysbus.'+name], 'StartupControls') and m['sysbus.'+name].StartupControls])))
