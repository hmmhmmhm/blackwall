"""Compare original boot through the existing EM9305 reset-handshake hypothesis."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_iom6 as iom

gpio = iom.gpio
original = iom.original
boot = iom.boot
SOURCE = Path(__file__).with_name('renode-original-boot-gpio117-observer.cs')
FALL = 0x54a54a
RISE = 0x54a572
ADDRESS = 0x40010410
POINTS = (
    ('gpio117-assert-call', 0x54a528),
    ('gpio117-release-call', 0x54a536),
    ('gpio117-exit-low-wait', 0x54a566),
    ('gpio117-exit-high-wait', 0x54a586),
)
WINDOWS = {'stock24': (0x501bf2, 0x501c1a), 'faceclaw38': (FALL, RISE)}
WINDOW_PINS = (
    'fceca65bed299af1010918659b7693c4f4fb1ff695eb22a4b9621f2cf195bc2c',
    '1c46d6d4811b6885626aff2306655ea47e6946a86fc537f9d6ea2f5b0b15b788',
)
NAME = 'gpio117-reset.json'
RECORD = 'BLACKWALL_BOOT_GPIO117_RESET '


def check_windows(main, lane, pin):
    iom.check_windows(main, lane, pin)
    for address, expected in zip(WINDOWS[lane], WINDOW_PINS):
        offset = address - pin['address']
        if hashlib.sha256(main[offset:offset + 14]).hexdigest() != expected:
            raise ValueError('Original GPIO117 condition differs from its instruction pin')


def derive(profile, components, lane):
    files = iom.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    board = files['board.repl'].decode()
    block = ('    profile: "nominal-reset-hypothesis"\n'
             '    fallPc: 0x501bf2\n    risePc: 0x501c1a\n    headerPc: 0x50190c\n')
    files['board.repl'] = gpio.replace_once(
        board, block, block.replace('0x501bf2', '0x54a54a').replace('0x501c1a', '0x54a572')).encode()
    files['strict.cs'] += b'\n' + SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = '''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootGpio117Observer
reset=m['sysbus.guard'].Em9305Reset
gpio117=BlackwallOriginalBootGpio117Observer(cpu,reset)
'''
    setup += ''.join(f'observer.AddPoint({label!r}, {pc})\n' for label, pc in POINTS)
    runtime = gpio.replace_once(runtime, start, setup + start)
    timer_output = "Console.WriteLine('BLACKWALL_CANDIDATE_INITIAL_STOP '+json.dumps(initial_result))"
    runtime = gpio.replace_once(runtime, timer_output, '''if initial_result['aborted'] or initial_result['halted']:
 initial_result['immediate']=dict(ticks=initial_stop,registers=[int(cpu.GetRegister(n).RawValue) for n in range(16)],instructions=int(cpu.ExecutedInstructions),vtor=int(cpu.VectorTableOffset))
''')
    native_timer = '''if 'immediate' in initial_result:
 initial_result['stop']=result['virtual_ticks']
''' + timer_output
    output = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = gpio.replace_once(runtime, output, native_timer + '\n' + output)
    runtime = gpio.replace_once(runtime, output, output + f"""
def reset_fields(fields):
 return None if fields is None else dict((str(item.Key),int(item.Value)) for item in fields)
def reset_phases(phases):
 return dict((str(item.Key),reset_fields(item.Value)) for item in phases)
reset_result=dict(profile=str(reset.Profile),minimum_us=int(reset.MinimumResetMicroseconds),busy_us=int(reset.BusyAfterMicroseconds),ready_us=int(reset.ReadyAfterMicroseconds),asserted=reset_fields(gpio117.Asserted),released=reset_fields(gpio117.Released),fall_reads=int(gpio117.FallReads),rise_reads=int(gpio117.RiseReads),fall=reset_phases(gpio117.FallPhases),rise=reset_phases(gpio117.RisePhases),samples=int(reset.Samples))
File.WriteAllText('/work-output/{NAME}',json.dumps(reset_result))
Console.WriteLine({RECORD!r}+json.dumps(reset_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile, lane))
    return gpio.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_reset(result, native, *, extra_samples=0, later_retention=0):
    if (result['profile'], result['minimum_us'], result['busy_us'], result['ready_us']) != (
        'nominal-reset-hypothesis', 1, 10, 1000
    ):
        raise ValueError('Virtual reset profile differs from the matched board')
    assert_edge, release = result['asserted'], result['released']
    events = [event for event in native['events'] if event['label'].startswith('gpio117-')]
    if [(event['label'], event['pc']) for event in events] != list(POINTS[:len(events)]):
        raise ValueError('Original GPIO117 reset branch or call order differs')
    if assert_edge is None or release is None:
        return False
    earlier = [event['sequence'] for event in native['events'] if event['label'] == 'iom6-retention-return']
    if (len(events) < 2 or len(earlier) != 1 + later_retention or earlier[0] >= events[0]['sequence']
            or (later_retention and earlier[1] <= events[-1]['sequence'])
            or any(a['sequence'] >= b['sequence'] for a, b in zip(events, events[1:]))):
        raise ValueError('GPIO117 reset lacks original retention and GPIO93 call lineage')
    if ([event['r0'] for event in events[:2]] != [93, 93]
            or assert_edge['pc'] != 0x54a52c or release['pc'] != 0x54a53a
            or assert_edge['held'] != 1 or assert_edge['released'] != 0
            or release['held'] != 0 or release['released'] != 1
            or assert_edge['asserted_at'] != release['asserted_at']
            or release['released_at'] - release['asserted_at'] < result['minimum_us']
            or release['writes'] != assert_edge['writes'] + 1):
        raise ValueError('Original GPIO93 reset writes did not produce the modeled pulse')
    for name, pc in (('fall', FALL), ('rise', RISE)):
        phases = result[name]
        if not len(phases) <= result[f'{name}_reads'] <= 0x7531:
            raise ValueError('Original GPIO117 wait exceeded its polling bounds')
        for phase, sample in phases.items():
            elapsed = sample['last_us'] - release['released_at']
            expected = ('high-impedance', 0x00200000) if 0 <= elapsed < result['busy_us'] else (
                ('busy-low', 0) if result['busy_us'] <= elapsed < result['ready_us'] else ('ready-high', 0x00200000))
            if (elapsed < 0 or (phase, sample['r0']) != expected or sample['pc'] != pc + 2
                    or sample['last_pc'] != pc or sample['r6'] != ADDRESS or sample['vtor'] != 0x438000
                    or sample['held'] != 0 or sample['released'] != 1 or sample['writes'] != release['writes']):
                raise ValueError('Original GPIO117 sample differs from the time-qualified reset owner')
    if len(events) == len(POINTS):
        if ([event['r0'] for event in events[2:]] != [0, 1]
                or 'busy-low' not in result['fall'] or 'ready-high' not in result['rise']
                or result['samples'] != result['fall_reads'] + result['rise_reads'] + extra_samples
                or result['fall']['busy-low']['samples'] >= result['rise']['ready-high']['samples']):
            raise ValueError('GPIO117 did not observe the original low-then-high transition')
        return True
    return False


def verify_abort_clock(timer, native):
    immediate = timer['immediate']
    ticks = immediate['ticks']
    # The pinned board reports the final stop at its 100 us synchronization boundary.
    # Require that exact boundary or equality, and the same halted guest witness.
    quantum = 100_000
    next_sync = ((ticks + quantum - 1) // quantum) * quantum
    if (not timer['paused'] or timer['fired'] or not timer['start'] <= ticks <= timer['stop']
            or timer['stop'] not in (ticks, next_sync)
            or timer['stop'] - timer['start'] >= original.INITIAL_BOOT_US * 1000
            or timer['stop'] != native['virtual_ticks'] or timer['pc'] != native['pc']
            or immediate['registers'][15] != native['pc']
            or immediate['registers'] != native['registers'] or immediate['instructions'] != native['instructions']
            or immediate['vtor'] != native['vtor']):
        raise ValueError('GPIO117 abort and settled-clock witnesses differ in state or synchronization')



def audit(folder, profile, components, lane, *, reference, derive_lane=derive, extra_samples=0, later_retention=0):
    report = iom.audit(folder, profile, components, lane, reference=reference, derive_lane=derive_lane, later_retention=later_retention)
    output = folder / 'exports'
    for prefix in ('initial-', ''):
        check_windows((output / f'{prefix}guest-main.bin').read_bytes(),
                      lane, original.main_pin(profile, lane))
    if lane == 'stock24':
        return report
    result = boot.read_json(output / NAME)
    if not boot.same(result, boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
        raise ValueError('GPIO117 reset export differs from its native log')
    native = boot.read_json(output / 'boot-reset.json')
    timer = report['initial_stop']
    if timer['aborted'] or timer['halted']:
        verify_abort_clock(timer, native)
    result['original_handshake_observed'] = verify_reset(result, native, extra_samples=extra_samples, later_retention=later_retention)
    report['gpio117_reset'] = result
    return report


def audit_reference(matched, prior_xip, prior_gpio27, prior_iom, profile, components):
    reference = iom.audit_reference(matched, prior_xip, prior_gpio27, profile, components)
    stock = iom.audit((prior_iom / 'stock24').resolve(), profile, components, 'stock24', reference=reference)
    candidate = iom.audit(prior_iom / 'faceclaw38', profile, components, 'faceclaw38', reference=reference)
    original.check_pair(stock, candidate)
    candidate_folder = prior_iom / 'faceclaw38'
    exports = candidate_folder / 'exports'
    native = boot.read_json(exports / 'boot-reset.json')
    state = boot.read_json(exports / 'main-input-state.json')
    if not boot.same(state, boot.logged_json((candidate_folder / 'renode.log').read_text(), 'BLACKWALL_MAIN_INPUT_STATE ')):
        raise ValueError('Reference GPIO117 state differs from its native log')
    if (stock['outcome'] != 'first-frame' or candidate['outcome'] != 'modeled-boundary'
            or not candidate['iom6_retention']['original_return_observed'] or candidate['stop_pc'] != FALL
            or native['vtor'] != 0x438000 or native['registers'][6] != ADDRESS
            or native['registers'][14] != 0x54a53b or state['gpio']['pad117'] != 0x2093
            or [(g['name'], g['address'], g['width'], g['operation']) for g in candidate['boundary']]
            != [('guard', ADDRESS, 4, 'read')]):
        raise ValueError('Reference lacks the original Faceclaw GPIO117 fall-read boundary')
    return stock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--xip-reference', type=Path, required=True)
    parser.add_argument('--gpio27-reference', type=Path, required=True)
    parser.add_argument('--iom6-reference', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit', action='store_true')
    mode.add_argument('--package', type=Path)
    parser.add_argument('--boot', type=Path)
    parser.add_argument('--stock-main', type=Path)
    args = parser.parse_args()
    try:
        profile, components = original.inputs()
        reference = audit_reference(args.reference.resolve(), args.xip_reference.resolve(),
                                    args.gpio27_reference.resolve(), args.iom6_reference.resolve(), profile, components)
        audit_lane = partial(audit, reference=reference)
        if args.audit:
            stock = audit_lane((args.output.resolve() / 'stock24').resolve(), profile, components, 'stock24')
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
                     and candidate['gpio117_reset']['original_handshake_observed']) else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
