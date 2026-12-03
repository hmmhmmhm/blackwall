"""Trace the original version command's second, distinct confirmation read."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import sys

import compare_original_boot_hci_version_write_ready as version

reply_idle, reply, payload, confirm, ready, idle = version.reply_idle, version.reply, version.payload, version.confirm, version.ready, version.idle
boot, gpio, original = version.boot, version.gpio, version.original
PC, AFTER, HIGH = confirm.CONFIRM, confirm.AFTER, confirm.HIGH
NAME = 'hci-version-write-confirm.json'
RECORD = 'BLACKWALL_BOOT_HCI_VERSION_WRITE_CONFIRM '


def check_windows(main,lane,pin):
    version.check_windows(main,lane,pin)
    offset = (0x501684 if lane=='stock24' else PC)-pin['address']
    window = main[offset:offset+16]
    if hashlib.sha256(window).hexdigest()!=confirm.WINDOW:
        raise ValueError('Version write-confirm instruction window differs')
    confirm.verify_thumb_hooks(window)
    if (PC+2!=AFTER or PC+8+4+2*(window[8]&0xff)!=HIGH
            or window[8:10]!=bytes.fromhex('01d1')):
        raise ValueError('Version write-confirm HIGH target differs from the original branch')


def derive(profile,components,lane):
    files = version.derive(profile,components,lane)
    if lane=='stock24':
        return files
    source = files['strict.cs'].decode()
    check = '                        if(HciWriteConfirmComparison.TryRead(address,cfg,out var confirmValue))return confirmValue;'
    source = gpio.replace_once(source,check,check+
        '\n                        if(HciVersionWriteConfirmComparison!=null && HciVersionWriteConfirmComparison.TryRead(address,cfg,out var versionConfirmValue))return versionConfirmValue;')
    member = '        public BlackwallOriginalBootHciVersionWriteReady HciVersionWriteReadyComparison { get; set; }'
    source = gpio.replace_once(source,member,member+
        '\n        public BlackwallOriginalBootHciVersionWriteReady HciVersionWriteConfirmComparison { get; set; }')
    shared = version.SOURCE.read_text()
    prefix,tail = source.rsplit(shared,1)
    if tail:
        raise ValueError('Version adapter source is not the last generated component')
    source = gpio.replace_once(shared,'string commandSha, ulong afterPc)',
        'string commandSha, ulong afterPc, ulong readPc=0x549fce, BlackwallOriginalBootHciVersionWriteReady preceding=null)')
    source = gpio.replace_once(source,'            this.commandSha = commandSha;',
        '            this.commandSha = commandSha;\n            this.readPc = readPc;\n            this.preceding = preceding;')
    # The preceding shared adapter uses the same detailed caller, command, peer and descriptor checks.
    check = '|| cpu.PC.RawValue!=0x549fce || cpu.VectorTableOffset!=0x438000'
    source = gpio.replace_once(source,check,'|| cpu.PC.RawValue!=readPc || cpu.VectorTableOffset!=0x438000')
    check = '|| idle.After==null || (ulong)idle.After["r0"]!=0 || reset.LastReadPc!=0x54a408\n                || (uint)idle.After["samples"]!=reset.Samples || !lineage()'
    source = gpio.replace_once(source,check,'|| !PreviousSample() || !lineage()')
    anchor = '        private readonly BlackwallOriginalBootHciReplyIdle idle;'
    source = gpio.replace_once(source,anchor,anchor+'''

        private bool PreviousSample()
        {
            if(idle.After==null || (ulong)idle.After["r0"]!=0) return false;
            if(preceding==null)
                return readPc==0x549fce && reset.LastReadPc==0x54a408
                    && (uint)idle.After["samples"]==reset.Samples;
            var before=preceding.Before;
            var after=preceding.After;
            return readPc==0x549fdc && before!=null && after!=null
                && (ulong)after["pc"]==0x549fd0 && (ulong)after["r0"]==1u<<21
                && (uint)idle.After["samples"]==(uint)before["samples"]
                && (uint)before["samples"]+1==reset.Samples && (uint)after["samples"]==reset.Samples
                && reset.LastReadPc==0x549fce && (ulong)after["instructions"]+4==cpu.ExecutedInstructions
                && (string)after["command_sha256"]==commandSha;
        }

        private readonly ulong readPc;
        private readonly BlackwallOriginalBootHciVersionWriteReady preceding;
''')
    files['strict.cs'] = (prefix+source).encode()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''def version_confirm_lineage():
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 return version_write_ready_lineage() and points['hci-version-write-ready-high']==2 and points['hci-write-ready-confirm']==2
version_confirm_model=BlackwallOriginalBootHciVersionWriteReady(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],reply_idle_model,Func[bool](version_confirm_lineage),{version.COMMAND_SHA!r},{AFTER:#x},{PC:#x},version_write_ready_model)
m['sysbus.guard'].HciVersionWriteConfirmComparison=version_confirm_model
'''
    runtime = gpio.replace_once(runtime,start,setup+start)
    output = f'Console.WriteLine({version.RECORD!r}+json.dumps(version_write_result))'
    runtime = gpio.replace_once(runtime,output,output+f"""
version_confirm_result=dict(before=version_write_fields(version_confirm_model.Before),after=version_write_fields(version_confirm_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(version_confirm_result))
Console.WriteLine({RECORD!r}+json.dumps(version_confirm_result))
""")
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_sample(record, preceding, native, header, ram, *, final_stack_retained=True):
    before,after = record['before'],record['after']
    source = preceding['after']
    high = [event['sequence'] for event in native['events'] if event['label']=='hci-version-write-ready-high']
    relevant = {'hci-write-ready-confirm',*(label for label,_ in confirm.POINTS)}
    events = [event for event in native['events'] if high and event['sequence']>high[-1] and event['label'] in relevant]
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    if before is None and after is None and native['pc']==PC and guards==[('guard',ready.ADDRESS,4,'read',1)]:
        return False
    if before is None or after is None or source is None or len(high)!=2:
        raise ValueError('Missing distinct admitted version confirmation and predecessor')
    expected = {key:source[key] for key in (
        'r4','r5','length','command','sp','lr','vtor','caller','write_wrapper','version_caller','header_request',
        'peer','cs_known','cs_high','ready','position','headers','payloads','frames','payload_bytes','commands',
        'write_headers','command_bytes','replies','aborts','runtime_events','pending','spi_quiescent',
        'version_scenario','command_sha256')}
    expected.update(pc=PC,r0=ready.ADDRESS,last_read_pc=version.PC,samples=source['samples'])
    if any(not boot.same(before[key],value) for key,value in expected.items()):
        raise ValueError('Version confirmation differs from the preceding live version-ready sample')
    expected.update(pc=AFTER,r0=1<<21,last_read_pc=PC,samples=before['samples']+1)
    if any(not boot.same(after[key],value) for key,value in expected.items()):
        raise ValueError('Version confirmation changed more than one GPIO sample')
    steps = (ready.POINTS[2],*confirm.POINTS)
    edges = [row for row in header['chip_select'] if row[2]<=after['instructions']]
    start = version.COMMAND-0x20000000
    if (tuple((e['label'],e['pc']) for e in events)!=steps
            or [e['r0'] for e in events]!=[ready.ADDRESS,1<<21,1,1]
            or high[-1]+1!=events[0]['sequence']
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(events,events[1:]))
            or before['instructions']!=source['instructions']+4
            or after['instructions']!=before['instructions']+1 or after['instructions']>native['instructions']
            or not source['ticks']<=before['ticks']<=after['ticks']<=native['virtual_ticks']
            or len(edges)!=9 or not reply.verify_commits(edges[:6])
            or [row[3] for row in edges[-3:]]!=[0,1,0]
            or [row[1] for row in edges[-3:]]!=[0x48A804,0x48A81C,0x48A804]
            or any(a[0]>b[0] or a[2]>=b[2] for a,b in zip(edges,edges[1:]))
            or not edges[-1][2]<source['instructions']
            or before['command_sha256']!=version.COMMAND_SHA or after['command_sha256']!=version.COMMAND_SHA
            or (final_stack_retained and hashlib.sha256(ram[start:start+9]).hexdigest()!=version.COMMAND_SHA)):
        raise ValueError('Missing ordered exact version confirmation, raw guest bytes or ninth CS commit')
    return True


def verify_fifth_retention(first_idle,native,peer,*, subsequent_retained_reads=0):
    observations = native['events']
    calls = [e for e in observations if e['label'].startswith('iom6-retention-')]
    low = [e['sequence'] for e in observations if e['label']=='hci-idle-branch-low']
    confirm_high = [e['sequence'] for e in observations if e['label']=='hci-write-confirm-high']
    write = [e['sequence'] for e in observations if e['label']=='hci-write-ready-check']
    next_reply = [e['sequence'] for e in observations if e['label']=='hci-reply-ready-check']
    if ([(e['label'],e['pc']) for e in calls]!=list(idle.IOM_POINTS)*5
            or [e['r0'] for e in calls]!=[idle.IOM_HANDLE,0]*5
            or any(len(group)!=2 for group in (low,confirm_high,write,next_reply))
            or first_idle['after']['r0']!=0 or peer['retention_reads']!=5+subsequent_retained_reads):
        raise ValueError('Missing five original IOM6 retention call/return pairs')
    s = [e['sequence'] for e in calls]
    if not (s[0]<s[1]<low[0]<s[2]<s[3]<confirm_high[0]<s[4]<s[5]<low[1]
            <s[6]<s[7]<write[1]<confirm_high[1]<s[8]<s[9]<next_reply[1]):
        raise ValueError('IOM6 fifth retention does not follow the separate original confirmation')
    return 4


def verify_next_reply(native,header,peer,inputs,after,ram):
    regs = native['registers']
    rows = header['chip_select']
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    if (native['pc']!=reply.PC or guards!=[('guard',ready.ADDRESS,4,'read',1)]
            or native['cfsr'] or native['hfsr'] or native['events_dropped']
            or regs[0]!=ready.ADDRESS or regs[5]!=0x20048894 or regs[6]!=0x20048790
            or regs[7]!=0x2004878C or regs[8]!=0x2007713C or regs[9]!=0 or regs[13]!=0x20048768
            or regs[14]!=0x4DD51D or native['vtor']!=0x438000
            or int.from_bytes(ram[0x48784:0x48788],'little')!=0x54AB05
            or int.from_bytes(ram[0x48788:0x4878c],'little')!=0x2004878C
            or len(rows)!=11 or [row[3] for row in rows[-3:]]!=[0,0,1]
            or [row[1] for row in rows[-3:]]!=[0x48A804,0x48A804,0x48A81C]
            or not rows[-3][2]<after['instructions']<rows[-2][2]<rows[-1][2]<native['instructions']
            or not after['ticks']<=rows[-2][0]<=rows[-1][0]<=native['virtual_ticks']
            or peer!=dict(state='ReplyQueued',headers=4,payloads=4,frames=4,payload_bytes=19,aborts=0)
            or inputs['gpio']['pad117']!=0x93 or inputs['hci']['CommandsAccepted']!=2
            or inputs['hci']['RuntimeEventPending'] is not False):
        raise ValueError('Does not establish the distinct version reply-ready stop and prior accepted transfer')


def audit(folder,profile,components,lane,*,reference,retained_command=None):
    output = folder/'exports'
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane=='stock24':
        return version.audit(folder,profile,components,lane,reference=reference)
    record = confirm.read_logged(folder,NAME,RECORD)
    preceding = confirm.read_logged(folder,version.NAME,version.RECORD)
    header = confirm.read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    ram = (output/'main-state-sram.bin').read_bytes()
    accepted = verify_sample(record,preceding,native,header,ram)
    if accepted:
        peer = confirm.read_logged(folder,idle.payload.NAME,idle.payload.RECORD)['final_peer']
        inputs = confirm.read_logged(folder,'main-input-state.json','BLACKWALL_MAIN_INPUT_STATE ')
        verify_next_reply(native,header,peer,inputs,record['after'],ram)
    report = version.audit(folder,profile,components,lane,reference=reference,
        retained_command=retained_command,derive_lane=derive,version_confirmed=accepted,
        verify_retention=verify_fifth_retention if accepted else reply_idle.verify_fourth_retention)
    if accepted and report['outcome']!='modeled-boundary':
        raise ValueError('Competing stop after the second original write confirmation')
    report['hci_version_write_confirm'] = dict(record,original_high=accepted)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference',
                  'write-confirm-reference','reply-ready-reference','reply-payload-reference',
                  'reply-idle-reference','version-write-ready-reference','output'):
        parser.add_argument('--'+stage,type=Path,required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--package',type=Path)
    parser.add_argument('--boot',type=Path)
    parser.add_argument('--stock-main',type=Path)
    args = parser.parse_args()
    profile,components = original.inputs()
    base = idle.audit_reference(args.reference,args.xip_reference,args.gpio27_reference,args.iom6_reference,
        args.gpio117_reference,args.header_reference,args.payload_reference,profile,components)
    base = idle.audit((args.idle_reference/'stock24').resolve(),profile,components,'stock24',reference=base)
    previous_idle = idle.audit(args.idle_reference/'faceclaw38',profile,components,'faceclaw38',reference=base)
    previous_write = ready.audit(args.write_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=base)
    previous_confirm = confirm.audit(args.write_confirm_reference/'faceclaw38',profile,components,'faceclaw38',reference=base)
    previous_reply = reply.audit(args.reply_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=base)
    previous_payload = payload.audit(args.reply_payload_reference/'faceclaw38',profile,components,'faceclaw38',reference=base)
    ram = (args.reply_payload_reference/'faceclaw38/exports/main-state-sram.bin').read_bytes()
    start = ready.COMMAND-0x20000000
    retained_command = ram[start:start+9]
    previous_reply_idle = reply_idle.audit(args.reply_idle_reference/'faceclaw38',profile,components,'faceclaw38',
        reference=base,retained_command=retained_command)
    stock = version.audit((args.version_write_ready_reference/'stock24').resolve(),profile,components,'stock24',reference=base)
    previous_version = version.audit(args.version_write_ready_reference/'faceclaw38',profile,components,'faceclaw38',
        reference=stock,retained_command=retained_command)
    stops = ((previous_idle,ready.PC),(previous_write,confirm.CONFIRM),(previous_confirm,reply.PC),
             (previous_reply,payload.PC),(previous_payload,reply_idle.PC),(previous_reply_idle,version.PC),(previous_version,PC))
    for old,pc in stops:
        original.check_pair(stock,old)
        if old['outcome']!='modeled-boundary' or old['stop_pc']!=pc:
            raise ValueError('Retained comparison differs from its original stopping point')
    if stock['outcome']!='first-frame' or not previous_version['hci_version_write_ready']['original_high']:
        raise ValueError('Retained reference lacks original version HIGH and confirmation')
    audit_lane = partial(audit,reference=stock,retained_command=retained_command)
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['hci_version_write_confirm']['original_high'] else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    capture = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if capture['hci_version_write_confirm']['original_high'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
