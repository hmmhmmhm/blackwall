#!/usr/bin/env python3
"""Run an opt-in stock24 post-screen touch/control pair in private Renode runs.

The normal stock24 profile remains unchanged. Firmware, generated memory fills,
and execution artifacts stay under the private Blackwall directory.
"""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path.home() / 'Library/Application Support/Blackwall'
BASE = ROOT / 'docs/data/original-boot-stock24-profile.json'
FROZEN = ROOT / 'models/stock24/strict.cs'
IOM_COMPONENT = ROOT / 'tools/renode-iom-register-probe.cs'
TOUCH_OBSERVER = ROOT / 'tools/renode-touch-input-observer.cs'
PINNED = {
    'boot': ('ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665', 149773),
    'main': ('df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a', 3700068),
    'sram': ('392ed4b29e6313b1f531663893b348dd68e9fa5a56f989505236a0bca186c8fd', 3670016),
    'itcm': ('b9b8561490d31103a2783ddcbf67ffcb6aa02b1aa71a9800aad615aeb20c8c55', 262144),
}
IOM_BEFORE_SHA = 'c504b7e5d9447168ba2555664500dc2833f924942195b953e4da666e0f33d5b7'
IOM_AFTER_SHA = '0eea01d156d76d878c94f4298a85e161de77d0cf405d627a45787b4f3eb7d2ac'
TOUCH_FRAME = '02400aa73412cdab0180ffff5ac317e9'
INPUT_PROFILE_NAME = 'post-screen-touch-profile.json'


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return sha_bytes(Path(path).read_bytes())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def replace_once(source, old, new, name):
    if source.count(old) != 1:
        raise ValueError(f'Expected one {name} anchor, found {source.count(old)}')
    return source.replace(old, new, 1)


def namespace_block(source, class_name):
    marker = f'public sealed class {class_name}'
    if source.count(marker) != 1:
        raise ValueError(f'Expected one {class_name} declaration')
    at = source.index(marker)
    start = source.rfind('namespace Antmicro.Renode.Peripherals.Miscellaneous', 0, at)
    if start < 0:
        raise ValueError(f'Missing namespace for {class_name}')
    opening = source.index('{', start)
    depth = 0
    for pos in range(opening, len(source)):
        if source[pos] == '{':
            depth += 1
        elif source[pos] == '}':
            depth -= 1
            if depth == 0:
                end = pos + 1
                if end < len(source) and source[end] == '\n':
                    end += 1
                return source[start:end]
    raise ValueError(f'Unclosed namespace for {class_name}')


def derive_touch_component(source):
    replacement = IOM_COMPONENT.read_text()
    old = namespace_block(source, 'BlackwallIomRegisterProbe')
    if sha_bytes(old.encode()) != IOM_BEFORE_SHA or sha(IOM_COMPONENT) != IOM_AFTER_SHA:
        raise ValueError('Reusable IOM5 component does not match the reviewed splice')
    return replace_once(source, old, replacement, 'IOM5 component')


def derive_board(source):
    pointer = '    eventPointerProbe: true\n'
    source = replace_once(source, pointer, pointer + '    reusableEventFrames: true\n', 'reusable event-frame')
    return replace_once(source, '    touchReadBudget: 2\n', '    touchReadBudget: 4\n', 'touch-read budget')


def derive_input_delay(source):
    old = '''        public BlackwallRuntimeInputDelay(IMachine machine,uint milliseconds,Func<bool> enqueue)
        {
            if(milliseconds==0 || milliseconds>1000 || enqueue==null)throw new ArgumentException("Explicit 1..1000ms virtual input delay and enqueue callback required");
            StartedAt=machine.ElapsedVirtualTime.TimeElapsed.Ticks;
            timer=new LimitTimer(machine.ClockSource,1000000,this,"runtime-peer-input",milliseconds*1000u,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
            timer.LimitReached+=()=>{Fired=true;FiredAt=machine.ElapsedVirtualTime.TimeElapsed.Ticks;Accepted=enqueue();};
            timer.Enabled=true;
        }
'''
    new = '''        public BlackwallRuntimeInputDelay(IMachine machine,uint milliseconds,Func<bool> enqueue)
            : this(machine,milliseconds,enqueue,false) {}
        public BlackwallRuntimeInputDelay(IMachine machine,uint delay,Func<bool> enqueue,bool microseconds)
        {
            if(delay==0 || delay>(microseconds ? 1000000u:1000u) || enqueue==null)throw new ArgumentException("Explicit virtual input delay and enqueue callback required");
            StartedAt=machine.ElapsedVirtualTime.TimeElapsed.Ticks;
            timer=new LimitTimer(machine.ClockSource,1000000,this,"runtime-peer-input",microseconds ? delay:delay*1000u,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
            timer.LimitReached+=()=>{Fired=true;FiredAt=machine.ElapsedVirtualTime.TimeElapsed.Ticks;Accepted=enqueue();};
            timer.Enabled=true;
        }
'''
    return replace_once(source, old, new, 'microsecond timer')


POST_SCREEN = r'''

# Opt-in post-screen continuation. This block is appended after the complete
# original boot, wake-touch, frame, and delegated-guard export sequence above.
try:
    post_spec=json.loads(File.ReadAllText('/work/post-screen-touch-profile.json'))
    if post_spec.get('schema')!=1 or post_spec.get('mode') not in ('control','touch'):
        raise ValueError('Unsupported post-screen touch experiment profile')
    from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallTouchInputObserver
    gp=m['sysbus.guard'].GpuCommandDevice;guard=m['sysbus.guard'];gpio=guard.GpioInterrupts
    uart=guard.Uarts[0];peer=m['sysbus.iom5.iom5_register_probe']
    pad_ok=guard.GpioConfig.Values[0x4001006c]==0x53
    def sample():
        return dict(ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks),instructions=int(cpu.ExecutedInstructions),
            pc=int(cpu.PC.RawValue),registers=[int(cpu.GetRegister(n).RawValue) for n in range(16)],
            frame_count=int(gp.CompleteScreenCaptures),touch_frames=int(peer.EventFramesCompleted),
            touch_chunks=int(peer.EventReadChunks),touch_reloads=int(peer.EventFrameReloads),
            gpio_edges=int(gpio.FallingEdges),gpio_high=bool(gpio.Pin27High),
            uart_transfers=int(uart.DmaTx.Transfers.Count),gpu_rejections=int(gp.Rejections),gpu_fault=str(gp.Fault))
    def run_post_slice(ms):
        def pause_slice():m.Pause();return True
        timer=BlackwallRuntimeInputDelay(m,ms,Func[bool](pause_slice))
        EmulationManager.Instance.CurrentEmulation.StartAll();deadline=time.time()+60
        while not timer.Accepted and not cpu.IsHalted and time.time()<deadline:
            if m.IsPaused and not timer.Fired:break
            time.sleep(0.001)
        m.Pause()
        if not timer.Accepted:raise ValueError('Post-screen bounded slice did not reach its owned deadline')
        if not clean():raise ValueError('Post-screen slice crossed a protected guard')
        return sample()
    def save_observed_frames(label, start_index):
        frame_rows=[]
        for i in range(start_index,gp.ObservedFrames.Count):
            data=gp.ObservedFrames[i];name='post-screen-%s-frame-%03d.bin'%(label,i)
            File.WriteAllBytes('/work-output/'+name,data)
            frame_rows.append(dict(file=name,ticks=int(gp.ObservedFrameTicks[i]),bytes=len(data),index=i))
        return frame_rows
    if not gp.CompleteScreenHasDetail or len(gp.CompleteScreenFrameBytes)!=576*288:
        raise ValueError('Original complete screen is not available for the continuation')
    if not pad_ok or guard.UartPowers[0].Phase!='on':raise ValueError('GPIO/UART post-screen input contract is not ready')
    if not clean():raise ValueError('Original boot path did not leave clean guards')
    trace=BlackwallTouchInputObserver(m,cpu,537359948)
    for tag,address in [(203,0x4b7a58),(204,5737702),(205,0x4b7cca),(206,0x53186c),(207,0x469228),(208,0x4694e4),(209,0x445f5c),(210,0x444834)]:trace.Watch(tag,address)
    history_before=int(gp.ObservedFrames.Count)
    settle_before=sample()
    for unused in range(80):run_post_slice(5)
    history_settled=int(gp.ObservedFrames.Count)
    before_data=gp.CompleteScreenFrameBytes
    before_ticks=int(gp.ObservedFrameTicks[history_settled-1]) if history_settled>0 else int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
    File.WriteAllBytes('/work-output/post-screen-before.bin',before_data)
    File.WriteAllBytes('/work-output/post-screen-before-input-sram.bin',bus.ReadBytes(0x20000000,0x380000,True))
    control_window_start=sample();reload_ok=False;edge_ok=False;release_info=None;input_edge=None
    if post_spec['mode']=='touch':
        from System import Array,Byte
        frame_hex=post_spec['input_frame']
        incoming_bytes=[]
        for offset in range(0,32,2):incoming_bytes.append(int(frame_hex[offset:offset+2],16))
        incoming=Array[Byte](incoming_bytes)
        reload_ok=bool(peer.TryLoadEventFrame(incoming))
        if not reload_ok:raise ValueError('IOM5 refused the explicit reusable touch report')
        edge_before=sample();edge_ok=bool(gpio.TrySetPin27(False,pad_ok));edge_after=sample()
        input_edge=dict(before=edge_before,after=edge_after,accepted=edge_ok)
        if not edge_ok or edge_before['registers']!=edge_after['registers'] or edge_before['instructions']!=edge_after['instructions']:
            raise ValueError('GPIO27 input was rejected or changed guest execution state')
        def release_input():return bool(gpio.TrySetPin27(True,pad_ok))
        release=BlackwallRuntimeInputDelay(m,250,Func[bool](release_input),True)
        release_info=dict(started=int(release.StartedAt),fired_at=None,accepted=False)
    File.WriteAllBytes('/work-output/post-screen-after-input-sram.bin',bus.ReadBytes(0x20000000,0x380000,True))
    injected=sample()
    transfer_seen=int(uart.DmaTx.Transfers.Count);outgoing=[];replies=[];window_samples=[]
    def crc(values):
        value=0
        for item in values:
            value^=int(item)
            for unused in range(8):value=(value>>1)^(0xa001 if value&1 else 0)
        return value
    def decode_transfer(transfer):
        data=[int(value) for value in transfer.Data]
        if len(data)<11:raise ValueError('Incomplete original UART transfer')
        count=(data[3]<<8)|data[4]
        if len(data)!=count+11 or crc(data[:7])!=((data[7]<<8)|data[8]) or crc(data[9:-2])!=((data[-2]<<8)|data[-1]):
            raise ValueError('Original UART frame length or CRC is invalid')
        return dict(data=data,identifier=(data[1]<<8)|data[2],channel=data[6],payload=data[9:-2],sample_ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks))
    def acknowledge(request,kind):
        data=request['data'];header=[1,data[1],data[2],0,1,0,0];head_crc=crc(header);tail_crc=crc([kind])
        response=header+[head_crc>>8,head_crc&255,kind,tail_crc>>8,tail_crc&255]
        before=sample();accepted=bool(uart.TryReceive(Array[Byte](response),guard.UartPowers[0].Phase=='on'));after=sample()
        replies.append(dict(identifier=request['identifier'],channel=request['channel'],kind=kind,bytes=response,
            accepted=accepted,before=before,after=after,guest_state_unchanged=before['registers']==after['registers'] and before['instructions']==after['instructions']))
        if not accepted or not replies[-1]['guest_state_unchanged']:raise ValueError('Known original UART response was rejected or altered guest state')
    for n in range(40):
        run_post_slice(5)
        transfers=list(uart.DmaTx.Transfers)
        for transfer in transfers[transfer_seen:]:
            request=decode_transfer(transfer);outgoing.append(request)
            payload=request['payload'];kind=None
            if request['channel']==1 and len(payload)>=8 and payload[:2]==[1,9] and ((payload[2]|payload[3]<<8) in [0x107,0x108]):kind=10
            elif request['channel']==3 and payload==[3,7,1,0,4,0,0,0,167,0,10,0]:kind=8
            elif request['channel']==2 and payload==[2,3,1,0,0,0,6,0,0,68,167,0,10,0]:kind=4
            if kind is not None:acknowledge(request,kind)
        transfer_seen=len(transfers)
        window_samples.append(sample())
    if release_info is not None:
        release_info.update(fired_at=int(release.FiredAt),accepted=bool(release.Accepted))
    history_after=int(gp.ObservedFrames.Count)
    observed=save_observed_frames(post_spec['mode'],history_before)
    after_data=gp.CompleteScreenFrameBytes
    File.WriteAllBytes('/work-output/post-screen-after.bin',after_data)
    after=sample()
    value=dict(schema=1,mode=post_spec['mode'],hardware_accessed=False,guest_writes=False,
        stabilization_ms=400,observation_ms=200,pulse_microseconds=250 if post_spec['mode']=='touch' else None,
        initial_screen=dict(file='complete-screen.bin',ticks=int(gp.ObservedFrameTicks[history_before-1]),bytes=len(gp.ObservedFrames[history_before-1])) if gp.ObservedFrames.Count else None,
        settle_before=settle_before,settled=control_window_start,before=dict(file='post-screen-before.bin',ticks=before_ticks,bytes=len(before_data)),
        input_edge=input_edge,reload_accepted=reload_ok,edge_accepted=edge_ok,release=release_info,
        observation_start=control_window_start,injected=injected,samples=window_samples,observed_frames=observed,
        after=dict(file='post-screen-after.bin',ticks=int(gp.ObservedFrameTicks[history_after-1]) if history_after>0 else after['ticks'],bytes=len(after_data),state=after),
        uart_requests=outgoing,uart_replies=replies,consumer_rows=[[int(v) for v in row] for row in trace.Rows],
        consumer_overflow=bool(trace.Overflow),complete_frames_dropped=int(gp.ObservedFramesDropped),
        guard_clean=bool(clean()),gpu_rejections=int(gp.Rejections),gpu_fault=str(gp.Fault),
        cfsr=int(bus.ReadDoubleWord(0xe000ed28)),hfsr=int(bus.ReadDoubleWord(0xe000ed2c)))
    File.WriteAllText('/work-output/post-screen-touch.json',json.dumps(value))
    Console.WriteLine('BLACKWALL_POST_SCREEN_TOUCH '+json.dumps(value))
except Exception as error:
    File.WriteAllText('/work-output/post-screen-touch-error.json',json.dumps(dict(error=str(error))))
    Console.WriteLine('BLACKWALL_POST_SCREEN_TOUCH_ERROR '+str(error))
'''


def derive_runtime(source):
    anchor = "File.WriteAllText('/work-output/delegated-guards.json',json.dumps(delegated))\nConsole.WriteLine('BLACKWALL_DELEGATED_GUARDS '+json.dumps(delegated))"
    from run_original_boot_screen import validate_runtime
    runtime = replace_once(source, anchor, anchor + POST_SCREEN, 'final delegated-guards export')
    validate_runtime(runtime)
    return runtime


def add_frame_timestamps(source):
    source = replace_once(source,
        'CompleteScreenHasDetail=min!=max;CompleteScreenAddress=consumer.LastPackingSource;CompleteScreenCaptures++;',
        'CompleteScreenHasDetail=min!=max;CompleteScreenAddress=consumer.LastPackingSource;CompleteScreenCaptures++;\n'
        '                    if(ObservedFrames.Count<32) { ObservedFrames.Add(CompleteScreenFrameBytes); ObservedFrameTicks.Add(machine.ElapsedVirtualTime.TimeElapsed.Ticks); } else ObservedFramesDropped++;',
        'complete-frame timestamp')
    source = replace_once(source,
        'public uint CompleteScreenCaptures {get;private set;}',
        'public uint CompleteScreenCaptures {get;private set;}\n'
        '        public List<byte[]> ObservedFrames {get;}=new List<byte[]>();\n'
        '        public List<ulong> ObservedFrameTicks {get;}=new List<ulong>();\n'
        '        public uint ObservedFramesDropped {get;private set;}',
        'complete-frame retention')
    namespace = '    using Antmicro.Renode.Peripherals.CPU;\n\n    public sealed class BlackwallNemaRingDevice'
    source = replace_once(source, namespace, namespace.replace('\n\n', '\n    using System.Collections.Generic;\n\n'), 'GPU collection import')
    return source


def extend_reset(source):
    return replace_once(source,
        'public void Reset() {consumer=null;IRQ.Set(false);Doorbells=',
        'public void Reset() {ObservedFrames.Clear();ObservedFrameTicks.Clear();ObservedFramesDropped=0;consumer=null;IRQ.Set(false);Doorbells=',
        'frame-history reset')


def variant_components(profile):
    components = {}
    for name, spec in profile['components'].items():
        data = (ROOT / spec['path']).read_bytes()
        if sha_bytes(data) != spec['sha256']:
            raise ValueError(f'Checked-in stock24 component differs from its pin: {name}')
        components[name] = data
    strict = derive_touch_component(components['strict.cs'].decode())
    strict = extend_reset(add_frame_timestamps(strict)) + '\n' + TOUCH_OBSERVER.read_text()
    components.update({
        'strict.cs': strict.encode(),
        'board.repl': derive_board(components['board.repl'].decode()).encode(),
        'input-delay.cs': derive_input_delay(components['input-delay.cs'].decode()).encode(),
        'run.py': derive_runtime(components['run.py'].decode()).encode(),
    })
    return components


def input_profile(mode):
    return dict(schema=1, mode=mode, input_frame=TOUCH_FRAME,
        tcb_slot=537359948, ui_callback=4946520, app_callback=5737702,
        source='verified stock24 active-HUD touch contract; original callbacks only',
        hardware_accessed=False, guest_writes=False)


def make_variant(run_dir, profile_path, mode, private_root=None):
    from run_original_boot_screen import canonical_profile, derive, read_json, write_json, validate_profile
    private_root = Path(private_root or PRIVATE).expanduser().resolve()
    profile = read_json(profile_path)
    validate_profile(profile)
    components = variant_components(canonical_profile(profile['profile_id']))

    # Derive through the reviewed original boot launcher, then replace only private copies.
    derive(profile_path, private_root, run_dir, 'normal')
    for name in ('strict.cs', 'board.repl', 'input-delay.cs', 'run.py'):
        (run_dir / name).write_bytes(components[name])
    write_json(run_dir / INPUT_PROFILE_NAME, input_profile(mode))

    manifest = read_json(run_dir / 'manifest.json')
    variant_profile = manifest['profile']
    for name in ('strict.cs', 'board.repl', 'input-delay.cs', 'run.py'):
        variant_profile['components'][name] = dict(origin='private', path=name, sha256=sha(run_dir / name))
    variant_profile['provenance']['reference'] = 'repo:tools/probe_post_screen_touch.py'
    manifest['profile'] = variant_profile
    manifest['profile_sha256'] = sha_bytes((json.dumps(variant_profile, ensure_ascii=False, indent=2) + '\n').encode())
    manifest['components'] = {name: sha(run_dir / name) for name in manifest['components']}
    manifest['host_sources'][INPUT_PROFILE_NAME] = sha(run_dir / INPUT_PROFILE_NAME)
    manifest['variant'] = dict(id='stock24-original-boot-post-screen-touch-v1', mode=mode,
        base_profile_id=variant_profile['profile_id'], base_schema=variant_profile['schema'],
        base_run_sha256=profile['components']['run.py']['sha256'],
        base_board_sha256=profile['components']['board.repl']['sha256'],
        base_delay_sha256=profile['components']['input-delay.cs']['sha256'],
        base_model_sha256=profile['components']['strict.cs']['sha256'],
        generated_fills={'sram': PINNED['sram'][0], 'itcm': PINNED['itcm'][0]},
        hardware_accessed=False)
    write_json(run_dir / 'variant-profile.json', variant_profile)
    write_json(run_dir / 'manifest.json', manifest)
    shutil.copy2(Path(__file__), run_dir / 'variant-builder-source.py')
    return manifest


def create_assets(output, private_root=None):
    private_root = Path(private_root or PRIVATE).expanduser().resolve()
    base = json.loads(BASE.read_text())
    asset_dir = output / 'assets'
    asset_dir.mkdir(mode=0o700, parents=True)
    boot_source = private_root / base['assets']['boot']['path']
    main_source = private_root / base['assets']['main']['path']
    for key, source in [('boot', boot_source), ('main', main_source)]:
        digest, size = PINNED[key]
        if sha(source) != digest or source.stat().st_size != size:
            raise ValueError(f'Approved {key} input differs from the stock24 pin')
    shutil.copyfile(boot_source, asset_dir / 'boot.bin')
    shutil.copyfile(main_source, asset_dir / 'main.bin')
    for key, spec in [('sram', base['assets']['sram']), ('itcm', base['assets']['itcm'])]:
        target = asset_dir / ('sram-fill.bin' if key == 'sram' else 'itcm-fill.bin')
        target.write_bytes(b'\xa5' * spec['bytes'])
        if sha(target) != spec['sha256']:
            raise ValueError(f'Generated {key} fill differs from its pinned hash')
    profile = base
    for key, name in [('boot', 'boot.bin'), ('main', 'main.bin'), ('sram', 'sram-fill.bin'), ('itcm', 'itcm-fill.bin')]:
        profile['assets'][key]['path'] = str((asset_dir / name).relative_to(private_root))
    profile_path = output / 'base-profile.json'
    write_json(profile_path, profile)
    return profile_path, asset_dir


def audit_pair(output, baseline=None):
    with tempfile.TemporaryDirectory(prefix='pair-audit-', dir=output) as directory:
        return _audit_pair(output, baseline, Path(directory))


def full_observation_window(record, mode):
    start = record['settled']['ticks']
    expected_ticks = [start + i * 5_000_000 for i in range(1, 41)]
    return (record['stabilization_ms'] == 400 and record['observation_ms'] == 200
        and record['pulse_microseconds'] == (250 if mode == 'touch' else None)
        and start - record['settle_before']['ticks'] == 400_000_000
        and record['observation_start'] == record['settled']
        and [sample['ticks'] for sample in record['samples']] == expected_ticks
        and record['after']['state']['ticks'] == expected_ticks[-1])


def variant_pins_match(run_dir, manifest, expected, mode):
    profile_path = run_dir / INPUT_PROFILE_NAME
    return (manifest['scenario'] == 'normal'
        and manifest['components'] == expected
        and all(sha(run_dir / name) == digest for name, digest in expected.items())
        and manifest['host_sources'].get(INPUT_PROFILE_NAME) == sha(profile_path)
        and json.loads(profile_path.read_text()) == input_profile(mode))


def audit_untouched_baseline(baseline, audit_output, base):
    from run_original_boot_screen import EXPORTS, audit as audit_boot

    manifest = json.loads((baseline / 'manifest.json').read_text())
    pins_path = baseline / 'artifacts.json'
    if (manifest['scenario'] != 'normal' or not pins_path.is_file()
            or manifest['components'] != {name: spec['sha256'] for name, spec in base['components'].items()}):
        return False
    pins = json.loads(pins_path.read_text())
    required = {'renode.log', 'execution.json', 'cleanup.json', 'exports/artifact-witnesses.json',
                'exports/complete-screen.bin', 'exports/main-state-sram.bin',
                *('exports/' + name for name in EXPORTS.values())}
    if not required <= pins.keys():
        return False
    result = audit_boot(baseline, audit_output)
    return result['passed'] is True and result.get('facts', {}).get('retained_artifact_pins') is True


def _audit_pair(output, baseline, audit_root):
    from run_original_boot_screen import V1_ID, audit as audit_boot, canonical_profile, decode_frame, logged_json
    results = {}
    manifests = [output / mode / 'manifest.json' for mode in ('control', 'touch')]
    versions = {json.loads(path.read_text())['profile']['profile_id'] for path in manifests if path.is_file()}
    if len(versions)>1:
        raise ValueError('Post-screen pair must use the same stock profile version')
    base = canonical_profile(next(iter(versions), V1_ID))
    expected = {name: sha_bytes(data) for name, data in variant_components(base).items()}
    baseline_verified = audit_untouched_baseline(baseline, audit_root / 'untouched-baseline', base) if baseline else None
    for mode in ('control', 'touch'):
        run_dir = output / mode
        boot = audit_boot(run_dir, audit_root / (mode + '-boot'))
        manifest = json.loads((run_dir / 'manifest.json').read_text()) if boot['passed'] else None
        post_path = run_dir / 'exports/post-screen-touch.json'
        error_path = run_dir / 'exports/post-screen-touch-error.json'
        if not post_path.exists():
            results[mode] = dict(boot_passed=boot['passed'], passed=False,
                error=json.loads(error_path.read_text()) if error_path.exists() else 'missing post-screen record')
            continue
        record = json.loads(post_path.read_text())
        frames = record['observed_frames']
        from touch_frame_comparison import compare_raw_frames
        exports = run_dir / 'exports'
        before = (exports / 'post-screen-before.bin').read_bytes()
        after = (exports / 'post-screen-after.bin').read_bytes()
        artifacts_path = run_dir / 'artifacts.json'
        pins = json.loads(artifacts_path.read_text())
        selected_names = ['complete-screen.bin', 'post-screen-touch.json', record['before']['file'], record['after']['file'],
            'post-screen-before-input-sram.bin', 'post-screen-after-input-sram.bin', *(frame['file'] for frame in frames)]
        loaded_frames = [(frame['ticks'], frame['index'], (exports / frame['file']).stat().st_size) for frame in frames]
        start = record['settled']; finish = record['after']['state']
        pixels = compare_raw_frames(before, after)
        new_frames = [frame for frame in frames if frame['index'] >= start['frame_count']]
        before_edge = record['before']['ticks'] < start['ticks']
        final_capture_matches = not new_frames or after == (exports / new_frames[-1]['file']).read_bytes()
        capture_count_matches = len(frames) == finish['frame_count'] - record['settle_before']['frame_count']
        nearest = None
        checks = dict(
            boot_path_and_wake_preserved=bool(boot['passed']),
            post_screen_exports_pinned=all(sha(exports/name) == pins.get('exports/'+name) for name in selected_names),
            native_post_screen_log_matches=logged_json((run_dir/'renode.log').read_text(),
                'BLACKWALL_POST_SCREEN_TOUCH ') == record,
            ordered_frame_evidence=record['before']['bytes'] == 576*288 and
                record['after']['bytes'] == 576*288 and
                all(a[0] <= b[0] and a[1]+1 == b[1] for a, b in zip(loaded_frames, loaded_frames[1:]))
                and all(size == 576*288 for _, _, size in loaded_frames)
                and before_edge and final_capture_matches and capture_count_matches,
            full_observation_window=full_observation_window(record, mode),
            approved_variant_pins=bool(manifest and variant_pins_match(run_dir, manifest, expected, mode)),
            injection_preserved_guest_state=all(start[k] == record['injected'][k] for k in ('pc', 'registers', 'instructions', 'ticks'))
                and sha(exports/'post-screen-before-input-sram.bin') == sha(exports/'post-screen-after-input-sram.bin'),
            no_cpu_or_gpu_fault=record['cfsr'] == record['hfsr'] == 0 and
                record['gpu_rejections'] == 0 and record['gpu_fault'] == '' and record['guard_clean'],
            no_observer_overflow=not record['consumer_overflow'] and record['complete_frames_dropped'] == 0,
            mode_matches=record['mode'] == mode,
        )
        if mode == 'touch':
            before_candidates = [frame for frame in frames if frame['ticks'] < start['ticks']]
            after_candidates = [frame for frame in new_frames if frame['ticks'] > start['ticks']]
            if before_candidates and after_candidates:
                pre_frame, post_frame = before_candidates[-1], after_candidates[0]
                nearest = dict(before=pre_frame, after=post_frame,
                    different_pixels=compare_raw_frames((exports/pre_frame['file']).read_bytes(),
                        (exports/post_frame['file']).read_bytes()))
            rows = [row for row in record['consumer_rows'] if row[10] > start['ticks']]
            ui_index = next((i for i, row in enumerate(rows) if row[0] == 203 and row[2] == 3), len(rows))
            ui = rows[ui_index] if ui_index < len(rows) else None
            consumer_index = next((i for i, row in enumerate(rows) if i > ui_index and row[0] == 206
                and row[8] == ui[8] and row[2] == ui[3] and row[3] == ui[4]), len(rows))
            consumer_returned = any(i > consumer_index and row[0] == 205
                and row[8] == ui[8] and row[6] == ui[6] - 128 for i, row in enumerate(rows))
            requests = {item['identifier']: decode_frame(item['data']) for item in record['uart_requests']}
            replies = record['uart_replies']
            checks.update(touch_report_reloaded=record['reload_accepted'], gpio_edge_accepted=record['edge_accepted'],
                pulse_released=record['release']['accepted'] and record['release']['fired_at'] - record['release']['started'] == 250000,
                original_observation_after_input=nearest is not None and nearest['before']['ticks'] == record['before']['ticks']
                and before == (exports/nearest['before']['file']).read_bytes()
                and all(frame['ticks'] > start['ticks'] for frame in new_frames)
                and record['input_edge']['before']['ticks'] == start['ticks']
                and record['after']['ticks'] == new_frames[-1]['ticks'],
                original_report_consumed=finish['touch_frames'] == start['touch_frames'] + 1
                and finish['touch_chunks'] == start['touch_chunks'] + 4,
                original_ui_event=bool(ui and consumer_returned),
                uart_replies_accepted=[reply['kind'] for reply in replies] == [10, 8, 4] and all(
                    reply['accepted'] and reply['guest_state_unchanged']
                    and decode_frame(reply['bytes']) == dict(identifier=reply['identifier'], channel=0, payload=[reply['kind']])
                    and requests.get(reply['identifier'], {}).get('channel') == reply['channel']
                    for reply in replies))
        else:
            checks.update(no_touch_in_control=record['reload_accepted'] is False and record['edge_accepted'] is False,
                no_control_gpio_edges=finish['gpio_edges'] == start['gpio_edges'],
                no_control_report=finish['touch_frames'] == start['touch_frames'],
                no_control_pixel_change=pixels == 0 and all(sample['frame_count'] == start['frame_count'] for sample in record['samples']))
        results[mode] = dict(boot_passed=boot['passed'], post_screen=record, checks=checks, different_pixels=pixels,
            nearest_frame_comparison=nearest,
            final_frame_comparison=dict(before=record['before'], after=record['after'], different_pixels=pixels),
            artifacts_sha256=sha(artifacts_path), post_screen_sha256=sha(post_path), passed=all(checks.values()))
    if 'control' in results and 'touch' in results:
        c = results['control'].get('post_screen', {});t = results['touch'].get('post_screen', {})
        if c and t:
            cm=json.loads((output/'control/manifest.json').read_text())
            tm=json.loads((output/'touch/manifest.json').read_text())
            cp=json.loads((output/'control'/INPUT_PROFILE_NAME).read_text())
            tp=json.loads((output/'touch'/INPUT_PROFILE_NAME).read_text())
            same_model=cm['components'] == tm['components'] and cm['assets'] == tm['assets']
            same_settings={**cp, 'mode': 'touch'} == tp and cp['mode'] == 'control'

            same_settled_frame=sha(output/'control/exports/post-screen-before.bin') == sha(output/'touch/exports/post-screen-before.bin')
            same_first_screen=sha(output/'control/exports/complete-screen.bin') == sha(output/'touch/exports/complete-screen.bin')
            starting_keys=('frame_count', 'touch_frames', 'touch_chunks', 'touch_reloads', 'gpio_edges', 'gpio_high', 'uart_transfers')
            same_input_start=all(c['settled'][key] == t['settled'][key] for key in starting_keys)
            results['paired'] = dict(same_model_and_assets=same_model, same_experiment_settings=same_settings,
                same_first_screen=same_first_screen, same_input_start=same_input_start,
                untouched_baseline_passed=baseline_verified,
                same_settled_frame=same_settled_frame,
                integration_viable=results['control']['passed'] and results['touch']['passed'] and same_model and same_settings and same_first_screen and same_input_start and same_settled_frame and baseline_verified is not False)
            results['passed'] = results['paired']['integration_viable']
    write_json(output / 'post-screen-touch-audit.json', dict(schema=1, results=results,
        passed=bool(results.get('passed', False)), hardware_accessed=False, firmware_published=False))
    return results


def execute_pair(output, profile_path, private_root=None):
    from run_original_boot_screen import run as run_boot
    private_root = Path(private_root or PRIVATE).expanduser().resolve()
    for mode in ('control', 'touch'):
        run_dir = output / mode
        make_variant(run_dir, profile_path, mode, private_root)
        if not run_boot(run_dir):
            raise RuntimeError(f'Original stock24 boot path failed in {mode} control; inspect preserved outputs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New private output root under the Blackwall directory')
    parser.add_argument('--derive-only', action='store_true', help='Create both pinned private profiles without running Renode')
    parser.add_argument('--audit-existing', action='store_true', help='Audit retained paired outputs without running Renode')
    parser.add_argument('--baseline', type=Path, help='Optional retained untouched stock24 normal run to audit alongside the pair')
    args = parser.parse_args()
    private_root = PRIVATE.resolve()
    baseline = args.baseline.expanduser().resolve() if args.baseline else None
    if baseline is not None and (not baseline.is_dir() or not baseline.is_relative_to(private_root)):
        raise ValueError('Baseline must be a retained private run under the Blackwall support directory')
    output = args.output.expanduser().resolve()
    if (output.exists() and not args.audit_existing) or not output.is_relative_to(private_root) or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new private directory under the Blackwall support directory')
    if args.audit_existing:
        output = args.output.expanduser().resolve()
        if not output.is_dir() or not output.is_relative_to(private_root) or output.is_relative_to(ROOT):
            raise ValueError('Audit input must be an existing private output directory')
        result = audit_pair(output, baseline)
    else:
        output.mkdir(mode=0o700, parents=True)
        profile_path, _ = create_assets(output, private_root)
        if args.derive_only:
            for mode in ('control', 'touch'):
                make_variant(output / mode, profile_path, mode, private_root)
            print(json.dumps(dict(derived=True, output=str(output), profile_schema=2,
                profile_id='stock24-original-boot-screen-v1', modes=['control','touch'])))
            return 0
        execute_pair(output, profile_path, private_root)
        result = audit_pair(output, baseline)
    print(json.dumps(dict(passed=bool(result.get('passed', False)), output=str(output),
        report=str(output / 'post-screen-touch-audit.json'))))
    return 0 if result.get('passed') else 1


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT / 'tools'))
    raise SystemExit(main())
