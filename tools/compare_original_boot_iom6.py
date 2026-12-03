"""Compare original boot with the existing IOM6 retention response at the Faceclaw reader."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import struct
import subprocess
import sys

import compare_original_boot_gpio27 as gpio27

gpio = gpio27.gpio
original = gpio27.original
boot = gpio27.boot
SOURCE = Path(__file__).with_name('renode-original-boot-iom6-observer.cs')
PC = 0x57ab2a
STORE_AFTER = 0x57ab32
CALL = 0x54a10a
HANDLE = 0x2003f920
ADDRESS = 0x40056234
REPRESENTATIVE = 0x8c40
NAME = 'iom6-retention.json'
RECORD = 'BLACKWALL_BOOT_IOM6_RETENTION '
WINDOW = 'cba26495561c0adefd8e84a6b531dcc440c60b5d1c8b9304e6e09c5f93d9fe85'
CALLS = {
    'stock24': (0x581e82, 0x5017b2, 'b0089b7a5dcd5c4539edf6ac2fb88793033fe98119eb4e06e0cf32d6a0b3f340'),
    'faceclaw38': (PC, CALL, 'f39f8407cc3aaa81f9f82fba5397a9f9284dec960d47861c098803fecfcc6e21'),
}
POINTS = (
    ('iom6-retention-call', CALL),
    ('iom6-retention-return', CALL + 4),
)


def check_windows(main, lane, pin):
    gpio27.check_windows(main, lane, pin)
    read, call, call_pin = CALLS[lane]
    for address, length, expected in ((read, 12, WINDOW), (call, 4, call_pin)):
        offset = address - pin['address']
        if hashlib.sha256(main[offset:offset + length]).hexdigest() != expected:
            raise ValueError('Original IOM6 retention call or reader differs from its pin')


def derive(profile, components, lane):
    files = gpio27.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    board = files['board.repl'].decode()
    block = ('    spiWordPeer: spi_header\n    cqStartupRetentionPc: 0x581e82\n'
             '    IRQ -> nvic@12\n')
    files['board.repl'] = gpio.replace_once(board, block, block.replace('0x581e82', '0x57ab2a')).encode()
    files['strict.cs'] += b'\n' + SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = '''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootIom6Observer
iom6=m['sysbus.iom6']
retention=BlackwallOriginalBootIom6Observer(m,cpu,iom6,observer)
'''
    setup += ''.join(f'observer.AddPoint({label!r}, {pc})\n' for label, pc in POINTS)
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = gpio.replace_once(runtime, output, output + f"""
def retention_fields(fields):
 return None if fields is None else dict((str(item.Key),int(item.Value)) for item in fields)
retention_result=dict(read_hits=int(retention.ReadHits),store_hits=int(retention.StoreHits),before=retention_fields(retention.Before),after=retention_fields(retention.After),reads=int(iom6.RetentionSnapshotReads),global_input=int(iom6.CommandQueue.InputLevels),per_disable=bool(iom6.CqRetentionPerDisable),budget=int(iom6.CqStartupRetentionBudget))
File.WriteAllText('/work-output/{NAME}',json.dumps(retention_result))
Console.WriteLine({RECORD!r}+json.dumps(retention_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile, lane))
    return gpio.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_retention(result, native, raw_ram, *, later_retention=0):
    if result['global_input'] != -1 or result['per_disable'] is not True or result['budget'] != 1:
        raise ValueError('IOM6 diagnostic changes global inputs or existing retention policy')
    before, after = result['before'], result['after']
    events = [event for event in native['events'] if event['label'].startswith('iom6-retention-')]
    expected_calls = POINTS * (1 + later_retention)
    if (later_retention not in (0,1,2,3,4)
            or [(event['label'], event['pc']) for event in events] != list(expected_calls[:len(events)])
            or (later_retention and len(events)!=len(expected_calls))):
        raise ValueError('Original IOM6 retention execution differs from the pinned call')
    if after is None:
        return False
    earlier = [event['sequence'] for event in native['events'] if event['label'] == 'gpio27-startup-bypass']
    if (not events or len(earlier) != 1 or earlier[0] >= events[0]['sequence']
            or any(a['sequence'] >= b['sequence'] for a, b in zip(events, events[1:]))):
        raise ValueError('IOM6 copy lacks ordered original startup lineage')
    if (result['read_hits'] != 1 + later_retention or result['store_hits'] != 1 + later_retention
            or before['sequence'] != events[0]['sequence'] or before['sequence'] != after['sequence']
            or before['instructions'] >= after['instructions']):
        raise ValueError('Original IOM6 read/store witnesses differ from the pinned calls')
    expected = dict(sp=0x200489a0, handle=HANDLE, module=6, vtor=0x438000, lr=CALL + 5,
                    global_input=-1, power_on=1, clock=0x1201, spi=0, dma_trigger=2,
                    submodule=0x20, config=2, software=64, pause_enable=0, irq_mask=0,
                    current=0, end=0, spi_quiescent=1)
    if any(snapshot[key] != value for snapshot in (before, after) for key, value in expected.items()):
        raise ValueError('IOM6 read/store context differs from the original retention contract')
    if (before['pc'] != PC or before['r1'] != 0x40056000 or before['reads'] != 0
            or before['epoch'] == before['last_epoch'] or after['pc'] != STORE_AFTER
            or after['r1'] != REPRESENTATIVE or after['saved'] != REPRESENTATIVE
            or after['flags'] != REPRESENTATIVE or after['reads'] != 1 or result['reads'] != 1 + later_retention
            or after['epoch'] != before['epoch'] or after['last_epoch'] != after['epoch']):
        raise ValueError('Original IOM6 copy or retention epoch differs from the model response')
    saved = HANDLE + 0x884 - 0x20000000
    if raw_ram[saved:saved + 4] != struct.pack('<I', REPRESENTATIVE):
        raise ValueError('Original retained CQFLAGS word differs from the stopped SRAM export')
    return len(events) == len(expected_calls)


def audit(folder, profile, components, lane, *, reference, derive_lane=derive, later_retention=0):
    report = gpio27.audit(folder, profile, components, lane, reference=reference, derive_lane=derive_lane)
    output = folder / 'exports'
    for prefix in ('initial-', ''):
        check_windows((output / f'{prefix}guest-main.bin').read_bytes(),
                      lane, original.main_pin(profile, lane))
    if lane == 'stock24':
        if report['stop_ticks'] != reference['stop_ticks']:
            raise ValueError('Stock first-frame time differs from the audited reference')
        return report
    result = boot.read_json(output / NAME)
    if not boot.same(result, boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
        raise ValueError('IOM6 retention export differs from its native log')
    result['original_return_observed'] = verify_retention(
        result, boot.read_json(output / 'boot-reset.json'), (output / 'main-state-sram.bin').read_bytes(), later_retention=later_retention)
    report['iom6_retention'] = result
    return report


def audit_reference(matched, prior_xip, prior_gpio27, profile, components):
    reference = gpio27.audit_reference(matched, prior_xip, profile, components)
    stock = gpio27.audit(prior_gpio27 / 'stock24', profile, components, 'stock24', reference=reference)
    candidate_folder = prior_gpio27 / 'faceclaw38'
    candidate = gpio27.audit(candidate_folder, profile, components, 'faceclaw38', reference=reference)
    original.check_pair(stock, candidate)
    output = candidate_folder / 'exports'
    native = boot.read_json(output / 'boot-reset.json')
    registers = native['registers']
    offset = HANDLE + 4 - 0x20000000
    if (stock['outcome'] != 'first-frame' or candidate['outcome'] != 'modeled-boundary'
            or not candidate['gpio27_startup']['original_high_branch'] or candidate['stop_pc'] != PC
            or native['vtor'] != 0x438000 or (registers[1], registers[4], registers[14])
            != (0x40056000, HANDLE, CALL + 5)
            or (output / 'main-state-sram.bin').read_bytes()[offset:offset + 4] != struct.pack('<I', 6)
            or [(g['name'], g['address'], g['width'], g['operation']) for g in candidate['boundary']]
            != [('iom6', ADDRESS, 4, 'cq-external-flags-unknown')]):
        raise ValueError('Reference lacks the original Faceclaw IOM6 retention boundary')
    return stock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--xip-reference', type=Path, required=True)
    parser.add_argument('--gpio27-reference', type=Path, required=True)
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
                                    args.gpio27_reference.resolve(), profile, components)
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
                     and candidate['iom6_retention']['original_return_observed']) else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
