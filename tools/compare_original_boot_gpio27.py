"""Compare original boot with one qualified Faceclaw startup GPIO27 HIGH read."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_xip as xip

gpio = xip.gpio
original = xip.original
boot = xip.boot
SOURCE = Path(__file__).with_name('renode-original-boot-gpio27.cs')
WINDOWS = {
    'stock24': (0x49668c, 0x4fc8a4, 0x50511a),
    'faceclaw38': (0x48a7a4, 0x5574cc, 0x52f0be),
}
WINDOW_PINS = {
    'stock24': ('c957352ea17e9ec903a24b670bbcb7067d5a79d050d85eb994566e900c21b8d6', '250368a39cf1c127dbf583bec55a65c1425dc6264ed11e80264f45237363f1b8', '0a93dd28c42b6e99128558a6277251ec0d8dfc5beb19764c6ca65a4b11efe7c4'),
    'faceclaw38': ('c957352ea17e9ec903a24b670bbcb7067d5a79d050d85eb994566e900c21b8d6', 'a02ae78bc5e78b7033017058089373b30edc1edab95593276674ae770c0102bf', '2cf65fe1e5bdf8c878c95c3fc5a21ba7c13d066cb9c10de8de72f4585f26354c'),
}
# Observe the actual HAL return, original caller condition and HIGH branch target.
POINTS = (
    ('gpio27-startup-entry', 0x52f0be),
    ('gpio27-hal-return', 0x5574d0),
    ('gpio27-wrapper-return', 0x52f0c2),
    ('gpio27-low-service', 0x52f0ce),
    ('gpio27-startup-bypass', 0x52f116),
)
RECORD = 'BLACKWALL_BOOT_GPIO27_STARTUP '
NAME = 'gpio27-startup.json'


def check_windows(main, lane, pin):
    original.verify_bytes(main, pin, lane)
    for address, size, expected in zip(WINDOWS[lane], (18, 4, 4), WINDOW_PINS[lane]):
        offset = address - pin['address']
        if hashlib.sha256(main[offset:offset + size]).hexdigest() != expected:
            raise ValueError('Original startup GPIO27 reader or caller bytes differ from their pin')


def derive(profile, components, lane):
    files = xip.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    model = files['strict.cs'].decode()
    call = 'return TryRuntimeTouchSample(LastTouchContextPin,LastTouchContextPc,configured,runtimeTouchSource,out value);'
    model = gpio.replace_once(model, call, '''{
                    if(StartupTouchComparison != null && cpu.PC.RawValue == 0x48a7a4)
                        return StartupTouchComparison.TrySample(cpu, configured, runtimeTouchSource, this, out value);
                    ''' + call + '''
                }''')
    anchor = '        public bool TryTouchSample(uint pin,uint pc,bool configured,out uint value)'
    model = gpio.replace_once(model, anchor, '        public BlackwallOriginalBootGpio27 StartupTouchComparison { get; set; }\n' + anchor)
    files['strict.cs'] = (model + '\n' + SOURCE.read_text()).encode()

    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = '''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootGpio27
def startup_touch_lineage():
 points=dict((str(p.Label),int(p.Hits)) for p in observer.Points)
 return role_lineage() and role_input.Reads==5 and m['sysbus.xip_guard'].FontHeaderReads==2 and points['gpio27-startup-entry']==1
startup_touch=BlackwallOriginalBootGpio27(m,Func[bool](startup_touch_lineage))
role_input.StartupTouchComparison=startup_touch
'''
    setup += ''.join(f'observer.AddPoint({label!r}, {pc})\n' for label, pc in POINTS)
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = gpio.replace_once(runtime, output, output + f"""
touch_source=m['sysbus.guard'].GpioInterrupts
startup_result=dict(sample=None if startup_touch.Sample is None else [int(word) for word in startup_touch.Sample],touch_reads=int(role_input.TouchReads),touch_budget=int(role_input.TouchReadBudget),falling_edges=int(touch_source.FallingEdges))
File.WriteAllText('/work-output/{NAME}',json.dumps(startup_result))
Console.WriteLine({RECORD!r}+json.dumps(startup_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile, lane))
    return gpio.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_startup(result, native):
    sample = result['sample']
    if result['touch_budget'] != 2 or not 0 <= result['touch_reads'] <= 2:
        raise ValueError('Startup GPIO27 changes the original touch budget')
    if sample is None:
        return False
    if len(sample) != 13:
        raise ValueError('Unexpected GPIO27 sample shape')
    output = sample[5]
    if not 0x20000000 <= output <= 0x2037fff0 or output & 3 or sample != [
        0x48a7a4, 0x5574d1, 27, 0x40010404, 0, output, output,
        0x438000, 0x52f0c3, 0x53, 0x08000000, 1, 0,
    ]:
        raise ValueError('GPIO27 sample differs from the original HIGH startup context')
    if result['touch_reads'] < 1:
        raise ValueError('Accepted GPIO27 startup sample did not consume a touch read')
    observed = [event for event in native['events'] if event['label'].startswith('gpio27-')]
    expected = [POINTS[index] for index in (0, 1, 2, 4)]
    if [(event['label'], event['pc']) for event in observed] != expected[:len(observed)]:
        raise ValueError('Unexpected original GPIO27 startup branch')
    if len(observed) >= 2 and observed[1]['r0'] != 0:
        raise ValueError('GPIO HAL did not return success')
    if len(observed) >= 3 and observed[2]['r0'] != 0:
        raise ValueError('GPIO startup wrapper did not return success')
    earlier = [event['sequence'] for event in native['events'] if event['label'] == 'xip-cleared-1']
    if (not observed or len(earlier) != 1 or earlier[0] >= observed[0]['sequence']
            or any(a['sequence'] >= b['sequence'] for a, b in zip(observed, observed[1:]))):
        raise ValueError('Startup GPIO27 observations lack their original XIP lineage')
    if len(observed) == len(expected) and observed[-1]['r0'] != 1:
        raise ValueError('Original startup branch did not observe HIGH')
    return len(observed) == len(expected)


def audit(folder, profile, components, lane, *, reference, derive_lane=derive):
    report = xip.audit(folder, profile, components, lane, reference=reference, derive_lane=derive_lane)
    for prefix in ('initial-', ''):
        check_windows((folder / 'exports' / f'{prefix}guest-main.bin').read_bytes(),
                      lane, original.main_pin(profile, lane))
    if lane == 'stock24':
        return report
    result = boot.read_json(folder / 'exports' / NAME)
    if not boot.same(result, boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
        raise ValueError('GPIO27 startup export differs from its native log')
    result['original_high_branch'] = verify_startup(result, boot.read_json(folder / 'exports/boot-reset.json'))
    report['gpio27_startup'] = result
    return report


def audit_reference(matched, prior, profile, components):
    reference = xip.audit_reference(matched, profile, components)
    stock = xip.audit(prior / 'stock24', profile, components, 'stock24', reference=reference,
                      allow_initial_observer=True)
    candidate = xip.audit(prior / 'faceclaw38', profile, components, 'faceclaw38', reference=reference,
                          allow_initial_observer=True)
    original.check_pair(stock, candidate)
    guards = candidate['boundary']
    exports = prior / 'faceclaw38/exports'
    native = boot.read_json(exports / 'boot-reset.json')
    state = boot.read_json(exports / 'main-input-state.json')
    log = (prior / 'faceclaw38/renode.log').read_text()
    if not boot.same(state, boot.logged_json(log, 'BLACKWALL_MAIN_INPUT_STATE ')):
        raise ValueError('Reference GPIO state differs from its native log')
    registers = native['registers']
    if (stock['outcome'] != 'first-frame' or candidate['outcome'] != 'modeled-boundary'
            or candidate['stop_pc'] != 0x48a7a4 or native['vtor'] != 0x438000
            or (registers[0], registers[1], registers[2], registers[3], registers[14])
            != (27, 0x40010404, registers[13], 0, 0x5574d1)
            or state['gpio']['pad27'] != 0x53 or state['gpio']['pin27'] is not True
            or state['touch']['EventFramesCompleted'] != 0 or candidate['initial_stop']['fired']
            or [(g['name'], g['address'], g['width'], g['operation']) for g in guards]
            != [('guard', 0x40010404, 4, 'read')]):
        raise ValueError('Reference lacks the original early Faceclaw GPIO27 guard')
    return stock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True, help='Existing matched GPIO156 capture')
    parser.add_argument('--xip-reference', type=Path, required=True, help='Existing XIP diagnosis capture')
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit', action='store_true', help='Recheck retained evidence without Docker')
    mode.add_argument('--package', type=Path, help='Exact retained Faceclaw 38 EVENOTA package')
    parser.add_argument('--boot', type=Path)
    parser.add_argument('--stock-main', type=Path)
    args = parser.parse_args()
    try:
        profile, components = original.inputs()
        reference = audit_reference(args.reference.resolve(), args.xip_reference.resolve(), profile, components)
        audit_lane = partial(audit, reference=reference)
        if args.audit:
            stock = audit_lane(args.output.resolve() / 'stock24', profile, components, 'stock24')
            candidate = audit_lane(args.output.resolve() / 'faceclaw38', profile, components, 'faceclaw38')
            original.check_pair(stock, candidate)
            print(f"stock24: {stock['outcome']}")
            print(f"faceclaw38: {candidate['outcome']}")
        else:
            if args.boot is None or args.stock_main is None:
                parser.error('--package requires --boot and --stock-main')
            status = original.compare(args, prepare_lane=prepare, audit_lane=audit_lane, stream=False)
            if status:
                return status
            candidate = boot.read_json(args.output / 'comparison.json')['lanes'][-1]
        return 0 if (candidate['outcome'] in ('first-frame', 'modeled-boundary')
                     and candidate['gpio27_startup']['original_high_branch']) else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
