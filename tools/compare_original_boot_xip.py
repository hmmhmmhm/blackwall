"""Compare original boot with the existing Faceclaw missing-font diagnosis enabled."""

import argparse
from functools import partial
from pathlib import Path
import subprocess
import sys

import compare_original_boot_gpio156 as gpio

original = gpio.original
boot = original.boot
RECORD = 'BLACKWALL_BOOT_XIP_DIAGNOSIS '
NAME = 'xip-diagnosis.json'
PROFILE = 'missing-font-magic-only'
STOCK_BLOCK = (
    '    fontHeaderProfile: "missing-font-magic-only"\n'
    '    primaryHeaderReadPc: 0x47605a\n'
    '    secondaryHeaderReadPc: 0x476134\n'
)
HEADERS = (
    (0x80100000, 0x47132c, 0x4713ca, 0x47140a, 0x200039a4),
    (0x80700000, 0x47140c, 0x471474, 0x4714b4, 0x200039c8),
)
MANAGER_PC = 0x4715f2


def derive(profile, components, lane, *, manager_pc=MANAGER_PC):
    files = gpio.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    if lane != 'faceclaw38':
        raise ValueError('Unknown XIP diagnosis lane')
    board = files['board.repl'].decode()
    if board.count(STOCK_BLOCK) != 1:
        raise ValueError('Expected one reviewed stock XIP configuration block')
    files['board.repl'] = board.replace(
        STOCK_BLOCK, STOCK_BLOCK.replace('0x47605a', '0x47132c').replace('0x476134', '0x47140c'), 1).encode()

    runtime = files['run.py'].decode()
    setup = ''
    for index, (_, read, invalid, cleared, descriptor) in enumerate(HEADERS):
        for name, pc in (('read', read), ('invalid', invalid), ('cleared', cleared)):
            setup += f"observer.AddPoint('xip-{name}-{index}', {pc})\n"
        setup += f"observer.CaptureSram(m, 'xip-cleared-{index}', {descriptor}, 1)\n"
    setup += f"observer.AddPoint('xip-manager-return', {manager_pc})\n"
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = gpio.replace_once(runtime, output, output + f"""
xip=m['sysbus.xip_guard']
descriptors=[]
for point in observer.Points:
 if str(point.Label).startswith('xip-cleared-') and point.Snapshot is not None:
  s=point.Snapshot
  descriptors.append(dict(label=str(point.Label),address=int(s.Address),sequence=int(s.Sequence),words=[int(word) for word in s.Words]))
diagnosis=dict(profile=str(xip.FontHeaderProfile),reads=int(xip.FontHeaderReads),last_pc=int(xip.LastFontHeaderPc),descriptors=descriptors)
File.WriteAllText('/work-output/{NAME}',json.dumps(diagnosis))
Console.WriteLine({RECORD!r}+json.dumps(diagnosis))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def verify_diagnosis(diagnosis, native, boundary):
    if diagnosis['profile'] != PROFILE:
        raise ValueError('Unexpected XIP diagnosis profile')
    reads = diagnosis['reads']
    if type(reads) is not int or not 0 <= reads <= len(HEADERS):
        raise ValueError('XIP reads exceeded the diagnostic budget')
    if diagnosis['last_pc'] != (HEADERS[reads - 1][1] if reads else 0):
        raise ValueError('Last accepted XIP PC differs from the ordered contract')

    events = [event for event in native['events'] if event['label'].startswith('xip-')]
    expected = []
    for index, (_, read, invalid, cleared, _) in enumerate(HEADERS):
        expected.extend([(f'xip-read-{index}', read), (f'xip-invalid-{index}', invalid),
                         (f'xip-cleared-{index}', cleared)])
    expected.append(('xip-manager-return', MANAGER_PC))
    observed = [(event['label'], event['pc']) for event in events]
    if observed != expected[:len(observed)] or any(
        old['sequence'] >= new['sequence'] for old, new in zip(events, events[1:])
    ):
        raise ValueError('XIP observations differ from the original ordered instruction path')
    role_sequences = [event['sequence'] for event in native['events'] if event['label'] == 'gpio156-role-return']
    if events and (len(role_sequences) != 1 or role_sequences[0] >= events[0]['sequence']):
        raise ValueError('XIP observations precede the original GPIO156 role decision')

    attempted = [event for event in events if event['label'].startswith('xip-read-')]
    invalid = [event for event in events if event['label'].startswith('xip-invalid-')]
    if len(invalid) > reads or len(attempted) < reads or len(attempted) > reads + 1:
        raise ValueError('XIP guard counters disagree with original instruction observations')
    if len(attempted) > reads:
        last = attempted[-1]
        if last != events[-1] or not any(
            row.get('name') == 'xip_guard' and row.get('address') == HEADERS[reads][0]
            and row.get('width') == 4 and row.get('operation') == 'read' for row in boundary
        ):
            raise ValueError('Unaccepted header attempt lacks a matching guard observation')
    if any(event['r0'] != 0xffffffff for event in invalid):
        raise ValueError('Unexpected original error-branch magic value')
    cleared = [event for event in events if event['label'].startswith('xip-cleared-')]
    snapshots = [
        {'label': event['label'], 'address': HEADERS[index][4], 'sequence': event['sequence'], 'words': [0]}
        for index, event in enumerate(cleared)
    ]
    if diagnosis['descriptors'] != snapshots:
        raise ValueError('Original font descriptor clearing lacks same-run SRAM evidence')

    return {'headers': [
        {'address': HEADERS[index][0], 'pc': HEADERS[index][1], 'invalid_magic': event['r0']}
        for index, event in enumerate(invalid)
    ], 'manager_epilogue_observed': observed == expected, **diagnosis}


def audit(folder, profile, components, lane, *, reference, allow_initial_observer=False):
    derive_lane = derive
    if allow_initial_observer and lane == 'faceclaw38':
        # The first capture used this passive hook address. Verify its exact script
        # but still require the real epilogue PC for any epilogue claim.
        initial_derive = partial(derive, manager_pc=0x4715b2)
        if (folder / 'scripts/run.py').read_bytes() == initial_derive(profile, components, lane)['run.py']:
            derive_lane = initial_derive
    report = gpio.audit(folder, profile, components, lane, derive=derive_lane)
    if lane == 'stock24':
        if report['frame_sha256'] != reference['frame_sha256']:
            raise ValueError('Stock frame differs from the audited matched-GPIO frame')
        return report
    exports = folder / 'exports'
    diagnosis = boot.read_json(exports / NAME)
    if not boot.same(diagnosis, boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
        raise ValueError('XIP diagnosis export differs from its native log')
    report['xip_diagnosis'] = verify_diagnosis(
        diagnosis, boot.read_json(exports / 'boot-reset.json'), report['boundary'])
    return report


def audit_reference(folder, profile, components):
    stock = gpio.audit(folder / 'stock24', profile, components, 'stock24')
    candidate = gpio.audit(folder / 'faceclaw38', profile, components, 'faceclaw38')
    original.check_pair(stock, candidate)
    guards = candidate['boundary']
    if (stock['outcome'] != 'first-frame' or candidate['outcome'] != 'modeled-boundary'
            or candidate['stop_pc'] != HEADERS[0][1]
            or [(g['name'], g['address'], g['width'], g['operation']) for g in guards]
            != [('xip_guard', HEADERS[0][0], 4, 'read')]):
        raise ValueError('Reference must contain the stock frame and default Faceclaw XIP stop')
    return stock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True, help='Existing matched-GPIO capture')
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit', action='store_true', help='Recheck retained evidence without Docker')
    mode.add_argument('--package', type=Path, help='Exact retained Faceclaw 38 EVENOTA package')
    parser.add_argument('--boot', type=Path)
    parser.add_argument('--stock-main', type=Path)
    args = parser.parse_args()
    try:
        profile, components = original.inputs()
        reference = audit_reference(args.reference.resolve(), profile, components)
        audit_lane = partial(audit, reference=reference, allow_initial_observer=args.audit)
        if args.audit:
            stock = audit_lane(args.output.resolve() / 'stock24', profile, components, 'stock24')
            candidate = audit_lane(args.output.resolve() / 'faceclaw38', profile, components, 'faceclaw38')
            original.check_pair(stock, candidate)
            print(f"stock24: {stock['outcome']}")
            print(f"faceclaw38: {candidate['outcome']}")
        else:
            if args.boot is None or args.stock_main is None:
                parser.error('--package requires --boot and --stock-main')
            status = original.compare(args, prepare_lane=partial(gpio.prepare, derive=derive),
                                      audit_lane=audit_lane, stream=False)
            if status:
                return status
            candidate = boot.read_json(args.output / 'comparison.json')['lanes'][-1]
        diagnosis = candidate.get('xip_diagnosis', {})
        return 0 if (candidate['outcome'] in ('first-frame', 'modeled-boundary')
                     and len(diagnosis.get('headers', [])) == len(HEADERS)
                     and len(diagnosis.get('descriptors', [])) == len(HEADERS)) else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
