"""Compare stock and one exact Faceclaw main in the original stock boot model."""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys

import run_original_boot_screen as boot
from blackwall_package import parse_bundle
from imu_stock_scenario import INITIAL_BOOT_US
from run_renode_m55_probe import execute
from volume_storage import synthetic_initial_memory


PROFILE_SHA256 = 'd12c54784df5da10fdc277c31adc638057299c3a915c719e3da9039d63ba3664'
PACKAGE = {'bytes': 4609107, 'sha256': '4aac023f49ec6965186d9106e328a516f20a2915ab400d561f662f984023a432'}
CANDIDATE = {
    'bytes': 3829832, 'sha256': '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f',
    'address': 0x438000, 'sp': 0x2007fb00, 'reset': 0x601a3f,
}
RECORDS = {
    'boot-reset.json': 'BLACKWALL_BOOT_RESET ',
    'handoff-context.json': 'BLACKWALL_HANDOFF_CONTEXT ',
    'wire-activation.json': 'BLACKWALL_BOOT_WIRE ',
    'screen.json': 'BLACKWALL_BOOT_SCREEN ',
    'delegated-guards.json': 'BLACKWALL_DELEGATED_GUARDS ',
}


TIMER_COMPONENT = 'renode-candidate-initial-stop.cs'
INITIAL_STOP = """
start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
timer=BlackwallCandidateInitialStop(m,INITIAL_US)
EmulationManager.Instance.CurrentEmulation.StartAll()
from System.Diagnostics import Stopwatch
initial_wall=Stopwatch.StartNew()
while not m.IsAborted and not cpu.IsHalted and not m.IsPaused and initial_wall.Elapsed.TotalSeconds<HOST_SECONDS:
 time.sleep(0.001)
if not m.IsAborted and not m.IsPaused:m.Pause()
initial_stop=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
initial_result=dict(start=start,stop=initial_stop,fired=bool(timer.Fired),aborted=bool(m.IsAborted),halted=bool(cpu.IsHalted),paused=bool(m.IsPaused),pc=int(cpu.PC.RawValue))
timer.Cancel()
Console.WriteLine('BLACKWALL_CANDIDATE_INITIAL_STOP '+json.dumps(initial_result))
"""


def derive_initial_stop(stock, profile):
    start = stock.index('start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)\n')
    end = stock.index('wire=dict(', start)
    initial = INITIAL_STOP.replace('INITIAL_US', str(INITIAL_BOOT_US)).replace(
        'HOST_SECONDS', str(profile['budgets']['initial_host_seconds']))
    result = stock[:start] + initial + stock[end:]
    anchor = ' if not clean() or g.UartPowers[0].Phase'
    if result.count(anchor) != 1:
        raise ValueError('Expected one original touch readiness guard')
    return result.replace(anchor,
        f" if not initial_result['fired'] or initial_stop-start!={INITIAL_BOOT_US * 1000} or "
        "m.IsAborted or cpu.IsHalted or not m.IsPaused:"
        "raise Exception('initial virtual boot interval did not complete')\n" + anchor, 1)


def verify_bytes(data, pin, label):
    if len(data) != pin['bytes'] or hashlib.sha256(data).hexdigest() != pin['sha256']:
        raise ValueError(f'{label} hash or size differs from its pin')
    if 'sp' in pin and struct.unpack_from('<II', data) != (pin['sp'], pin['reset']):
        raise ValueError(f'{label} vectors differ from its pin')
    return data


def read_pinned(path, pin):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), 'rb') as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != pin['bytes']:
            raise ValueError(f'{path.name} must be a regular file of the pinned size')
        return verify_bytes(source.read(pin['bytes'] + 1), pin, path.name)


def inputs():
    if boot.sha(boot.PROFILE) != PROFILE_SHA256:
        raise ValueError('Canonical profile differs from its pin')
    profile = boot.read_json(boot.PROFILE)
    boot.validate_profile(profile)
    components = {}
    for name, pin in profile['components'].items():
        path = boot.checked_path(boot.ROOT, pin['path'])
        data = path.read_bytes()
        if pin['origin'] != 'repo' or hashlib.sha256(data).hexdigest() != pin['sha256']:
            raise ValueError(f'Canonical component differs from its pin: {name}')
        components[name] = data
    return profile, components


def main_pin(profile, lane):
    return CANDIDATE if lane == 'faceclaw38' else profile['assets']['main']


def lane_components(profile, stock, lane):
    runtime = derive_initial_stop(stock['run.py'].decode(), profile)
    size = main_pin(profile, lane)['bytes']
    anchor = 'policy.Attach()'
    if runtime.count(anchor) != 1:
        raise ValueError('Expected one original memory policy attachment')
    runtime = runtime.replace(anchor, anchor + '\n'
        "File.WriteAllBytes('/work-output/initial-guest-boot.bin',bus.ReadBytes(0x410000,149773,True))\n"
        f"File.WriteAllBytes('/work-output/initial-guest-main.bin',bus.ReadBytes(0x438000,{size},True))", 1)
    assembly = "clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallMemoryPolicy').Assembly)"
    runtime = runtime.replace(assembly, assembly + '\n'
        "clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallCandidateInitialStop').Assembly)\n"
        "from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallCandidateInitialStop", 1)
    if lane == 'faceclaw38':
        stock_main = profile['assets']['main']
        size = str(stock_main['bytes'])
        pc = f"{stock_main['reset'] & ~1:#x}"
        if runtime.count(size) != 2 or runtime.count(pc) != 1:
            raise ValueError('Stock runtime no longer has the reviewed observation anchors')
        runtime = runtime.replace(size, str(CANDIDATE['bytes'])).replace(pc, f"{CANDIDATE['reset'] & ~1:#x}")
    boot.validate_runtime(runtime)
    probe = stock['probe.resc']
    include = b'include @/work/run.py'
    if probe.count(include) != 1:
        raise ValueError('Expected one original runtime include')
    probe = probe.replace(include, f'include @/work/{TIMER_COMPONENT}\n'.encode() + include, 1)
    return {**stock, 'run.py': runtime.encode(), 'probe.resc': probe,
            TIMER_COMPONENT: (boot.ROOT / 'tools' / TIMER_COMPONENT).read_bytes()}


def prepare(root, lane, profile, components, original_boot, main, *, derive=lane_components):
    folder = root / lane
    folder.mkdir(mode=0o700)
    (folder / 'exports').mkdir(mode=0o700)
    ref = folder / 'reference'
    ref.mkdir(mode=0o700)
    scripts = folder / 'scripts'
    scripts.mkdir(mode=0o700)
    for name, data in derive(profile, components, lane).items():
        (scripts / name).write_bytes(data)
    assets = {'boot': folder / 'input-boot.bin', 'main': ref / 'main.bin'}
    for name, path in assets.items():
        path.write_bytes(original_boot if name == 'boot' else main)
    for name in ('sram', 'itcm'):
        pin = profile['assets'][name]
        data = synthetic_initial_memory(name, pin)
        path = ref / f'{name}-fill.bin'
        path.write_bytes(verify_bytes(data, pin, name))
        assets[name] = path
    command = lane_command(folder, profile)
    boot.write_json(folder / 'launcher.json', {'command': command})
    return command


def lane_command(folder, profile):
    scripts = folder / 'scripts'
    assets = {'boot': folder / 'input-boot.bin', 'main': folder / 'reference' / 'main.bin'}
    command = boot.command_for(scripts, assets, profile['image_id'])
    # Only the exports directory is writable from inside the container.
    work_output = f'type=bind,source={scripts / "exports"},target=/work-output'
    command[command.index(work_output)] = f'type=bind,source={folder / "exports"},target=/work-output'
    return command


def audit(folder, profile, components, lane, *, derive=lane_components):
    for name, data in derive(profile, components, lane).items():
        if (folder / 'scripts' / name).read_bytes() != data:
            raise ValueError(f'Generated component changed: {name}')
    pin = main_pin(profile, lane)
    original_boot = profile['assets']['boot']
    for name, path, expected in (
        ('boot', folder / 'input-boot.bin', original_boot),
        ('main', folder / 'reference' / 'main.bin', pin),
        ('sram', folder / 'reference' / 'sram-fill.bin', profile['assets']['sram']),
        ('itcm', folder / 'reference' / 'itcm-fill.bin', profile['assets']['itcm']),
    ):
        read_pinned(path, expected)
    if boot.read_json(folder / 'launcher.json')['command'] != lane_command(folder, profile):
        raise ValueError('Saved launcher differs from the isolated launch contract')
    out = folder / 'exports'
    started = boot.read_json(folder / 'renode.process.json')['status'] == 'removed'
    if not started:
        raise ValueError('Owned container removal unverified')
    for prefix in ('initial-', ''):
        read_pinned(out / f'{prefix}guest-boot.bin', original_boot)
        read_pinned(out / f'{prefix}guest-main.bin', pin)
    log = (folder / 'renode.log').read_text()
    records = {name: boot.logged_json(log, tag) for name, tag in RECORDS.items()}
    for name, record in records.items():
        if not boot.same(boot.read_json(out / name), record):
            raise ValueError(f'Native export differs from its log: {name}')
    native = records['boot-reset.json']
    context_rows = records['handoff-context.json']['contexts']
    context = {row['label']: row for row in context_rows}
    if len(context) != len(context_rows):
        raise ValueError('Duplicate boot context')
    expected = {
        'boot-reset': (original_boot['reset'] & ~1, original_boot['address']),
        'stock-handoff': (dict(boot.BOOT_POINTS)['stock-handoff'], original_boot['address']),
        'main-reset': (pin['reset'] & ~1, pin['address']),
    }
    sequence = []
    for label, (pc, vtor) in expected.items():
        if label not in context:
            break
        row = context[label]
        if (row['pc'], row['vtor']) != (pc, vtor):
            raise ValueError(f'{label} context differs from its vector or address')
        if label.endswith('reset') and row['sp'] != (original_boot if label == 'boot-reset' else pin)['sp']:
            raise ValueError(f'{label} stack differs from its pin')
        sequence.append(row)
    if len(sequence) != len(context) or native['events_dropped'] or any(
        old['sequence'] >= new['sequence'] for old, new in zip(sequence, sequence[1:])
    ):
        raise ValueError('Incomplete or unordered boot observations')
    for row in sequence:
        if not any(event['sequence'] == row['sequence'] and event['label'] == row['label']
                   and event['pc'] == row['pc'] for event in native['events']):
            raise ValueError('Boot contexts differ from the execution-event stream')
    if sequence and (sequence[0]['msp'], sequence[0]['psp'], sequence[0]['control']) != (original_boot['sp'], 0, 0):
        raise ValueError('Original boot stack lineage differs from the reset vector')
    if len(sequence) == 3:
        _, handoff, main = sequence
        if (handoff['control'] != 2 or main['control'] != 2 or main['msp'] != handoff['msp']
                or main['psp'] != pin['sp'] or main['process_stack_selected'] is not True):
            raise ValueError('Observed main does not inherit the original handoff CPU context')
    timer = boot.logged_json(log, 'BLACKWALL_CANDIDATE_INITIAL_STOP ')
    wire = records['wire-activation.json']
    if timer['aborted'] or timer['halted']:
        if (timer['stop'] != native['virtual_ticks'] or timer['pc'] != native['pc']
                or wire['stages'] or wire['requests'] or wire['replies'] or 'touch' in wire):
            raise ValueError('CPU or virtual input evidence changed after the initial stop')
    screen = records['screen.json']
    boundary = [{'kind': 'strict-peripheral', **row} for row in native['guards'] if row['accesses']]
    if native['policy']['violations']:
        boundary.append({'kind': 'memory-policy', **native['policy']})
    if native['system_control_violations']:
        boundary.append({'kind': 'system-control', 'violations': native['system_control_violations']})
    rtc = records['delegated-guards.json']['rtc_accesses']
    if rtc:
        boundary.append({'kind': 'rtc-guard', 'accesses': rtc})
    faults = {name: native[name] for name in ('cfsr', 'hfsr') if native[name]}
    multiple_guard_hits = len(boundary) > 1 or any(
        row.get('accesses', row.get('violations', 1)) > 1 for row in boundary
    )
    if boundary and (faults or multiple_guard_hits):
        outcome = 'ambiguous-stop'
    elif boundary:
        outcome = 'modeled-boundary'
    else:
        outcome = 'cpu-fault' if faults else 'unknown-stop'
    frame = None
    if wire['completed']:
        if (boundary or faults or len(sequence) != 3 or timer['aborted'] or timer['halted']
                or not timer['fired'] or timer['stop'] - timer['start'] != INITIAL_BOOT_US * 1000):
            raise ValueError('First frame reported without clean, timed original boot lineage')
        raw = (out / 'complete-screen.bin').read_bytes()
        if not boot.valid_wire(wire) or not boot.valid_frame(screen, raw, (out / 'main-state-sram.bin').read_bytes()):
            raise ValueError('First frame or external inputs lack same-run raw evidence')
        frame = hashlib.sha256(raw).hexdigest()
        outcome = 'first-frame'
    return {'lane': lane, 'outcome': outcome, 'contexts': sequence, 'stop_pc': native['pc'],
            'initial_virtual_ticks': timer['stop'] - timer['start'], 'initial_stop': timer,
            'stop_ticks': native['virtual_ticks'],
            'wire_error': wire.get('error'), 'boundary': boundary, 'cpu_faults': faults,
            'handoff_observed': len(sequence) >= 2, 'frame_sha256': frame}


def check_pair(stock, candidate):
    stock_contexts = stock['contexts']
    candidate_contexts = candidate['contexts']
    if any(not contexts or contexts[0]['label'] != 'boot-reset'
           for contexts in (stock_contexts, candidate_contexts)):
        raise ValueError('Both lanes must observe the original boot reset')
    shared_count = min(2, len(stock_contexts), len(candidate_contexts))
    if stock_contexts[:shared_count] != candidate_contexts[:shared_count]:
        raise ValueError('Common observed boot contexts differ between the lanes')


def compare(args, *, prepare_lane=prepare, audit_lane=audit, stream=True):
    profile, components = inputs()
    stock = read_pinned(args.stock_main, profile['assets']['main'])
    original_boot = read_pinned(args.boot, profile['assets']['boot'])
    package = read_pinned(args.package, PACKAGE)
    raw, = (part.payload[32:] for part in parse_bundle(package) if part.type_id == 0)
    verify_bytes(raw, CANDIDATE, 'candidate raw main')
    image = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}', profile['image_id']],
                                    text=True, timeout=15).strip()
    if image != profile['image_id']:
        raise ValueError('Renode image differs from the canonical pin')
    root = args.output.resolve()
    if root.is_relative_to(boot.ROOT):
        raise ValueError('Use a new private output directory outside the repository')
    root.mkdir(mode=0o700)
    reports = []
    for lane, main in (('stock24', stock), ('faceclaw38', raw)):
        folder = root / lane
        try:
            command = prepare_lane(root, lane, profile, components, original_boot, main)
            execute(command, folder, 'renode', timeout=profile['budgets']['docker_seconds'], stream=stream)
            report = audit_lane(folder, profile, components, lane)
            if reports:
                check_pair(reports[0], report)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
            report = {'lane': lane, 'outcome': 'evidence-incomplete', 'error': str(error)}
        reports.append(report)
        boot.write_json(root / 'comparison.json', {'lanes': reports})
        print(f"{lane}: {report['outcome']}", flush=True)
        if lane == 'stock24' and report['outcome'] != 'first-frame':
            break
    return 0 if len(reports) == 2 and reports[-1]['outcome'] in ('first-frame', 'modeled-boundary') else 1


def cli(*, run_compare=compare, audit_lane=audit):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run = parser.add_mutually_exclusive_group(required=True)
    run.add_argument('--audit', action='store_true', help='Recheck raw evidence without Docker')
    run.add_argument('--package', type=Path, help='Exact retained Faceclaw 38 EVENOTA package')
    parser.add_argument('--boot', type=Path)
    parser.add_argument('--stock-main', type=Path)
    args = parser.parse_args()
    try:
        if args.audit:
            profile, components = inputs()
            stock = audit_lane(args.output.resolve() / 'stock24', profile, components, 'stock24')
            print(f"stock24: {stock['outcome']}")
            if stock['outcome'] != 'first-frame':
                return 1
            candidate = audit_lane(args.output.resolve() / 'faceclaw38', profile, components, 'faceclaw38')
            check_pair(stock, candidate)
            print(f"faceclaw38: {candidate['outcome']}")
            return 0 if candidate['outcome'] in ('first-frame', 'modeled-boundary') else 1
        if args.boot is None or args.stock_main is None:
            parser.error('--package requires --boot and --stock-main')
        return run_compare(args)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(cli())
