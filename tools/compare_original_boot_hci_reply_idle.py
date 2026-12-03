"""Trace the original Faceclaw idle GPIO read after the first synthetic reply."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import sys

import compare_original_boot_hci_reply_payload as payload

reply, confirm, ready, idle = payload.reply, payload.confirm, payload.ready, payload.idle
boot, gpio, original = payload.boot, payload.gpio, payload.original
PC, AFTER, BRANCH = 0x54A408, 0x54A40C, 0x54A4D0
SOURCE = Path(__file__).with_name('renode-original-boot-hci-reply-idle.cs')
NAME = 'hci-reply-idle.json'
RECORD = 'BLACKWALL_BOOT_HCI_REPLY_IDLE '


def verify_hooks(window, branch, after_pc=AFTER, branch_pc=BRANCH):
    expected = (('d8f80000',4),('c0f34050',4),('0028',2))
    offset = 0
    for encoding,width in expected:
        end = offset+width
        if window[offset:end] != bytes.fromhex(encoding):
            raise ValueError('Reply idle observer opcode or width differs')
        offset = end
    displacement = int.from_bytes(window[offset:offset+2],'little')
    if (after_pc!=PC+4 or displacement>>8!=0xD0 or PC+offset+4+2*(displacement&0xff)!=branch_pc
            or hashlib.sha256(branch).hexdigest()!='99c0c85a47332099bab709514fc79145886a6aeb66a758e2750aa6724dd48d1f'):
        raise ValueError('Reply idle observer is outside its original branch path')


def check_windows(main,lane,pin):
    payload.check_windows(main,lane,pin)
    address = pin['address']
    offset = (0x501AB0 if lane=='stock24' else PC)-address
    window = main[offset:offset+16]
    if hashlib.sha256(window).hexdigest()!=idle.WINDOW:
        raise ValueError('Original reply idle instruction window differs')
    if lane=='faceclaw38':
        target = BRANCH-address
        verify_hooks(window,main[target:target+10])


def derive(profile,components,lane):
    files = payload.derive(profile,components,lane)
    if lane=='stock24':
        return files
    strict = files['strict.cs'].decode()
    read = '                        if(HciIdleComparison.TryRead(address,cfg,out var idleValue))return idleValue;'
    strict = gpio.replace_once(strict,read,read+
        '\n                        if(HciReplyIdleComparison!=null && HciReplyIdleComparison.TryRead(address,cfg,out var replyIdleValue))return replyIdleValue;')
    prop = '        public BlackwallOriginalBootHciReplyPayload HciReplyPayloadComparison { get; set; }'
    strict = gpio.replace_once(strict,prop,prop+
        '\n        public BlackwallOriginalBootHciReplyIdle HciReplyIdleComparison { get; set; }')
    files['strict.cs'] = strict.encode()+b'\n'+SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciReplyIdle
def reply_idle_lineage():
 edges=header_observer.ChipSelect
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 if reply_payload_model.Received is None or idle_model.After is None or edges.Count!=8:return False
 if int(m['sysbus.iom6'].RetentionSnapshotReads)!=3 or points['hci-reply-payload-received']!=2 or points['hci-idle-check']!=2:return False
 if [int(edge[3]) for edge in edges]!=[1,0,1,0,0,1,0,1]:return False
 if [int(edge[1]) for edge in edges]!=[0x48a81c,0x48a804,0x48a81c,0x48a804,0x48a804,0x48a81c,0x48a804,0x48a81c]:return False
 for i in range(1,8):
  if int(edges[i-1][0])>int(edges[i][0]) or int(edges[i-1][2])>=int(edges[i][2]):return False
 return int(reply_payload_model.Received['instructions'])<int(edges[7][2])<int(cpu.ExecutedInstructions)
reply_idle_model=BlackwallOriginalBootHciReplyIdle(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],reply_payload_model,Func[bool](reply_idle_lineage),{AFTER:#x})
m['sysbus.guard'].HciReplyIdleComparison=reply_idle_model
'''
    runtime = gpio.replace_once(runtime,start,setup+start)
    output = f'Console.WriteLine({payload.RECORD!r}+json.dumps(reply_payload_result))'
    runtime = gpio.replace_once(runtime,output,output+f"""
reply_idle_result=dict(before=reply_payload_fields(reply_idle_model.Before),after=reply_payload_fields(reply_idle_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(reply_idle_result))
Console.WriteLine({RECORD!r}+json.dumps(reply_idle_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_idle(result, predecessor, native, header):
    before, after = result['before'],result['after']
    received = predecessor['received']
    events = native['events']
    reply_high = [e['sequence'] for e in events if e['label']=='hci-reply-ready-high']
    completed = [e for e in events if e['label']=='hci-reply-payload-received']
    checks = [e['sequence'] for e in events if e['label']=='hci-idle-check']
    if (len(completed)!=2 or len(reply_high)!=1 or len(checks)!=2 or not received
            or any((e['pc'],e['r0'])!=(payload.RECEIVED,0) for e in completed)
            or not completed[0]['sequence']<checks[0]<reply_high[0]<completed[1]['sequence']<checks[1]):
        raise ValueError('Missing ordered original initial and reply receives before their idle reads')
    following = [e for e in events if e['sequence']>completed[1]['sequence'] and e['label'].startswith('hci-idle-')]
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    if before is None and after is None and native['pc']==PC:
        if [(e['label'],e['pc']) for e in following]==[('hci-idle-check',PC)] and guards==[('guard',ready.ADDRESS,4,'read',1)]:
            return False
    expected = (('hci-idle-check',PC),('hci-idle-return',AFTER),('hci-idle-branch-low',BRANCH))
    context = dict(r0=0,r4=0,r5=0x2007713C,r6=0x20048964,r7=0x2007713C,r8=ready.ADDRESS,r9=15,
        sp=0x200488D8,lr=0x54A409,vtor=0x438000,caller=0x54A6C7,peer='Consumed',cs_known=True,
        cs_high=True,ready=0,position=15,headers=3,payloads=3,frames=3,payload_bytes=19,commands=1,
        replies=1,aborts=0,runtime_events=0,pending=False,spi_quiescent=True,length=15,direction=1,
        destination=0x20048968,returned_length=15,reply_sha256=received['reply_sha256'])
    if (before is None or after is None
            or any(not boot.same(w[key],value) for w in (before,after) for key,value in context.items())
            or before['pc']!=PC or after['pc']!=AFTER or before['last_read_pc']!=payload.PC
            or before['samples']!=received['samples'] or after['samples']!=before['samples']+1
            or after['last_read_pc']!=PC or after['instructions']!=before['instructions']+1
            or after['instructions']>native['instructions']
            or not received['ticks']<=before['ticks']<=after['ticks']<=native['virtual_ticks']
            or tuple((e['label'],e['pc']) for e in following)!=expected
            or [e['r0'] for e in following]!=[0,0,0]
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(following,following[1:]))):
        raise ValueError('Original reply idle LOW lacks the completed reply, caller or one-read witness')
    edges = [edge for edge in header['chip_select'] if edge[2]<=after['instructions']]
    if (len(edges)!=8 or not reply.verify_commits(edges[:6])
            or [row[1] for row in edges[-2:]]!=[0x48A804,0x48A81C]
            or [row[3] for row in edges[-2:]]!=[0,1]
            or any(a[0]>b[0] or a[2]>=b[2] for a,b in zip(edges,edges[1:]))
            or not edges[6][2]<received['instructions']<edges[7][2]<before['instructions']
            or not received['ticks']<=edges[7][0]<=before['ticks']):
        raise ValueError('Missing ordered original CS release before reply idle')
    return True



def verify_fourth_retention(initial_idle,native,peer):
    calls = [e for e in native['events'] if e['label'].startswith('iom6-retention-')]
    low = [e for e in native['events'] if e['label']=='hci-idle-branch-low']
    confirmed = [e for e in native['events'] if e['label']=='hci-write-confirm-high']
    write = [e for e in native['events'] if e['label']=='hci-write-ready-check']
    if ([(e['label'],e['pc']) for e in calls]!=list(idle.IOM_POINTS)*4
            or [e['r0'] for e in calls]!=[idle.IOM_HANDLE,0]*4
            or len(low)!=2 or len(confirmed)!=1 or len(write)!=2
            or initial_idle['after']['r0']!=0 or peer['retention_reads']!=4
            or not calls[0]['sequence']<calls[1]['sequence']<low[0]['sequence']
              <calls[2]['sequence']<calls[3]['sequence']<confirmed[0]['sequence']
              <calls[4]['sequence']<calls[5]['sequence']<low[1]['sequence']
              <calls[6]['sequence']<calls[7]['sequence']<write[1]['sequence']):
        raise ValueError('Missing four distinct ordered original IOM6 retention call/return pairs')
    return 3


def verify_next_write_guard(native,header,peer,*,later_write_sample=False):
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    regs = native['registers']
    rows = header['chip_select']
    stop_pc = ready.CONFIRM if later_write_sample else ready.PC
    if (native['pc']!=stop_pc or guards!=[('guard',ready.ADDRESS,4,'read',1)]
            or native['cfsr'] or native['hfsr'] or native['events_dropped']
            or regs[0]!=ready.ADDRESS or regs[8]!=9 or regs[10]!=0x20048894 or regs[13]!=0x200485B8
            or regs[14]!=0x549FB7 or native['vtor']!=0x438000
            or len(rows)!=9 or rows[-1][1]!=0x48A804 or rows[-1][3]!=0
            or not rows[-2][2]<rows[-1][2]<native['instructions']
            or peer!=dict(state='WriteHeaderReady',headers=3,payloads=3,frames=3,payload_bytes=19,aborts=0)):
        raise ValueError('Next distinct write-ready guard lacks current original context')


def audit(folder,profile,components,lane,*,reference,retained_command=None,derive_lane=derive,later_write_sample=False,
          version_confirmed=False,verify_retention=verify_fourth_retention):
    output = folder/'exports'
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane=='stock24':
        return payload.audit(folder,profile,components,lane,reference=reference)
    result = confirm.read_logged(folder,NAME,RECORD)
    prior = confirm.read_logged(folder,payload.NAME,payload.RECORD)
    header = confirm.read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    admitted = verify_idle(result,prior,native,header)
    if admitted:
        peer = confirm.read_logged(folder,idle.payload.NAME,idle.payload.RECORD)['final_peer']
        if not version_confirmed:
            verify_next_write_guard(native,header,peer,later_write_sample=later_write_sample)
        if retained_command is None or hashlib.sha256(retained_command).hexdigest()!=ready.COMMAND_SHA:
            raise ValueError('Retained command expectation is unverified')
    report = payload.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                           later_idle_sample=admitted,
                           verify_retention=verify_retention if admitted else confirm.verify_cleanup_retention,
                           retained_command=retained_command if admitted else None,
                           later_write_sample=later_write_sample,extra_samples=int(later_write_sample)+int(version_confirmed),version_confirmed=version_confirmed)
    if admitted:
        if report['outcome']!='modeled-boundary':
            raise ValueError('Competing guard after original reply idle')
        report['hci_idle']['cleanup_retention'].update(fourth_epoch=None)
        if version_confirmed:
            report['hci_idle']['cleanup_retention'].update(fifth_epoch=None)
    ram = (output/'main-state-sram.bin').read_bytes()
    terminal_matches = hashlib.sha256(ram[0x48968:0x48968+15]).hexdigest()==prior['received']['reply_sha256']
    report['hci_reply_idle'] = dict(result,original_low=admitted,terminal_sram_reply_preserved=terminal_matches)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference',
                  'write-confirm-reference','reply-ready-reference','reply-payload-reference','output'):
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
    previous_idle = idle.audit(args.idle_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    previous_write = ready.audit(args.write_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    previous_confirm = confirm.audit(args.write_confirm_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    previous_reply = reply.audit(args.reply_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    stock = payload.audit((args.reply_payload_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    previous_payload = payload.audit(args.reply_payload_reference/'faceclaw38',profile,components,'faceclaw38',reference=stock)
    for lane in (previous_idle,previous_write,previous_confirm,previous_reply,previous_payload):
        original.check_pair(stock,lane)
    if (stock['outcome']!='first-frame' or previous_idle['stop_pc']!=ready.PC
            or previous_write['stop_pc']!=confirm.CONFIRM or not previous_write['hci_write_ready']['original_high']
            or previous_confirm['stop_pc']!=reply.PC or not previous_confirm['hci_write_confirm']['original_high']
            or previous_reply['stop_pc']!=payload.PC or not previous_reply['hci_reply_ready']['original_high']
            or previous_payload['outcome']!='modeled-boundary' or previous_payload['stop_pc']!=PC
            or not previous_payload['hci_reply_payload']['reply_delivered']):
        raise ValueError('Retained chain lacks exact original reply-idle stop')
    payload_ram = (args.reply_payload_reference/'faceclaw38/exports/main-state-sram.bin').read_bytes()
    start = ready.COMMAND-0x20000000
    audit_lane = partial(audit,reference=stock,retained_command=payload_ram[start:start+9])
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}; reply idle admitted={candidate['hci_reply_idle']['original_low']}")
        return 0 if candidate['hci_reply_idle']['original_low'] and candidate['outcome']=='modeled-boundary' else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    capture = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if capture['hci_reply_idle']['original_low'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
