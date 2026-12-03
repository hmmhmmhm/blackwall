"""Audit the original first HCI write-ready GPIO sample."""

import argparse
import hashlib
import subprocess
import sys
from functools import partial
from pathlib import Path

import compare_original_boot_hci_idle as idle

gpio = idle.gpio
boot = idle.boot
original = idle.original
ADDRESS = idle.ADDRESS
PC = 0x549FCE
CONFIRM = 0x549FDC
AFTER_LOAD = PC + 2
COMMAND = 0x20048978
# Thumb boundaries of the independently decoded pinned sequence. The offsets advance by instruction width.
THUMB_STEPS = (
    ('hci-write-ready-check', bytes.fromhex('0068')),    # ldr r0, [r0]
    ('hci-write-ready-return', bytes.fromhex('c0f34050')),  # ubfx r0, r0, #21, #1
    (None, bytes.fromhex('0028')),  # cmp r0, #0
    (None, bytes.fromhex('f0d0')),  # beq original polling loop
    (None, bytes.fromhex('dff8140c')),  # reload GPIO word address for confirmation
    ('hci-write-ready-confirm', bytes.fromhex('0068')),  # ldr r0, [r0]
)
POINTS = (('hci-write-ready-check', PC), ('hci-write-ready-return', AFTER_LOAD),
          ('hci-write-ready-confirm', CONFIRM))
COMMAND_SHA = '5946df9a2a379fa1e6d7d93156852f0dc604c9e96446d0fbb604ef47f2ccf216'
WINDOW = '77458cb648aceaace81632e5450c0e760d0c652d3b824f7fa5ce19d616a18a94'
SOURCE = Path(__file__).with_name('renode-original-boot-hci-write-ready.cs')
NAME = 'hci-write-ready.json'
RECORD = 'BLACKWALL_BOOT_HCI_WRITE_READY '


def check_windows(main, lane, pin):
    idle.check_windows(main, lane, pin)
    offset = (0x501676 if lane == 'stock24' else PC) - pin['address']
    window = main[offset:offset + 16]
    if hashlib.sha256(window).hexdigest() != WINDOW:
        raise ValueError('Original write-ready instruction window differs from its pin')
    verify_thumb_hooks(window)


def verify_thumb_hooks(window, points=POINTS):
    offset = 0
    actual = []
    for label, opcode in THUMB_STEPS:
        following = offset + len(opcode)
        if window[offset:following] != opcode:
            raise ValueError('Write-ready observer opcode differs from the pinned Thumb sequence')
        if label:
            actual.append((label, PC + offset))
        offset = following
    if offset != len(window) or tuple(actual) != points:
        raise ValueError('Write-ready observer is outside the expected Thumb instruction boundaries')


def derive(profile, components, lane):
    files = idle.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    files['board.repl'] = gpio.replace_once(files['board.repl'].decode(),
        '    writePc: 0x501676\n    writeConfirmPc: 0x501684\n',
        '    writePc: 0x549fce\n    writeConfirmPc: 0x501684\n').encode()
    condition = 'else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source = gpio.replace_once(files['strict.cs'].decode(), condition, '''else if(HciWriteReadyComparison!=null && HciWriteReadyComparison.IsWriteReadySite)
                    {
                        if(HciWriteReadyComparison.TryRead(address,cfg,out var writeReadyValue))return writeReadyValue;
                    }
                    ''' + condition)
    member = '        public BlackwallOriginalBootHciIdle HciIdleComparison { get; set; }'
    source = gpio.replace_once(source, member, member +
        '\n        public BlackwallOriginalBootHciWriteReady HciWriteReadyComparison { get; set; }')
    files['strict.cs'] = source.encode() + b'\n' + SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciWriteReady
def write_ready_lineage():
 edges=header_observer.ChipSelect
 return (idle_model.After is not None and int(idle_model.After['r0'])==0
         and int(m['sysbus.iom6'].RetentionSnapshotReads)==2
         and edges.Count==4 and [int(edge[3]) for edge in edges]==[1,0,1,0]
         and int(edges[3][1])==0x48a804
         and int(edges[3][2])>int(idle_model.After['instructions']))
write_ready_model=BlackwallOriginalBootHciWriteReady(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],Func[bool](write_ready_lineage),{COMMAND_SHA!r},{AFTER_LOAD:#x})
m['sysbus.guard'].HciWriteReadyComparison=write_ready_model
for label,pc in {POINTS!r}:
 observer.AddPoint(label,pc)
'''
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = "Console.WriteLine('BLACKWALL_BOOT_HCI_IDLE '+json.dumps(idle_result))"
    runtime = gpio.replace_once(runtime, output, output + f"""
def write_ready_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','command_sha256'):values[key]=str(item.Value)
  elif key in ('cs_known','cs_high','pending'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
write_ready_result=dict(before=write_ready_fields(write_ready_model.Before),after=write_ready_fields(write_ready_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(write_ready_result))
Console.WriteLine({RECORD!r}+json.dumps(write_ready_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile, lane))
    return gpio.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_sample(result, native, header, ram, idle_record, *, continued=False, retained_command=None,later_write_sample=False):
    before, after = result['before'], result['after']
    events = [event for event in native['events'] if event['label'].startswith('hci-write-ready-')]
    guards = [(row['name'], row['address'], row['width'], row['operation'], row['accesses'])
              for row in native['guards'] if row['accesses']]
    if before is None and after is None and native['pc'] == PC and guards == [('guard', ADDRESS, 4, 'read', 1)]:
        if tuple((event['label'], event['pc']) for event in events) != POINTS[:1]:
            raise ValueError('Missing original strict write-ready check')
        return False
    if retained_command is not None:
        later = POINTS if later_write_sample else POINTS[:1]
        if (tuple((event['label'],event['pc']) for event in events[3:])!=later
                or events[3]['r0']!=ADDRESS or events[3]['sequence']<=events[2]['sequence']):
            raise ValueError('Missing separately bounded later original write-ready check')
        events = events[:3]
    if (before is None or after is None
            or (not continued and (native['pc'] != CONFIRM or guards != [('guard', ADDRESS, 4, 'read', 1)]))
            or tuple((event['label'], event['pc']) for event in events) != POINTS
            or not events[0]['sequence'] < events[1]['sequence'] < events[2]['sequence']
            or events[0]['r0'] != ADDRESS or events[1]['r0'] != 1 << 21 or events[2]['r0'] != ADDRESS):
        raise ValueError('No ordered original HIGH sample and separate confirmation guard')
    required = dict(r5=0, length=9, command=COMMAND, sp=0x20048790, lr=0x549FB7, vtor=0x438000,
        peer='WriteHeaderReady', cs_known=True, cs_high=False, ready=1, position=4, headers=1, payloads=1,
        payload_bytes=4, frames=1, aborts=0, write_headers=0, command_bytes=0, replies=0, pending=False,
        command_sha256=COMMAND_SHA)
    if any(not boot.same(snapshot[key], value) for snapshot in (before, after) for key,value in required.items()):
        raise ValueError('HCI write-ready live peer or original caller differs')
    rows = header['chip_select']
    if continued:
        rows = [row for row in rows if row[2] <= before['instructions']]
    offset = COMMAND - 0x20000000
    command = ram[offset:offset + 9] if retained_command is None else retained_command
    if (before['pc'] != PC or before['r0'] != ADDRESS or after['pc'] != AFTER_LOAD or after['r0'] != 1 << 21
            or before['last_read_pc'] != idle.IDLE or after['last_read_pc'] != PC
            or after['samples'] != before['samples']+1
            or idle_record['after']['samples'] != before['samples']
            or not before['instructions'] < after['instructions'] <= native['instructions']
            or not before['ticks'] <= after['ticks'] <= native['virtual_ticks']
            or [row[3] for row in rows] != [1,0,1,0] or rows[-1][1] != 0x48A804
            or not idle_record['after']['instructions'] < rows[-1][2] <= before['instructions']
            or not idle_record['after']['ticks'] <= rows[-1][0] <= before['ticks']
            or hashlib.sha256(command).hexdigest() != COMMAND_SHA):
        raise ValueError('HCI write-ready raw SRAM, original CS edge or bounded sample differs')
    return True


def audit(folder, profile, components, lane, *, reference):
    output = folder/'exports'
    if lane == 'stock24':
        report = idle.audit(folder, profile, components, lane, reference=reference, derive_lane=derive)
        if report['frame_sha256'] != reference['frame_sha256']:
            raise ValueError('Stock first frame differs from the retained reference')
    else:
        result = boot.read_json(output/NAME)
        if not boot.same(result, boot.logged_json((folder/'renode.log').read_text(), RECORD)):
            raise ValueError('HCI write-ready evidence differs from its native log')
        native = boot.read_json(output/'boot-reset.json')
        accepted = verify_sample(result, native, boot.read_json(output/idle.payload.header.NAME),
            (output/'main-state-sram.bin').read_bytes(), boot.read_json(output/idle.NAME))
        def retention_count(record, raw, peer):
            return idle.cleanup_retention_count(record, raw, peer, write_boundary=CONFIRM if accepted else PC)
        report = idle.audit(folder, profile, components, lane, reference=reference, derive_lane=derive,
                            retention_count=retention_count, extra_samples=int(accepted))
        report['hci_write_ready'] = dict(result, original_high=accepted)
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(), lane, original.main_pin(profile,lane))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference', 'xip-reference', 'gpio27-reference', 'iom6-reference', 'gpio117-reference',
                  'header-reference', 'payload-reference', 'idle-reference', 'output'):
        parser.add_argument('--'+stage, type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--audit', action='store_true')
    modes.add_argument('--package', type=Path)
    parser.add_argument('--boot', type=Path)
    parser.add_argument('--stock-main', type=Path)
    args = parser.parse_args()
    profile, components = original.inputs()
    baseline = idle.audit_reference(args.reference, args.xip_reference, args.gpio27_reference, args.iom6_reference,
        args.gpio117_reference, args.header_reference, args.payload_reference, profile, components)
    stock = idle.audit((args.idle_reference/'stock24').resolve(), profile, components, 'stock24', reference=baseline)
    retained = idle.audit(args.idle_reference/'faceclaw38', profile, components, 'faceclaw38', reference=baseline)
    original.check_pair(stock, retained)
    if (stock['outcome'] != 'first-frame' or retained['outcome'] != 'modeled-boundary'
            or retained['stop_pc'] != PC or not retained['hci_idle']['original_low_branch']
            or retained['hci_idle']['cleanup_retention']['later_reads'] != 1):
        raise ValueError('Reference lacks the original write-ready guard and preceding idle cleanup')
    audit_lane = partial(audit, reference=stock)
    if args.audit:
        fresh_stock = audit_lane((args.output/'stock24').resolve(), profile, components, 'stock24')
        candidate = audit_lane(args.output/'faceclaw38', profile, components, 'faceclaw38')
        original.check_pair(fresh_stock, candidate)
        print(f"stock24: {fresh_stock['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['hci_write_ready']['original_high'] else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args, prepare_lane=prepare, audit_lane=audit_lane, stream=False)
    if status:
        return status
    lanes = boot.read_json(args.output/'comparison.json')['lanes']
    return 0 if lanes[-1]['hci_write_ready']['original_high'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
