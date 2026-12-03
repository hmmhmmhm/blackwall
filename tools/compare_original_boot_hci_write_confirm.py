"""Observe the original Faceclaw HCI write-confirm GPIO sample."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import sys

import compare_original_boot_hci_write_ready as ready

boot = ready.boot
gpio = ready.gpio
idle = ready.idle
original = ready.original
CONFIRM = ready.CONFIRM
AFTER = CONFIRM + 2
BRANCH = 0x549FE4
HIGH = 0x549FEA
WINDOW = 'eb27296fbe369d4b9a803316efb65490310ff9215e29e9ea5ae583a8b7e5309b'
POINTS = (('hci-write-confirm-return', AFTER), ('hci-write-confirm-branch', BRANCH),
          ('hci-write-confirm-high', HIGH))
NAME = 'hci-write-confirm.json'
RECORD = 'BLACKWALL_BOOT_HCI_WRITE_CONFIRM '


def verify_thumb_hooks(window, points=POINTS):
    steps = ((None,'0068'),(POINTS[0][0],'c0f34050'),(None,'0028'),(POINTS[1][0],'01d1'),
             (None,'0020'),(None,'56e0'),(POINTS[2][0],'0025'))
    offset = 0
    observed = []
    for label, opcode in steps:
        instruction = bytes.fromhex(opcode)
        end = offset + len(instruction)
        if window[offset:end] != instruction:
            raise ValueError('Write-confirm observer opcode differs from the pinned Thumb sequence')
        if label:
            observed.append((label, CONFIRM + offset))
        offset = end
    if offset != len(window) or tuple(observed) != points:
        raise ValueError('Write-confirm observer is outside a pinned Thumb instruction boundary')


def check_windows(main, lane, pin):
    ready.check_windows(main, lane, pin)
    offset = (0x501684 if lane == 'stock24' else CONFIRM) - pin['address']
    window = main[offset:offset+16]
    if hashlib.sha256(window).hexdigest() != WINDOW:
        raise ValueError('Original write-confirm instruction window differs from its pin')
    verify_thumb_hooks(window)


def derive(profile, components, lane):
    files = ready.derive(profile, components, lane)
    if lane == 'stock24':
        return files
    files['board.repl'] = gpio.replace_once(files['board.repl'].decode(),
        '    writeConfirmPc: 0x501684\n', '    writeConfirmPc: 0x549fdc\n').encode()
    source = files['strict.cs'].decode()
    condition = 'else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source = gpio.replace_once(source, condition, '''else if(HciWriteConfirmComparison!=null && HciWriteConfirmComparison.IsWriteReadySite)
                    {
                        if(HciWriteConfirmComparison.TryRead(address,cfg,out var confirmValue))return confirmValue;
                    }
                    ''' + condition)
    member = '        public BlackwallOriginalBootHciWriteReady HciWriteReadyComparison { get; set; }'
    source = gpio.replace_once(source, member, member +
        '\n        public BlackwallOriginalBootHciWriteReady HciWriteConfirmComparison { get; set; }')
    # Generalize the generated opt-in adapter only. The retained ready diagnostic stays byte-identical.
    source = gpio.replace_once(source, 'string commandSha, ulong afterLoadPc)',
        'string commandSha, ulong afterLoadPc, ulong readPc=0x549fce, BlackwallOriginalBootHciWriteReady initial=null)')
    source = gpio.replace_once(source, '            this.commandSha = commandSha;',
        '            this.commandSha = commandSha;\n            this.readPc = readPc;\n            this.initial = initial;')
    source = gpio.replace_once(source, 'cpu.PC.RawValue == 0x549fce;', 'cpu.PC.RawValue == readPc;')
    source = gpio.replace_once(source, '|| Pending() || !iom.SpiWordTransfer.Quiescent || !lineage())',
        '|| Pending() || !iom.SpiWordTransfer.Quiescent || !lineage() || !InitialHigh())')
    method = '        private ulong Register(int index)'
    source = gpio.replace_once(source, method, '''        private bool InitialHigh()
        {
            if(initial == null) return readPc == 0x549fce;
            var before = initial.Before;
            var after = initial.After;
            return readPc == 0x549fdc && before != null && after != null
                && (ulong)after["pc"] == 0x549fd0 && (ulong)after["r0"] == 1u << 21
                && reset.LastReadPc == 0x549fce && (uint)after["samples"] == reset.Samples
                && (uint)before["samples"] + 1 == reset.Samples
                && (ulong)after["instructions"] + 4 == cpu.ExecutedInstructions
                && (string)after["command_sha256"] == commandSha;
        }

        private readonly ulong readPc;
        private readonly BlackwallOriginalBootHciWriteReady initial;

''' + method)
    files['strict.cs'] = source.encode()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''write_confirm_model=BlackwallOriginalBootHciWriteReady(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],Func[bool](write_ready_lineage),{ready.COMMAND_SHA!r},{AFTER:#x},{CONFIRM:#x},write_ready_model)
m['sysbus.guard'].HciWriteConfirmComparison=write_confirm_model
for label,pc in {POINTS!r}:
 observer.AddPoint(label,pc)
'''
    runtime = gpio.replace_once(runtime, start, setup + start)
    output = f'Console.WriteLine({ready.RECORD!r}+json.dumps(write_ready_result))'
    runtime = gpio.replace_once(runtime, output, output + f"""
write_confirm_result=dict(before=write_ready_fields(write_confirm_model.Before),after=write_ready_fields(write_confirm_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(write_confirm_result))
Console.WriteLine({RECORD!r}+json.dumps(write_confirm_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main):
    check_windows(main, lane, original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def read_logged(folder, name, marker):
    result = boot.read_json(folder/'exports'/name)
    if not boot.same(result, boot.logged_json((folder/'renode.log').read_text(), marker)):
        raise ValueError(f'{name} differs from the native log')
    return result


def verify_confirm(result, initial, native, header, *, later_write_sample=False, version_confirmed=False):
    before, after = result['before'], result['after']
    events = [event for event in native['events'] if event['label'].startswith('hci-write-confirm-')]
    if version_confirmed:
        if tuple((event['label'],event['pc']) for event in events)!=POINTS*2:
            raise ValueError('Missing two distinct original confirmation observations')
        events = events[:len(POINTS)]
    guards = [(row['name'], row['address'], row['width'], row['operation'], row['accesses'])
              for row in native['guards'] if row['accesses']]
    if before is None and after is None and not events and native['pc'] == CONFIRM:
        if guards == [('guard',ready.ADDRESS,4,'read',1)]:
            return False
    if before is None or after is None or initial['after'] is None:
        raise ValueError('Missing admitted write-confirm or initial HIGH observation')
    expected_context = {'pc': CONFIRM, 'r0': ready.ADDRESS, 'last_read_pc': ready.PC}
    expected_context.update({key: initial['after'][key] for key in (
        'r5','length','command','sp','lr','vtor','peer','cs_known','cs_high','ready','position',
        'headers','payloads','payload_bytes','frames','aborts','write_headers','command_bytes',
        'replies','pending','command_sha256','samples')})
    if any(not boot.same(before[k], v) for k,v in expected_context.items()):
        raise ValueError('Write-confirm does not continue the first qualified HIGH sample')
    expected_context.update(pc=AFTER,r0=1 << 21,last_read_pc=CONFIRM,samples=before['samples']+1)
    if any(not boot.same(after[k], v) for k,v in expected_context.items()):
        raise ValueError('Write-confirm altered the peer or differs from one HIGH word read')
    first_confirm = [event for event in native['events'] if event['label']=='hci-write-ready-confirm']
    edges = [row for row in header['chip_select'] if row[2] <= after['instructions']]
    if (tuple((event['label'],event['pc']) for event in events) != POINTS
            or [event['r0'] for event in events] != [1<<21,1,1]
            or len(first_confirm)!=1+int(later_write_sample) or first_confirm[0]['sequence']+1!=events[0]['sequence']
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(events,events[1:]))
            or before['instructions']!=initial['after']['instructions']+4
            or after['instructions']!=before['instructions']+1
            or after['instructions']>native['instructions']
            or not initial['after']['ticks']<=before['ticks']<=after['ticks']<=native['virtual_ticks']
            or [row[3] for row in edges] != [1,0,1,0] or edges[-1][1]!=0x48A804):
        raise ValueError('Missing ordered original confirmation and HIGH branch')
    return True



def verify_cleanup_retention(record, native, peer):
    calls = [event for event in native['events'] if event['label'].startswith('iom6-retention-')]
    idle_low = [event for event in native['events'] if event['label']=='hci-idle-branch-low']
    confirm_high = [event for event in native['events'] if event['label']==POINTS[-1][0]]
    if ([(event['label'],event['pc']) for event in calls] != list(idle.IOM_POINTS)*3
            or [event['r0'] for event in calls] != [idle.IOM_HANDLE,0]*3
            or len(idle_low)!=1 or len(confirm_high)!=1 or record['after']['r0']!=0
            or not calls[0]['sequence']<calls[1]['sequence']<idle_low[0]['sequence']
                <calls[2]['sequence']<calls[3]['sequence']<confirm_high[0]['sequence']
                <calls[4]['sequence']<calls[5]['sequence']
            or peer['retention_reads']!=3):
        raise ValueError('Missing three distinct original IOM6 retention call/return pairs')
    return 2


def audit(folder, profile, components, lane, *, reference, derive_lane=derive, extra_samples=0, later_header=False, later_payload=False, later_idle=False, later_idle_sample=False,
          verify_retention=verify_cleanup_retention, retained_command=None,later_write_sample=False,version_confirmed=False):
    output = folder/'exports'
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane == 'stock24':
        return ready.audit(folder,profile,components,lane,reference=reference)
    result = read_logged(folder,NAME,RECORD)
    initial = read_logged(folder,ready.NAME,ready.RECORD)
    prior_idle = read_logged(folder,idle.NAME,idle.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    header = read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    first_high = ready.verify_sample(initial,native,header,(output/'main-state-sram.bin').read_bytes(),
                                     prior_idle,continued=True,retained_command=retained_command,later_write_sample=later_write_sample)
    confirmed = verify_confirm(result,initial,native,header,later_write_sample=later_write_sample,
                               version_confirmed=version_confirmed)
    if confirmed and not first_high:
        raise ValueError('Write confirmation lacks first qualified HIGH')
    def retention_count(record, raw, peer):
        if confirmed:
            return verify_retention(record,raw,peer)
        return idle.cleanup_retention_count(record,raw,peer,write_boundary=CONFIRM)
    report = idle.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                        retention_count=retention_count,extra_samples=extra_samples+int(first_high)+int(confirmed),
                        later_header=later_header,later_payload=later_payload,later_idle=later_idle,later_idle_sample=later_idle_sample)
    if confirmed and not version_confirmed and report['stop_pc'] == 0x54A6A0:
        peer = read_logged(folder,idle.payload.NAME,idle.payload.RECORD)['final_peer']
        inputs = read_logged(folder,'main-input-state.json','BLACKWALL_MAIN_INPUT_STATE ')
        edges = header['chip_select']
        if (report['outcome']!='modeled-boundary'
                or [(item['name'],item['address'],item['width'],item['operation'],item['accesses'])
                    for item in report['boundary']] != [('guard',ready.ADDRESS,4,'read',1)]
                or native['registers'][0]!=ready.ADDRESS or native['vtor']!=0x438000
                or peer!=dict(state='ReplyQueued',headers=2,payloads=2,frames=2,payload_bytes=4,aborts=0)
                or inputs['gpio']['pad117']!=0x93 or inputs['hci']['CommandsAccepted']!=1
                or inputs['hci']['RuntimeEventPending'] is not False
                or [row[3] for row in edges]!=[1,0,1,0,0,1]
                or [row[1] for row in edges[-2:]]!=[0x48A804,0x48A81C]
                or not result['after']['instructions']<edges[-2][2]<edges[-1][2]<=native['instructions']):
            raise ValueError('Reply-ready stop lacks original command acceptance and committed CS release')
    if confirmed:
        report['hci_idle']['cleanup_retention'].update(third_epoch=None)
    report['hci_write_ready'] = dict(initial,original_high=first_high)
    report['hci_write_confirm'] = dict(result,original_high=confirmed)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference','output'):
        parser.add_argument('--'+stage,type=Path,required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--package',type=Path)
    parser.add_argument('--boot',type=Path)
    parser.add_argument('--stock-main',type=Path)
    args = parser.parse_args()
    profile,components = original.inputs()
    baseline = idle.audit_reference(args.reference,args.xip_reference,args.gpio27_reference,args.iom6_reference,
        args.gpio117_reference,args.header_reference,args.payload_reference,profile,components)
    baseline = idle.audit((args.idle_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    old_idle = idle.audit(args.idle_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    original.check_pair(baseline,old_idle)
    stock = ready.audit((args.write_ready_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    prior = ready.audit(args.write_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=stock)
    original.check_pair(stock,prior)
    if (stock['outcome']!='first-frame' or old_idle['stop_pc']!=ready.PC
            or prior['outcome']!='modeled-boundary' or prior['stop_pc']!=CONFIRM
            or not prior['hci_write_ready']['original_high']):
        raise ValueError('Retained write-ready comparison lacks the exact confirmation stop')
    audit_lane = partial(audit,reference=stock)
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['hci_write_confirm']['original_high'] and candidate['outcome'] in ('first-frame','modeled-boundary') else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    captured = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if captured['hci_write_confirm']['original_high'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
