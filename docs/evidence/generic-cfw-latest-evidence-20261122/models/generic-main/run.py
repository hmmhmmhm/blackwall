# Runs inside Renode's IronPython monitor. Extra PC observation is opt-in.
import json
import os
import time
import clr
from System import Console
from Antmicro.Renode.Core import EmulationManager
from Antmicro.Renode.Time import TimeInterval
from Antmicro.Renode.Utilities import TypeManager
clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallMemoryPolicy').Assembly)
from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallMemoryPolicy, BlackwallSystemControl, BlackwallExecutionObserver
m = monitor.Machine
cpu = m['sysbus.cpu']
with open('/work/runtime.json') as f:
    options = json.load(f)
memory_policy = BlackwallMemoryPolicy(m, cpu, m['sysbus.main'], m['sysbus.itcm'], os.path.getsize('/work/main.bin'))
if options['entry'] == 'boot-reset':
    memory_policy.BindBootImage(m['sysbus.boot'], os.path.getsize('/work/boot.bin'))
memory_policy.Attach()
system_control = BlackwallSystemControl(m, cpu, m['sysbus.nvic'], True, True, True)
system_control.Attach()
# The fixture models retained external NOR across controller power-down. This
# opt-in hypothesis is not a claim about physical glasses.
m['sysbus.guard'].Mspi1Config.AttachRetentionPower(m['sysbus.guard'].Mspi1Power)
e = EmulationManager.Instance.CurrentEmulation
started = time.time()
wall_seconds = int(options['wall_seconds'])
virtual_seconds = options.get('virtual_seconds')
entry_observer = None
if options.get('entry_observer', True):
    try:
        entry_observer = BlackwallExecutionObserver(cpu, 8)
        if options['entry'] == 'boot-reset':
            entry_observer.AddPoint('boot-reset', int(options['boot_reset']) & ~1)
            entry_observer.CaptureCpuContext('boot-reset')
        entry_observer.AddPoint('main-reset', int(options['main_reset']) & ~1)
        entry_observer.CaptureCpuContext('main-reset')
    except Exception as error:
        # This block runs before StartAll; no conclusion is made for failures
        # outside this specifically instrumented setup boundary.
        with open('/work-output/pre-start-error.json', 'w') as f:
            json.dump(dict(stage='observer-setup', error=str(error)), f)
        raise
virtual_limit = (int(virtual_seconds) * 1000 * int(TimeInterval.TicksPerMillisecond)) if virtual_seconds is not None else None
precise_timer = None
if options.get('precise_input_start', False):
    clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallPreciseStart').Assembly)
    from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallPreciseStart
    precise_timer = BlackwallPreciseStart(m, int(virtual_seconds) * 1000)
imu_feature_observer = None
if options.get('imu_feature_observer_pc') is not None:
    try:
        from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallImuFeatureObserver
        imu_feature_observer = BlackwallImuFeatureObserver(m, cpu, int(options['imu_feature_observer_pc']))
    except Exception as error:
        with open('/work-output/pre-start-error.json', 'w') as f:
            json.dump(dict(stage='observer-setup', error=str(error)), f)
        raise
e.StartAll()
samples = []
next_sample = started
while not m.IsPaused and not cpu.IsHalted and not m['sysbus.nvic'].Lockup.IsSet and time.time() - started < wall_seconds:
    if virtual_limit is not None and int(m.ElapsedVirtualTime.TimeElapsed.Ticks) >= virtual_limit:
        break
    now = time.time()
    if now >= next_sample:
        samples.append(dict(elapsed_seconds=round(now - started, 3), pc=int(cpu.PC.RawValue),
                            instructions=int(cpu.ExecutedInstructions),
                            virtual_ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)))
        next_sample = now + 1.0
    time.sleep(0.1)
timer_fired = bool(precise_timer and precise_timer.Fired)
paused_by_guest = bool(m.IsPaused and not timer_fired)
e.PauseAll()
if precise_timer is not None:
    precise_timer.Cancel()
precise_ready = (precise_timer is None or (timer_fired and int(precise_timer.FiredAt) == virtual_limit
                 and int(m.ElapsedVirtualTime.TimeElapsed.Ticks) == virtual_limit))
guard_names = ('iom7.pointerProbe', 'rstgen', 'wdt', 'guard', 'guard_high', 'ppb_guard', 'iom2', 'iom4', 'iom5', 'iom6', 'iom7',
               'guard_iom2_tail', 'guard_iom4_tail', 'guard_iom5_tail', 'guard_iom6_tail',
               'guard_iom7_tail', 'xip_guard', 'guard_mram_tail')
if precise_timer is not None:
    rtc_before = m['sysbus.guard'].Rtc
    gpu_before = m['sysbus.guard'].GpuCommandDevice
    startup_fault = (any(int(m['sysbus.' + name].AccessCount) for name in guard_names)
                     or (rtc_before is not None and int(rtc_before.AccessCount))
                     or int(memory_policy.Violations) or int(system_control.Violations)
                     or int(gpu_before.Rejections) or bool(str(gpu_before.Fault))
                     or int(m.SystemBus.ReadDoubleWord(0xe000ed28))
                     or int(m.SystemBus.ReadDoubleWord(0xe000ed2c)))
    precise_ready = bool(precise_ready and not startup_fault)
device_touch = None
if options.get('device_touch_screen', False):
    if paused_by_guest or cpu.IsHalted or m['sysbus.nvic'].Lockup.IsSet or virtual_limit is None or int(m.ElapsedVirtualTime.TimeElapsed.Ticks) < virtual_limit or not precise_ready:
        device_touch = dict(attempted=False, error='Startup did not reach the requested virtual limit')
    else:
        try:
            execfile('/work/device-touch.py')
            device_touch = run_device_touch(m, cpu, e, clr, TypeManager, time)
        except Exception as scenario_error:
            device_touch = dict(attempted=False, error=str(scenario_error))
elapsed_ticks = int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
lockup = bool(m['sysbus.nvic'].Lockup.IsSet)
stop_reason = ('cpu-lockup' if lockup else 'machine-stopped' if paused_by_guest or cpu.IsHalted else
               'virtual-limit' if virtual_limit is not None and elapsed_ticks >= virtual_limit else 'host-limit')
result = dict(instructions=int(cpu.ExecutedInstructions), pc=int(cpu.PC.RawValue),
              paused=paused_by_guest, halted=bool(cpu.IsHalted), lockup=lockup,
              virtual_ticks=elapsed_ticks, samples=samples, stop_reason=stop_reason,
              virtual_limit_requested=virtual_limit is not None)
result['registers'] = [int(cpu.GetRegister(i).RawValue) for i in range(16)]
if imu_feature_observer is not None:
    count = int(imu_feature_observer.Matches)
    error = str(imu_feature_observer.Error)
    saved = False
    if count == 1 and imu_feature_observer.Data is not None and not error:
        try:
            from System.IO import File
            File.WriteAllBytes('/work-output/imu-feature-observed.bin', imu_feature_observer.Data)
            saved = True
        except Exception as export_error:
            error = str(export_error)
    result['imu_feature_observation'] = dict(matches=count, address=int(imu_feature_observer.Address),
                                              captured=saved, error=error)
if device_touch is not None:
    result['device_touch_scenario'] = device_touch
if precise_timer is not None:
    result['precise_input_timer'] = dict(fired=timer_fired, fired_ticks=int(precise_timer.FiredAt),
                                         target_ticks=virtual_limit, ready=precise_ready)
if entry_observer is not None:
    points = list(entry_observer.Points)
    main_point = next(point for point in points if str(point.Label) == 'main-reset')
    context = main_point.Context
    result['entry_observation'] = dict(main_reset_hits=int(main_point.Hits), main_first=int(main_point.FirstSequence),
        dropped_events=int(entry_observer.DroppedEvents),
        context=None if context is None else dict(pc=int(context.PC), sp=int(context.SP),
            vector_table=int(context.VectorTableOffset), xpsr=int(context.Xpsr)))
    if options['entry'] == 'boot-reset':
        boot_point = next(point for point in points if str(point.Label) == 'boot-reset')
        boot_context = boot_point.Context
        result['entry_observation'].update(boot_reset_hits=int(boot_point.Hits), boot_first=int(boot_point.FirstSequence),
            boot_context=None if boot_context is None else dict(pc=int(boot_context.PC), sp=int(boot_context.SP),
                vector_table=int(boot_context.VectorTableOffset), xpsr=int(boot_context.Xpsr)))
guards = []
for name in guard_names:
    node = m['sysbus.' + name]
    if int(node.AccessCount):
        guards.append(dict(name=name, accesses=int(node.AccessCount), address=int(node.LastAddress),
                           operation=str(node.LastOperation), value=int(node.LastValue)))
result['unhandled_accesses'] = guards
# Read modeled IMU state only after the machine is paused. These values are
# observations, not proof that the last transfer caused an IOM fault.
try:
    imu = m['sysbus.iom4.imu_fifo'].StartupPeer
    patch = imu.Patch
    result['imu_diagnostic'] = dict(last_write_hex=str(imu.LastWriteHex), ireg_address=int(imu.IregAddress),
        feature_bytes=None if patch is None else int(patch.FeatureBytes),
        dispatcher_bytes=None if patch is None else int(patch.DispatcherBytes),
        key_bytes=None if patch is None else int(patch.KeyBytes),
        loaded=None if patch is None else bool(patch.Loaded))
except Exception as diagnostic_error:
    result['imu_diagnostic'] = dict(available=False, error=str(diagnostic_error))
rtc = m['sysbus.guard'].Rtc
if rtc is not None:
    result['rtc'] = dict(commits=int(rtc.Commits), writes=int(rtc.Writes),
                         last_error=str(rtc.LastError), date=str(rtc.VirtualDate))
if rtc is not None and int(rtc.AccessCount):
    guards.append(dict(name='rtc', accesses=int(rtc.AccessCount), address=int(rtc.LastAddress),
                       operation=str(rtc.LastOperation), value=int(rtc.LastValue), error=str(rtc.LastError)))
result['memory_policy_violations'] = int(memory_policy.Violations)
result['system_control'] = dict(violations=int(system_control.Violations),
    address=int(system_control.LastAddress), pc=int(system_control.LastPC),
    operation=str(system_control.LastOperation), width=int(system_control.LastWidth),
    value=int(system_control.LastValue))
result['cpu_faults'] = dict(cfsr=int(m.SystemBus.ReadDoubleWord(0xe000ed28)),
                            hfsr=int(m.SystemBus.ReadDoubleWord(0xe000ed2c)))
gpu = m['sysbus.guard'].GpuCommandDevice
result['display'] = dict(has_detail=bool(gpu.CompleteScreenHasDetail),
    captures=int(gpu.CompleteScreenCaptures), nonzero=int(gpu.CompleteScreenNonzero),
    rejections=int(gpu.Rejections), fault=str(gpu.Fault), draws=int(gpu.Draws))
if options.get('device_touch_screen', False):
    from System.IO import File
    result['display']['initial_packing_batch_counts'] = [int(x) for x in gpu.InitialPackingBatchCounts]
    result['display']['initial_packing_overflow'] = bool(gpu.InitialPackingOverflow)
    for label in ('FirstPacked', 'FirstDetailed'):
        frame, guest = getattr(gpu, label + 'Frame', None), getattr(gpu, label + 'Guest', None)
        if frame is not None and guest is not None:
            File.WriteAllBytes('/work-output/' + label + '-frame.bin', frame)
            File.WriteAllBytes('/work-output/' + label + '-guest.bin', guest)
            result['display'][label] = dict(index=int(getattr(gpu, label + 'Index')),
                                            packing_submits_in_batch=int(getattr(gpu, label + 'Batches')))
if result['display']['has_detail']:
    from System.IO import File
    File.WriteAllBytes('/work-output/screen.bin', gpu.CompleteScreenFrameBytes)
    # The display model copied the source earlier; this is the same address at
    # the paused checkpoint. A mismatch remains inconclusive, never a match.
    address = int(gpu.CompleteScreenAddress)
    result['display']['guest_address'] = address
    result['display']['guest_snapshot'] = False
    if 0x20000000 <= address and address + 576 * 288 <= 0x20380000:
        try:
            File.WriteAllBytes('/work-output/screen-sram.bin', m.SystemBus.ReadBytes(address, 576 * 288, True))
            result['display']['guest_snapshot'] = True
        except Exception as snapshot_error:
            result['display']['guest_snapshot_error'] = str(snapshot_error)
guard = m['sysbus.guard']
# Device state only; this does not inject touch, UART data or change guest state.
try:
    gpio = guard.GpioInterrupts
    uart0 = guard.Uarts[0]
    pad_address = 0x4001006c
    result['input_readiness'] = dict(
        touch_pin=27, touch_pin_high=bool(gpio.Pin27High),
        gpio_enable_words=[int(word) for word in gpio.EnableWords],
        touch_pad=int(guard.GpioConfig.Values[pad_address]) if guard.GpioConfig.Values.ContainsKey(pad_address) else None,
        uart0_power=str(guard.UartPowers[0].Phase),
        uart0_tx_transfers=int(uart0.DmaTx.Transfers.Count) if uart0.DmaTx is not None else None,
        uart0_rx_pending=int(uart0.RxPending),
        stimulus_attempted=bool(device_touch and device_touch.get('attempted')),
        stimulus_injected=bool(device_touch and device_touch.get('accepted')))
except Exception as readiness_error:
    result['input_readiness'] = dict(available=False, error=str(readiness_error),
        stimulus_attempted=bool(device_touch and device_touch.get('attempted')),
        stimulus_injected=bool(device_touch and device_touch.get('accepted')))
# Observe existing UART buffers only: no new PC hook, data injection, or guest
# modification. A missing marker is inconclusive if a buffer was reset/truncated.
result['uart_markers'] = []
for uart_module in guard.Uarts.Keys:
    device = guard.Uarts[uart_module]
    captured = ''.join(chr(int(value)) for value in device.TxBytes)
    result['uart_markers'].append(dict(module=int(uart_module), captured_bytes=len(captured),
        go_to_app='GO TO APP' in captured,
        capture_truncated=bool(getattr(device, 'TxHistoryTruncated', False))))
link = guard.Em9305Reset
peer = m['sysbus.iom6'].SpiWordTransfer.Peer
result['controller'] = dict(phase=str(link.Phase), last_read_pc=int(link.LastReadPc),
                            peer_state=str(peer.State), commands=int(peer.CommandsAccepted),
                            replies=int(peer.Replies), ready_level=int(peer.ReadyLevel),
                            cs_known=bool(peer.CsKnown), cs_high=bool(peer.CsHigh),
                            command_limit=int(peer.CommandLimit))
if hasattr(peer, 'LocalVersionCommands'):
    result['controller']['local_version_commands'] = int(peer.LocalVersionCommands)
    result['controller']['local_version_replies'] = int(peer.LocalVersionReplies)
candidate_address = int(cpu.GetRegister(10).RawValue)
candidate_length = int(cpu.GetRegister(8).RawValue)
if 0 < candidate_length <= 256 and 0x20000000 <= candidate_address <= 0x20380000 - candidate_length:
    result['controller']['register_buffer_candidate'] = dict(address=candidate_address,
        length=candidate_length,
        bytes_hex=''.join('{0:02x}'.format(int(b)) for b in m.SystemBus.ReadBytes(candidate_address, candidate_length, True)))
result['power_at_stop'] = dict(buck_phase=str(guard.BuckResponsePhase),
    uarts=[dict(module=int(module), phase=str(guard.UartPowers[module].Phase),
                request=int(guard.UartPowers[module].RequestWord), status=int(guard.UartPowers[module].StatusWord),
                quiescent=bool(guard.Uarts[module].Quiescent)) for module in guard.UartPowers.Keys],
    ioms=[dict(module=int(module), phase=str(guard.IomPowers[module].Phase),
               request=int(guard.IomPowers[module].RequestWord), status=int(guard.IomPowers[module].StatusWord),
               can_shutdown=bool(guard.IomPowers[module].CanShutdown())) for module in guard.IomPowers.Keys],
    gpu_request=int(guard.GpuPower.RequestWord), adc_request=int(guard.AdcPower.RequestWord),
    other=[dict(name=name, phase=str(getattr(guard,name).Phase), request=int(getattr(guard,name).RequestWord),
                status=int(getattr(guard,name).StatusWord), can_shutdown=bool(getattr(guard,name).CanShutdown()))
           for name in ('Mspi0Power', 'Mspi1Power', 'OtpPower', 'CryptoPower') if getattr(guard,name) is not None])
with open('/work-output/observation.json', 'w') as f:
    json.dump(result, f)
Console.WriteLine('BLACKWALL_OBSERVATION ' + json.dumps(result))
