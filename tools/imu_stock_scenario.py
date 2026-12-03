"""Run and independently audit a fresh stock24 natural IMU-consumption pair.

Firmware and captures are kept under the caller's private Blackwall output.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path.home() / 'Library/Application Support/Blackwall'
PULSE = ROOT / 'tools/renode-imu-int1-gpio.cs'
OBSERVER = ROOT / 'tools/renode-touch-input-observer.cs'
PULSE_SHA = 'f9567733b8a6b48bfaff49c4140fc4a8961625fc7e92140cdc80fcfbe22dfebf'
OBSERVER_SHA = 'd97f518885de6179543614650815494b29289cb2d7dbb571964e84f39dba4a7a'
GATE = 0x200774f4
RING = 0x20066640
WATCHES = [[300, 0x4fc90e], [301, 0x4c615e], [302, 0x4c6196], [303, 0x4c38b0],
           [304, 0x4c3ad0], [305, 0x4c4c6c], [306, 0x4c5fd8], [307, 0x4c4908],
           [308, 0x4c4a04], [309, 0x555388]]

SRAM_BASE = 0x20000000
SRAM_SIZE = 0x380000
INITIAL_BOOT_US = 20_087_500
GUARDS = (
    'rstgen','guard','wdt','guard_high','ppb_guard','iom2','iom4','iom5','iom6','iom7',
    'guard_iom2_tail','guard_iom4_tail','guard_iom5_tail','guard_iom6_tail','guard_iom7_tail',
    'xip_guard','guard_mram_tail',
)
CPU_STATE = ('registers', 'instructions', 'ticks', 'pc')
SOURCE_COMPONENTS = ('strict.cs', 'board.repl', 'probe.resc', 'run.py')


def derive_boot_runtime(stock):
    """Replace only the wall-clock-polled initial gate in the stock runtime."""
    start = stock.index('start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)\n')
    end = stock.index('wire=dict(', start)
    initial = f"""from Antmicro.Renode.Time import TimeInterval
start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds({INITIAL_BOOT_US}))
m.Pause()
initial_stop=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
Console.WriteLine('BLACKWALL_IMU_BOOT_STOP '+json.dumps(dict(start=start,stop=initial_stop)))
"""
    result = stock[:start] + initial + stock[end:]
    anchor = ' if not clean() or g.UartPowers[0].Phase'
    if result.count(anchor) != 1:
        raise ValueError('Expected one original touch readiness gate')
    return result.replace(anchor,
        f" if initial_stop-start!={INITIAL_BOOT_US * 1000} or cpu.IsHalted or not m.IsPaused:"
        "raise Exception('initial virtual boot interval did not complete')\n" + anchor, 1)


POST = r'''
try:
    from System import Array, Byte, Func
    from Antmicro.Renode.Utilities import TypeManager
    clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallImuInt1Gpio').Assembly)
    from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallImuInt1Gpio, BlackwallTouchInputObserver
    spec=json.loads(File.ReadAllText('/work/imu-stock-profile.json'))
    transport=m['sysbus.iom4.imu_fifo'];fifo=transport.RawFifo;threshold=transport.Threshold
    gpio=g.GpioInterrupts;gpu=g.GpuCommandDevice;board=g
    sink=BlackwallImuInt1Gpio(m,g,int(transport.StartupPeer.Int1Config2Value));threshold.IRQ.Connect(sink,0)
    trace=BlackwallTouchInputObserver(m,cpu,0x2007764c)
    for tag,address in spec['watches']:trace.Watch(tag,address)
    def regs(): return [int(cpu.GetRegister(n).RawValue) for n in range(16)]
    def state():
        return dict(ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks),instructions=int(cpu.ExecutedInstructions),
            registers=regs(),pc=int(cpu.PC.RawValue),gate=int(bus.ReadDoubleWord(spec['gate'])),
            ring=[int(bus.ReadDoubleWord(spec['ring']+4*k)) for k in range(3)],
            frame_bytes=int(fifo.FrameBytes),ready=bool(transport.Configuration.Ready),
            watermark=int(threshold.WatermarkPackets),interrupt_enabled=bool(threshold.InterruptEnabled),
            packets=int(fifo.PacketCount),enqueued=int(fifo.PacketsEnqueued),consumed=int(fifo.PacketsConsumed),
            read_bytes=int(fifo.ReadBytes),transactions=int(transport.TransactionsCompleted),
            threshold_events=int(threshold.EventsRaised),threshold_clears=int(threshold.StatusClears),
            threshold_pending=bool(threshold.Pending),gpio_edges=int(gpio.Pin38RisingEdges),
            gpio_pending=bool(gpio.Pending38),gpio_irq=bool(gpio.IRQ38.IsSet),pin_high=bool(sink.PinHigh),
            source_high=bool(sink.High),accepted_transitions=int(sink.AcceptedTransitions),
            rejected_transitions=int(sink.RejectedTransitions),pin_config=int(g.GpioConfig.Values[0x40010098]),
            int1=int(transport.StartupPeer.Int1Config2Value),frames=int(gpu.CompleteScreenCaptures),
            gpu_fault=str(gpu.Fault),gpu_rejections=int(gpu.Rejections),halted=bool(cpu.IsHalted))
    def clean():
        return policy.Violations==0 and system_control.Violations==0 and all(m['sysbus.'+n].AccessCount==0 for n in
            ('rstgen','guard','wdt','guard_high','ppb_guard','iom2','iom4','iom5','iom6','iom7',
             'guard_iom2_tail','guard_iom4_tail','guard_iom5_tail','guard_iom6_tail','guard_iom7_tail','xip_guard','guard_mram_tail'))
    before=state()
    File.WriteAllBytes('/work-output/imu-before-sram.bin',bus.ReadBytes(0x20000000,0x380000,True))
    ready=(before['gate']==1 and before['ring']==[0,0,0] and before['ready'] and before['frame_bytes']==32
        and before['watermark']==10 and before['interrupt_enabled'] and before['pin_config']==0x93
        and (before['int1']&7)==1 and before['frames']>=1 and clean())
    if not ready: raise ValueError('Natural stock IMU readiness gate did not match before input')
    accepted=[]
    if spec['mode']=='input':
        for seed in range(10):
            packet=[0xe0,0x1f]+[(seed+k)&255 for k in range(12)]+list(range(0x11,0x1a))+[0x21,0x22,0x23,0x24,0x25,0x26,0x21,0x34+seed,0x12]
            accepted.append(bool(fifo.TryEnqueueFrame(Array[Byte](packet))))
    injected=state()
    File.WriteAllBytes('/work-output/imu-after-enqueue-sram.bin',bus.ReadBytes(0x20000000,0x380000,True))
    samples=[]
    for n in range(20):
        def pause_window(): m.Pause(); return True
        timer=BlackwallRuntimeInputDelay(m,5,Func[bool](pause_window))
        EmulationManager.Instance.CurrentEmulation.StartAll();deadline=time.time()+60
        while not timer.Accepted and time.time()<deadline:
            if cpu.IsHalted or (m.IsPaused and not timer.Fired): break
            time.sleep(0.002)
        m.Pause()
        if not timer.Accepted: raise ValueError('Equal 5 ms observation slice did not complete')
        if not clean(): raise ValueError('Observation crossed a protected guard')
        samples.append(state())
    after=state()
    value=dict(schema=1,mode=spec['mode'],hardware_accessed=False,guest_writes=False,ready=ready,
        before=before,injected=injected,after=after,accepted=accepted,samples=samples,
        rows=[[int(v) for v in row] for row in trace.Rows],overflow=bool(trace.Overflow),
        cfsr=int(bus.ReadDoubleWord(0xe000ed28)),hfsr=int(bus.ReadDoubleWord(0xe000ed2c)),
        memory_violations=int(policy.Violations),system_control_violations=int(system_control.Violations),
        guards=[dict(name=n,accesses=int(m['sysbus.'+n].AccessCount)) for n in
            ('rstgen','guard','wdt','guard_high','ppb_guard','iom2','iom4','iom5','iom6','iom7',
             'guard_iom2_tail','guard_iom4_tail','guard_iom5_tail','guard_iom6_tail','guard_iom7_tail','xip_guard','guard_mram_tail')])
    File.WriteAllText('/work-output/imu-input.json',json.dumps(value))
    File.WriteAllBytes('/work-output/imu-after-sensor-sram.bin',bus.ReadBytes(0x20000000,0x380000,True))
    Console.WriteLine('BLACKWALL_IMU_INPUT '+json.dumps(value))
except Exception as error:
    File.WriteAllText('/work-output/imu-input-error.json',json.dumps(dict(error=str(error))))
    Console.WriteLine('BLACKWALL_IMU_INPUT_ERROR '+str(error))
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=True, indent=2) + '\n')


def expected_spec(mode):
    return dict(schema=1, mode=mode, gate=GATE, ring=RING, watches=WATCHES,
                packet_count=10, window_slices=20, slice_ms=5, pulse_microseconds=8)


def require_private_workspace_owner_support():
    if not callable(getattr(os, 'getuid', None)):
        raise ValueError('The imu-stock workflow requires os.getuid support (Unix); native Windows is not supported')


def private_report_workspace(workspace):
    require_private_workspace_owner_support()
    workspace = Path(workspace).expanduser().resolve()
    metadata = workspace.stat()
    if (workspace.is_relative_to(ROOT) or not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077):
        raise ValueError('Use an owner-private report workspace outside the repository')
    return workspace


def fresh_workspace_output(workspace, output):
    path = Path(output).expanduser()
    output = path.resolve()
    if (path.is_symlink() or output.exists() or output == workspace
            or not output.is_relative_to(workspace) or output.is_relative_to(ROOT)):
        raise ValueError('Use a new output directory inside the report workspace')
    return output


def derive(profile_file, workspace, output, mode):
    """Derive a single fresh canonical boot with the approved INT1 wiring."""
    import run_original_boot_screen as boot
    profile_file = Path(profile_file).expanduser().resolve()
    if mode not in ('input', 'control'):
        raise ValueError('IMU mode must be input or control')
    workspace = private_report_workspace(workspace)
    output = fresh_workspace_output(workspace, output)
    boot.derive(profile_file, workspace, output, 'normal')
    pulse = PULSE.read_bytes(); observer = OBSERVER.read_bytes()
    if hashlib.sha256(pulse).hexdigest() != PULSE_SHA or hashlib.sha256(observer).hexdigest() != OBSERVER_SHA:
        raise ValueError('Approved pulse or observer source pin changed')
    strict = output / 'strict.cs'
    strict.write_bytes(strict.read_bytes() + b'\n' + observer + b'\n' + pulse)
    board = output / 'board.repl'
    text = board.read_text()
    anchor = '    runtimePin27: true\n'
    if text.count(anchor) != 1:
        raise ValueError('Expected one original GPIO27 attachment')
    board.write_text(text.replace(anchor, anchor + '    runtimePin38: true\n    IRQ38 -> nvic@57\n', 1))
    script = output / 'imu-post.py'
    script.write_text(POST)
    spec = expected_spec(mode)
    write_json(output / 'imu-stock-profile.json', spec)
    probe = output / 'probe.resc'
    res = probe.read_text()
    if res.count('quit') != 1 or res.count('include @/work/run.py') != 1:
        raise ValueError('Unexpected original Renode script structure')
    probe.write_text(res.replace('quit', 'include @/work/imu-post.py\nquit', 1))
    runtime = output / 'run.py'
    runtime.write_text(derive_boot_runtime(runtime.read_text()))
    manifest = json.loads((output / 'manifest.json').read_text())
    # The canonical stock profile contains a historical private provenance label.
    # This derived run depends only on the profile and assets present in this volume.
    manifest['profile']['provenance']['reference'] = 'repo:docs/data/original-boot-stock24-profile.json'
    for name in SOURCE_COMPONENTS:
        manifest['components'][name] = sha(output / name)
        manifest['profile']['components'][name]['sha256'] = manifest['components'][name]
    profile_bytes = (json.dumps(manifest['profile'], ensure_ascii=False, indent=2) + '\n').encode()
    manifest['profile_sha256'] = hashlib.sha256(profile_bytes).hexdigest()
    write_json(output / 'manifest.json', manifest)
    write_json(output / 'imu-source-pins.json', dict(pulse_sha256=PULSE_SHA, observer_sha256=OBSERVER_SHA,
        pulse_runtime_sha256=sha(PULSE), observer_runtime_sha256=sha(OBSERVER),
        derived_strict_sha256=sha(strict), derived_board_sha256=sha(board),
        derived_probe_sha256=sha(probe), derived_runtime_sha256=sha(runtime), post_sha256=sha(script), profile_sha256=sha(output/'imu-stock-profile.json')))
    return output


def canonical_capture_assets(manifest):
    """Bind the actual launcher inputs to the stock profile's independent pins."""
    import run_original_boot_screen as boot
    profile = manifest['profile']
    canonical = json.loads(boot.PROFILE.read_text())
    if profile['image_id'] != canonical['image_id']:
        return False
    if set(profile['assets']) != set(manifest['assets']) or set(manifest['assets']) != set(canonical['assets']):
        return False
    for name, expected in canonical['assets'].items():
        declared = profile['assets'][name]
        actual = manifest['assets'][name]
        if {k: v for k, v in declared.items() if k != 'path'} != {k: v for k, v in expected.items() if k != 'path'}:
            return False
        if actual != dict(declared, path=actual['path']):
            return False
        if name != 'boot' and Path(actual['path']).name != Path(expected['path']).name:
            return False
        boot.checked_asset(Path('/'), actual, actual['path'])
    return len({Path(manifest['assets'][name]['path']).parent for name in ('main','sram','itcm')}) == 1


def valid_trace(rows, first_tick, last_tick, input_mode):
    addresses = dict(WATCHES)
    if not all(len(row) == 11 and all(type(value) is int and value >= 0 for value in row)
               and addresses.get(row[0]) == row[1] and first_tick <= row[10] <= last_tick for row in rows):
        return False
    ticks = [row[10] for row in rows]
    if ticks != sorted(ticks):
        return False
    if not input_mode:
        return rows == []
    relevant = [row for row in rows if row[0] in (301, 303, 305, 309)]
    return ([row[0] for row in relevant] == [301, 303] + [305, 309] * 10
            and relevant[0][9] & 511 == 73 and relevant[1][9] & 511 == 0)


def valid_samples(samples, injected, after):
    return (len(samples) == 20 and samples[-1] == after
            and all(sample['ticks'] == injected['ticks'] + index * 5_000_000
                    and len(sample['registers']) == 16 and sample['pc'] == sample['registers'][-1]
                    and sample['halted'] is False and sample['gpu_fault'] == '' and sample['gpu_rejections'] == 0
                    for index, sample in enumerate(samples, 1))
            and all(left['instructions'] <= right['instructions']
                    for left, right in zip([injected, *samples], samples)))


def audit(folder, boot_audit_output=None, audit_output=None):
    """Recompute the pair's claims from raw captures, log rows, and pinned sources."""
    folder = Path(folder).resolve()
    output = Path(audit_output) if audit_output is not None else folder/'imu-audit.json'
    import run_original_boot_screen as boot
    result = {'schema': 1, 'checks': {}, 'passed': False, 'execution_passed': False}
    try:
        capture = folder / 'capture' if (folder / 'capture/manifest.json').is_file() else folder
        base = boot.audit(capture, boot_audit_output or capture.parent / (capture.name + '-imu-independent-audit'))
        result['execution_passed'] = base.get('execution_passed') is True
        if base.get('passed') is not True:
            raise ValueError('Original boot independent audit failed')
        exp = json.loads((capture / 'imu-stock-profile.json').read_text())
        manifest=json.loads((capture/'manifest.json').read_text())
        data_path = capture / 'exports/imu-input.json'
        errors = capture / 'exports/imu-input-error.json'
        if not data_path.is_file():
            raise ValueError('Natural IMU readiness or continuation failed: ' + (errors.read_text() if errors.exists() else 'missing capture'))
        x = json.loads(data_path.read_text()); before=x['before']; injected=x['injected']; after=x['after']
        pre_sram=(capture/'exports/imu-before-sram.bin').read_bytes()
        enq_sram=(capture/'exports/imu-after-enqueue-sram.bin').read_bytes()
        post_sram=(capture/'exports/imu-after-sensor-sram.bin').read_bytes()
        boot_sram=(capture/'exports/main-state-sram.bin').read_bytes()
        def matches_sram(raw, state):
            return (len(raw) == SRAM_SIZE
                    and list(struct.unpack_from('<III', raw, RING-SRAM_BASE)) == state['ring']
                    and struct.unpack_from('<I', raw, GATE-SRAM_BASE)[0] == state['gate'])
        native = json.loads((capture/'exports/boot-reset.json').read_text())
        screen = json.loads((capture/'exports/screen.json').read_text())
        wire = json.loads((capture/'exports/wire-activation.json').read_text())
        log = (capture/'renode.log').read_text()
        logged = boot.logged_json(log, 'BLACKWALL_IMU_INPUT ')
        stock_runtime = (ROOT/'tools/renode-original-boot-runtime.py').read_text()
        runtime = (capture/'run.py').read_text()
        timed = runtime == derive_boot_runtime(stock_runtime)
        start = boot.logged_json(log, 'BLACKWALL_IMU_BOOT_STOP ') if timed else None
        runtime_contract = (runtime == stock_runtime if start is None else
            start['stop'] - start['start'] == INITIAL_BOOT_US * 1000 and wire['touch']['before']['ticks'] == start['stop'])
        canonical_profile = json.loads(boot.PROFILE.read_text())
        canonical_auxiliary_sources = all(
            sha(capture/name) == canonical_profile['components'][name]['sha256']
            for name in ('input-delay.cs', 'screen-observer.cs'))

        pins=json.loads((capture/'imu-source-pins.json').read_text())
        canonical_strict=(ROOT/'models/stock24/strict.cs').read_bytes()+b'\n'+OBSERVER.read_bytes()+b'\n'+PULSE.read_bytes()
        canonical_board=(ROOT/'models/stock24/board.repl').read_text()
        anchor='    runtimePin27: true\n'
        canonical_probe=(ROOT/'models/stock24/probe.resc').read_text()
        if canonical_board.count(anchor)!=1 or canonical_probe.count('quit')!=1:
            raise ValueError('Canonical stock source splice anchor changed')
        canonical_board=canonical_board.replace(anchor,anchor+'    runtimePin38: true\n    IRQ38 -> nvic@57\n',1)
        canonical_probe=canonical_probe.replace('quit','include @/work/imu-post.py\nquit',1)
        checks = dict(
            original_boot=base['passed'] is True,
            canonical_stock_assets=canonical_capture_assets(manifest),
            boot_runtime_contract=runtime_contract,
            continuous_boot_boundary=all(before[k] == native[k] for k in ('registers','instructions','pc'))
                and before['ticks'] == native['virtual_ticks'] and before['frames'] == screen['captures']
                and before['frames'] > 0 and before['halted'] is False and pre_sram == boot_sram,
            raw_sram_witnesses=all(matches_sram(raw, state) for raw, state in
                ((pre_sram, before), (enq_sram, injected), (post_sram, after))),
            virtual_only=x['hardware_accessed'] is False and x['guest_writes'] is False,
            guest_trace_contract=valid_trace(x['rows'], injected['ticks'], after['ticks'], exp['mode']=='input'),
            mode_matches=x['mode']==exp['mode'] and exp==expected_spec(x['mode']),
            recorded_profile_provenance=manifest['profile']['provenance']['reference'] in (
                ('repo:docs/data/original-boot-stock24-profile.json',) if timed else
                ('repo:docs/data/original-boot-stock24-profile.json', canonical_profile['provenance']['reference'])),
            approved_source_derivation=(sha(capture/'strict.cs')==hashlib.sha256(canonical_strict).hexdigest()
                and (capture/'board.repl').read_text()==canonical_board
                and (capture/'probe.resc').read_text()==canonical_probe
                and (capture/'imu-post.py').read_text()==POST
                and canonical_auxiliary_sources and (timed or runtime == stock_runtime)),
            natural_ready_before_input=x['ready'] is True and before['gate']==1 and before['ring']==[0,0,0]
                and before['packets']==before['enqueued']==before['consumed']==0
                and before['ready'] is True and before['frame_bytes']==32 and before['watermark']==10
                and before['interrupt_enabled'] is True and before['pin_config']==0x93 and (before['int1']&7)==1,
            input_enqueue= (x['accepted']==[True]*10 and injected['enqueued']==before['enqueued']+10
                and injected['packets']==10) if exp['mode']=='input' else x['accepted']==[] and injected['packets']==0,
            enqueue_preserved_guest_state=all(before[k]==injected[k] for k in CPU_STATE) and pre_sram==enq_sram,
            identical_observation_window=valid_samples(x['samples'], injected, after),
            input_consumed=(after['consumed']==before['consumed']+10 and after['packets']==0
                and after['read_bytes']-before['read_bytes']==324
                and after['transactions']-before['transactions']==4
                and after['ring'][0] > 0 and after['ring'][1:]==[10,10]) if exp['mode']=='input' else
                after['consumed']==before['consumed'] and after['packets']==0
                and after['ring']==before['ring']==[0,0,0] and after['read_bytes']==before['read_bytes']
                and after['transactions']==before['transactions'] and x['rows']==[],
            fifo_irq_delivered=(after['gpio_edges']==before['gpio_edges']+1 and after['gpio_pending'] is False
                and after['threshold_pending'] is False and after['threshold_events']==before['threshold_events']+1
                and after['threshold_clears']==before['threshold_clears']+1
                and after['accepted_transitions']==2 and after['rejected_transitions']==0) if exp['mode']=='input' else after['gpio_edges']==before['gpio_edges'],
            no_guest_faults=x['cfsr']==0 and x['hfsr']==0 and x['memory_violations']==0
                and x['system_control_violations']==0 and not x['overflow']
                and after['gpu_fault']=='' and after['gpu_rejections']==0
                and [g['name'] for g in x['guards']]==list(GUARDS) and all(g['accesses']==0 for g in x['guards']),
            native_record_matches=logged==x,
            sources_pinned=(pins['pulse_sha256']==PULSE_SHA and pins['observer_sha256']==OBSERVER_SHA
                and sha(PULSE)==PULSE_SHA and sha(OBSERVER)==OBSERVER_SHA
                and pins['pulse_runtime_sha256']==sha(PULSE) and pins['observer_runtime_sha256']==sha(OBSERVER)
                and pins['derived_strict_sha256']==sha(capture/'strict.cs')
                and pins['derived_board_sha256']==sha(capture/'board.repl')
                and pins['derived_probe_sha256']==sha(capture/'probe.resc')
                and (pins.get('derived_runtime_sha256')==sha(capture/'run.py') if timed else True)
                and pins['post_sha256']==sha(capture/'imu-post.py')
                and pins['profile_sha256']==sha(capture/'imu-stock-profile.json')),
        )
        result.update(checks=checks, boot_audit=base, evidence=x,
            passed=all(checks.values()), full_e12_verified=False,
            boundary='Fresh stock 2.4 original boot reset through first screen; one bounded 100 ms post-screen window.')
    except (KeyError, TypeError, ValueError, OSError) as error:
        result['errors']=[str(error)]
    write_json(output, result)
    return result


def audit_pair(input_capture, control_capture, output, *, workspace=None):
    """Check both independently audited captures and their common wiring/settings."""
    input_capture, control_capture = (Path(path).expanduser().resolve() for path in (input_capture, control_capture))
    if workspace is None:
        # Standalone audits of retained captures default to Blackwall's existing evidence directory.
        workspace = PRIVATE.resolve()
    else:
        workspace = private_report_workspace(workspace)
        if not all(capture.is_relative_to(workspace) for capture in (input_capture, control_capture)):
            raise ValueError('Both captures must be inside the report workspace')
    output = fresh_workspace_output(workspace, output)
    if any(output.is_relative_to(capture) for capture in (input_capture, control_capture)):
        raise ValueError('Paired audit output must be separate from both captures')
    output.mkdir(mode=0o700, parents=True)
    left = audit(input_capture, output/'input-boot-audit', output/'input-audit.json')
    right = audit(control_capture, output/'control-boot-audit', output/'control-audit.json')
    result = dict(schema=1, input=left, control=right, checks={}, passed=False,
                  execution_passed=left.get('execution_passed') is True and right.get('execution_passed') is True)
    try:
        im = json.loads((input_capture/'manifest.json').read_text())
        cm = json.loads((control_capture/'manifest.json').read_text())
        ip = json.loads((input_capture/'imu-stock-profile.json').read_text())
        cp = json.loads((control_capture/'imu-stock-profile.json').read_text())
        isrc = json.loads((input_capture/'imu-source-pins.json').read_text())
        csrc = json.loads((control_capture/'imu-source-pins.json').read_text())
        i = json.loads((input_capture/'exports/imu-input.json').read_text())
        c = json.loads((control_capture/'exports/imu-input.json').read_text())
        checks = dict(
            both_lanes_passed=left.get('passed') is True and right.get('passed') is True,
            same_stock_assets=im['profile']['assets']==cm['profile']['assets'],
            same_wired_model={k:v for k,v in im['components'].items()}=={k:v for k,v in cm['components'].items()},
            same_experiment_settings={k:v for k,v in ip.items() if k!='mode'}=={k:v for k,v in cp.items() if k!='mode'},
            same_source_pins={k:v for k,v in isrc.items() if k!='profile_sha256'}
                =={k:v for k,v in csrc.items() if k!='profile_sha256'},
            modes_are_input_and_control=ip['mode']=='input' and cp['mode']=='control',
            both_naturally_ready=i['before']['gate']==c['before']['gate']==1
                and i['before']['ring']==c['before']['ring']==[0,0,0]
                and i['before']['frame_bytes']==c['before']['frame_bytes']==32
                and i['before']['watermark']==c['before']['watermark']==10,
            both_original_first_screens_passed=left['checks'].get('original_boot') is True and right['checks'].get('original_boot') is True,
            paired_windows_each_100ms=len(i['samples'])==len(c['samples'])==20
                and i['after']['ticks']-i['injected']['ticks']==c['after']['ticks']-c['injected']['ticks']==100000000,
            only_input_lane_consumed=i['after']['consumed']-i['before']['consumed']==10
                and c['after']['consumed']==c['before']['consumed'],
        )
        result.update(checks=checks, passed=all(checks.values()), boundary='One virtual stock24 temple; no physical device or firmware changes.')
    except (KeyError, TypeError, ValueError, OSError) as error:
        result['errors']=[str(error)]
    write_json(output/'imu-paired-audit.json', result)
    return result


def execute(profile_file, workspace, output, mode):
    import run_original_boot_screen as boot
    capture=output/'capture'
    derive(profile_file, workspace, capture, mode)
    passed=boot.run(capture)
    result=audit(capture)
    if not passed:
        result['boot_runner_passed']=False
    return result
