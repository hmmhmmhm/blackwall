"""Compare the original Faceclaw SPI-header GPIO read against the existing peer."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_gpio117 as reset

gpio = reset.gpio
original = reset.original
boot = reset.boot
SOURCE = Path(__file__).with_name('renode-original-boot-hci-header-observer.cs')
HEADER = 0x54a264
ADDRESS = 0x40010410
PINS = {'stock24': 0x50190c, 'faceclaw38': HEADER}
WINDOW = '020b05e59cb2aed249811c0d0e7389944fea2edcde143dc7b8bd617b9a0db041'
NAME = 'hci-header.json'
RECORD = 'BLACKWALL_BOOT_HCI_HEADER '


def check_windows(main, lane, pin):
    reset.check_windows(main, lane, pin)
    offset = PINS[lane] - pin['address']
    if hashlib.sha256(main[offset:offset + 16]).hexdigest() != WINDOW:
        raise ValueError('Original HCI header instruction window differs from its pin')


def derive(profile, components, lane):
    files = reset.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    board = files['board.repl'].decode()
    block = '    headerPc: 0x50190c\n    hciPeer: spi_header\n'
    files['board.repl'] = gpio.replace_once(board, block, block.replace('0x50190c', '0x54a264')).encode()
    files['strict.cs'] += b'\n' + SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = '''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciHeaderObserver
header_observer=BlackwallOriginalBootHciHeaderObserver(m,cpu,m['sysbus.guard'])
observer.AddPoint('hci-header-check',0x54a264)
observer.AddPoint('hci-header-accepted-read',0x54a268)
'''
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = gpio.replace_once(runtime, output, output + f"""
def header_fields(fields):
 if fields is None:return None
 result_fields={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','reset_phase'):result_fields[key]=str(item.Value)
  elif key in ('held','released','cs_known','cs_high'):result_fields[key]=bool(item.Value)
  else:result_fields[key]=int(item.Value)
 return result_fields
header_result=dict(before=header_fields(header_observer.Before),after=header_fields(header_observer.After),read_hits=int(header_observer.ReadHits),return_hits=int(header_observer.ReturnHits),cs_count=int(header_observer.ChipSelectWrites),chip_select=[[int(value) for value in row] for row in header_observer.ChipSelect])
File.WriteAllText('/work-output/{NAME}',json.dumps(header_result))
Console.WriteLine({RECORD!r}+json.dumps(header_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile, lane))
    return gpio.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_header(record, native, report, *, later_header=False):
    before, after = record['before'], record['after']
    events = [event for event in native['events'] if event['label'].startswith('hci-header-')]
    expected = [('hci-header-check', HEADER)]
    if after is not None:
        expected.append(('hci-header-accepted-read', HEADER + 4))
    if later_header:
        expected.extend((('hci-header-check', HEADER), ('hci-header-accepted-read', HEADER + 4)))
    if (record['read_hits'] != 1+int(later_header)
            or record['return_hits'] != int(after is not None)+int(later_header)
            or [(event['label'], event['pc']) for event in events] != expected):
        raise ValueError('HCI initial header read lacks exact guest instruction evidence')
    prior = [event['sequence'] for event in native['events'] if event['label'] == 'gpio117-exit-high-wait']
    if (len(prior) != 1 or prior[0] >= events[0]['sequence']
            or any(a['sequence'] >= b['sequence'] for a, b in zip(events, events[1:]))):
        raise ValueError('HCI header check lacks original GPIO117 reset lineage')
    expected_context = dict(pc=HEADER, vtor=0x438000, r8=ADDRESS, pad117=0x93,
                            released=True, held=False, lr=0x54a59f, sp=0x20048918)
    if any(not boot.same(before[key], value) for key, value in expected_context.items()):
        raise ValueError('HCI header check differs from the pinned original context')
    if not 0 <= before['ticks'] <= native['virtual_ticks'] or not 0 <= before['instructions'] <= native['instructions']:
        raise ValueError('HCI header witness is outside the original run')
    rows = record['chip_select']
    if (record['cs_count'] != len(rows)
            or any(len(row)!=4 or any(type(value) is not int or value<0 for value in row)
                   or row[3] not in (0,1) or row[0]>native['virtual_ticks'] or row[2]>native['instructions']
                   for row in rows)
            or any(a[0]>b[0] or a[2]>b[2] for a,b in zip(rows,rows[1:]))):
        raise ValueError('HCI chip-select event evidence is incomplete or unordered')
    if not 0 <= before['chip_select_writes'] <= len(rows):
        raise ValueError('Invalid number of committed chip-select events')
    previous = rows[:before['chip_select_writes']]
    if any(row[0]>before['ticks'] or row[2]>before['instructions'] for row in previous):
        raise ValueError('Invalid committed chip-select event before the header')
    if before['cs_known'] != bool(previous) or (previous and before['cs_high'] != bool(previous[-1][3])):
        raise ValueError('HCI model chip-select differs from committed original pin149 events')
    reset_report = report['gpio117_reset']
    if (before['samples'] != reset_report['fall_reads'] + reset_report['rise_reads']
            or before['released_at'] != reset_report['released']['released_at']
            or before['asserted_at'] != reset_report['asserted']['asserted_at']):
        raise ValueError('HCI header reset state differs from the prior observed reset sequence')
    if (before['peer'] != 'Queued' or before['reset_phase'] != 'ready-high'
            or before['ready'] != (1 if before['cs_known'] else -1)):
        raise ValueError('Original HCI startup peer phase or readiness differs from committed state')
    if after is None:
        if (before['ready'] >= 0 or report['outcome'] != 'modeled-boundary'
                or report['stop_pc'] != HEADER or native['instructions'] != before['instructions']
                or [(g['name'],g['address'],g['width'],g['operation']) for g in report['boundary']]
                != [('guard',ADDRESS,4,'read')]):
            raise ValueError('Rejected HCI readiness sample lacks the original strict stop')
        return 'peer-readiness-unknown'
    if (before['ready'] not in (0,1) or after['pc'] != HEADER + 4
            or after['samples'] != before['samples'] + 1 or after['last_read_pc'] != HEADER
            or after['reset_phase'] != 'hci-' + before['peer']
            or not before['instructions'] < after['instructions'] <= native['instructions']
            or not before['ticks'] <= after['ticks'] <= native['virtual_ticks']
            or any(after[key] != before[key] for key in ('vtor','r8','sp','lr','pad117','released','held'))
            or after['r0'] != before['ready'] << 21
            or any(after[key] != before[key] for key in
                   ('peer','cs_known','cs_high','chip_select_writes','headers','payloads','frames','position','commands','aborts'))):
        raise ValueError('Accepted HCI header read differs from peer readiness or changed peer state')
    return 'peer-readiness-sampled'


def audit(folder, profile, components, lane, *, reference, derive_lane=derive, extra_samples=0, later_retention=0, later_header=False):
    output = folder / 'exports'
    record = None
    if lane == 'faceclaw38':
        record = boot.read_json(output / NAME)
        if not boot.same(record, boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
            raise ValueError('HCI header evidence differs from its native log')
    report = reset.audit(folder, profile, components, lane, reference=reference, derive_lane=derive_lane, later_retention=later_retention,
                         extra_samples=extra_samples+int(record is not None and record['after'] is not None)+int(later_header))
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if record is not None:
        record['disposition'] = verify_header(record, boot.read_json(output/'boot-reset.json'), report, later_header=later_header)
        report['hci_header'] = record
    return report


def audit_reference(matched, prior_xip, prior_gpio27, prior_iom, prior_reset, profile, components):
    reference = reset.audit_reference(matched, prior_xip, prior_gpio27, prior_iom, profile, components)
    stock = reset.audit((prior_reset/'stock24').resolve(),profile,components,'stock24',reference=reference)
    folder = prior_reset/'faceclaw38'
    candidate = reset.audit(folder,profile,components,'faceclaw38',reference=reference)
    original.check_pair(stock,candidate)
    native = boot.read_json(folder/'exports/boot-reset.json')
    state = boot.read_json(folder/'exports/main-input-state.json')
    if not boot.same(state,boot.logged_json((folder/'renode.log').read_text(),'BLACKWALL_MAIN_INPUT_STATE ')):
        raise ValueError('Reference PAD117 differs from its native log')
    if (stock['outcome'] != 'first-frame' or candidate['outcome'] != 'modeled-boundary'
            or not candidate['gpio117_reset']['original_handshake_observed'] or candidate['stop_pc'] != HEADER
            or native['vtor'] != 0x438000 or native['registers'][8] != ADDRESS or state['gpio']['pad117'] != 0x93
            or [(g['name'],g['address'],g['width'],g['operation']) for g in candidate['boundary']]
            != [('guard',ADDRESS,4,'read')]):
        raise ValueError('Reference lacks the original Faceclaw HCI header precheck stop')
    return stock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference','output'):
        parser.add_argument('--'+stage,type=Path,required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--package',type=Path)
    parser.add_argument('--boot',type=Path)
    parser.add_argument('--stock-main',type=Path)
    args = parser.parse_args()
    try:
        profile,components = original.inputs()
        reference = audit_reference(args.reference.resolve(),args.xip_reference.resolve(),args.gpio27_reference.resolve(),
                                    args.iom6_reference.resolve(),args.gpio117_reference.resolve(),profile,components)
        audit_lane = partial(audit,reference=reference)
        if args.audit:
            stock = audit_lane((args.output.resolve()/'stock24').resolve(),profile,components,'stock24')
            candidate = audit_lane(args.output.resolve()/'faceclaw38',profile,components,'faceclaw38')
            original.check_pair(stock,candidate)
            print(f"stock24: {stock['outcome']}")
            print(f"faceclaw38: {candidate['outcome']}")
            return 0 if candidate['outcome'] in ('first-frame','modeled-boundary') else 1
        if args.boot is None or args.stock_main is None:
            parser.error('--package requires --boot and --stock-main')
        return original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as error:
        print(error,file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
