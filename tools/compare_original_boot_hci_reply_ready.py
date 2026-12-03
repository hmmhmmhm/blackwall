"""Trace one original Faceclaw HCI reply-ready read."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import sys

import compare_original_boot_hci_write_confirm as confirm

boot, gpio, idle, original, ready = confirm.boot, confirm.gpio, confirm.idle, confirm.original, confirm.ready
PC = 0x54A6A0
AFTER = PC + 2
BRANCH = 0x54A6A8
HIGH = 0x54A6B4
WINDOW = 'fc81c24532ecafd4971fd5e7ca0aba59ca9d19ab2e872de9a56f503b0e8cdb1e'
EXTENDED = '56f9e7fa4c2388ca91c6ca07ef8640c47dd9c248b5f4b92e038d03b09575179c'
POINTS = (('hci-reply-ready-check',PC),('hci-reply-ready-return',AFTER),
          ('hci-reply-ready-branch',BRANCH),('hci-reply-ready-high',HIGH))
SOURCE = Path(__file__).with_name('renode-original-boot-hci-reply-ready.cs')
NAME = 'hci-reply-ready.json'
RECORD = 'BLACKWALL_BOOT_HCI_REPLY_READY '
STEPS = ('0068','c0f34050','0028','04d1','dff8ac0b','8145','efd1','0124','002c')


def verify_thumb_hooks(window, points=POINTS):
    offset = 0
    addresses = []
    for index,step in enumerate(STEPS):
        opcode = bytes.fromhex(step)
        end = offset + len(opcode)
        if window[offset:end] != opcode:
            raise ValueError('Reply-ready Thumb opcode differs from the pinned sequence')
        if index in (0,1,3,8):
            addresses.append(PC+offset)
        offset = end
    if offset != len(window) or tuple(addresses) != tuple(address for _,address in points):
        raise ValueError('Reply-ready hook is outside the original Thumb instruction boundaries')


def check_windows(main, lane, pin):
    confirm.check_windows(main,lane,pin)
    offset = (0x501D48 if lane=='stock24' else PC)-pin['address']
    window = main[offset:offset+22]
    if hashlib.sha256(window[:16]).hexdigest()!=WINDOW or hashlib.sha256(window).hexdigest()!=EXTENDED:
        raise ValueError('Reply-ready instruction window differs from its pin')
    verify_thumb_hooks(window)
    if lane=='faceclaw38':
        caller = 0x54B10E-pin['address']
        if hashlib.sha256(main[caller:caller+8]).hexdigest()!='0859fce2b61fec494651450df14faf45b7c7b62cddd2c3469fe78c8e965c8ce4':
            raise ValueError('Original reply-wait wrapper caller differs from its pin')


def derive(profile, components, lane):
    files = confirm.derive(profile,components,lane)
    if lane=='stock24':
        return files
    files['board.repl'] = gpio.replace_once(files['board.repl'].decode(),
        '    replyWaitPc: 0x501d48\n','    replyWaitPc: 0x54a6a0\n').encode()
    source = files['strict.cs'].decode()
    condition = 'else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source = gpio.replace_once(source,condition,'''else if(HciReplyReadyComparison!=null && HciReplyReadyComparison.IsReplySite)
                    {
                        if(HciReplyReadyComparison.TryRead(address,cfg,out var replyValue))return replyValue;
                    }
                    '''+condition)
    member = '        public BlackwallOriginalBootHciWriteReady HciWriteConfirmComparison { get; set; }'
    source = gpio.replace_once(source,member,member+
        '\n        public BlackwallOriginalBootHciReplyReady HciReplyReadyComparison { get; set; }')
    files['strict.cs'] = source.encode()+b'\n'+SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciReplyReady
def reply_ready_lineage():
 edges=header_observer.ChipSelect
 if write_confirm_model.After is None or int(m['sysbus.iom6'].RetentionSnapshotReads)!=3 or edges.Count!=6:return False
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 if points['hci-write-confirm-high']!=1:return False
 if [int(edge[3]) for edge in edges]!=[1,0,1,0,0,1]:return False
 if [int(edge[1]) for edge in edges]!=[0x48a81c,0x48a804,0x48a81c,0x48a804,0x48a804,0x48a81c]:return False
 for i in range(1,6):
  if int(edges[i-1][0])>=int(edges[i][0]) or int(edges[i-1][2])>=int(edges[i][2]):return False
 return int(write_confirm_model.After['instructions'])<int(edges[4][2]) and int(edges[5][2])<int(cpu.ExecutedInstructions)
reply_ready_model=BlackwallOriginalBootHciReplyReady(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],write_confirm_model,Func[bool](reply_ready_lineage),{ready.COMMAND_SHA!r},{AFTER:#x})
m['sysbus.guard'].HciReplyReadyComparison=reply_ready_model
for label,pc in {POINTS!r}:
 observer.AddPoint(label,pc)
'''
    runtime = gpio.replace_once(runtime,start,setup+start)
    output = f'Console.WriteLine({confirm.RECORD!r}+json.dumps(write_confirm_result))'
    runtime = gpio.replace_once(runtime,output,output+f"""
def reply_ready_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','command_sha256','tx_hex_sha256'):values[key]=str(item.Value)
  elif key in ('cs_known','cs_high','pending','quiescent','accepted_command_matches'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
reply_ready_result=dict(before=reply_ready_fields(reply_ready_model.Before),after=reply_ready_fields(reply_ready_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(reply_ready_result))
Console.WriteLine({RECORD!r}+json.dumps(reply_ready_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_commits(edges):
    return ([row[3] for row in edges] == [1,0,1,0,0,1]
            and [row[1] for row in edges] == [0x48A81C,0x48A804,0x48A81C,0x48A804,0x48A804,0x48A81C]
            and all(a[0]<b[0] and a[2]<b[2] for a,b in zip(edges,edges[1:])))


def verify_reply(result, prior, native, header, ram, *, retained_command=None,version_confirmed=False):
    before, after = result['before'], result['after']
    events = [e for e in native['events'] if e['label'].startswith('hci-reply-ready-')]
    if version_confirmed:
        if len(events)!=len(POINTS)+1 or (events[-1]['label'],events[-1]['pc'])!=POINTS[0]:
            raise ValueError('Missing separately guarded version reply readiness')
        events = events[:-1]
    if before is None and after is None and native['pc']==PC:
        if tuple((e['label'],e['pc']) for e in events)==POINTS[:1]:
            return False
    if before is None or after is None:
        raise ValueError('Missing initial or final admitted reply-ready sample')
    pos = ready.COMMAND-0x20000000
    command = ram[pos:pos+9] if retained_command is None else retained_command
    # Compare the captured peer's actual TX history with the modeled byte sequence.
    # This hashes outbound bytes only and makes no assertion about returned SPI bytes.
    expected_tx = bytes.fromhex('8100') + bytes(4) + bytes.fromhex('4200') + command
    required = dict(r4=0,r5=ready.COMMAND,r6=0x20048968,r7=0x20048964,r8=0x2007713C,r9=0,
        sp=0x20048940,caller=0x54B113,saved_length_ptr=0x20048964,vtor=0x438000,
        peer='ReplyQueued',cs_known=True,cs_high=True,ready=1,headers=2,payloads=2,frames=2,
        payload_bytes=4,position=9,aborts=0,write_headers=1,command_bytes=9,commands=1,replies=0,pending=False,
        runtime_events=0,quiescent=True,command_sha256=ready.COMMAND_SHA,
        tx_hex_sha256=hashlib.sha256(expected_tx.hex().encode('ascii')).hexdigest(),tx_bytes=17,
        accepted_command_matches=True)
    if (not prior['after'] or any(not boot.same(w[k],v) for w in (before,after) for k,v in required.items())
            or hashlib.sha256(command).hexdigest()!=ready.COMMAND_SHA
            or (retained_command is None and (int.from_bytes(ram[0x4895c:0x48960],'little')!=0x54B113
                or int.from_bytes(ram[0x48960:0x48964],'little')!=0x20048964))):
        raise ValueError('Original reply-ready caller, command or observed SPI TX differs')
    edges = [edge for edge in header['chip_select'] if edge[2]<=after['instructions']]
    if (not verify_commits(edges)
            or not prior['after']['instructions']<edges[4][2]<edges[5][2]<before['instructions']
            or not prior['after']['ticks']<=edges[4][0]<edges[5][0]<=before['ticks']
            or before['pc']!=PC or before['r0']!=ready.ADDRESS or before['last_read_pc']!=confirm.CONFIRM
            or before['samples']!=prior['after']['samples'] or after['samples']!=before['samples']+1
            or after['pc']!=AFTER or after['r0']!=1<<21 or after['last_read_pc']!=PC
            or after['instructions']!=before['instructions']+1 or after['instructions']>native['instructions']
            or not before['ticks']<=after['ticks']<=native['virtual_ticks']
            or tuple((e['label'],e['pc']) for e in events)!=POINTS
            or [e['r0'] for e in events]!=[ready.ADDRESS,1<<21,1,1]
            or any(a['sequence']>=b['sequence'] for a,b in zip(events,events[1:]))):
        raise ValueError('Reply-ready GPIO word, one-read budget, CS order or original branch differs')
    return True


def verify_reply_header(native, header, peer, reply, ram):
    tail = native['events'][-4:]
    expected = (POINTS[-1],('hci-header-check',0x54A264),('hci-header-accepted-read',0x54A268),
                ('hci-payload-check',0x54A388))
    cs = header['chip_select']
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    registers = native['registers']
    offset = 0x488D8
    if (native['pc']!=0x54A388 or guards!=[('guard',ready.ADDRESS,4,'read',1)]
            or tuple((e['label'],e['pc']) for e in tail)!=expected
            or [e['r0'] for e in tail]!=[1,0,1<<21,15]
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(tail,tail[1:]))
            or header['read_hits']!=2 or header['return_hits']!=2
            or not verify_commits(cs[:-1]) or len(cs)!=7 or cs[-1][1]!=0x48A804 or cs[-1][3]!=0
            or not reply['after']['instructions']<cs[-1][2]<native['instructions']
            or not reply['after']['ticks']<=cs[-1][0]<=native['virtual_ticks']
            or peer!=dict(state='ReplyPayloadReady',headers=3,payloads=2,frames=2,payload_bytes=4,aborts=0)
            or registers[8]!=ready.ADDRESS or registers[9]!=15 or registers[13]!=0x200488D8
            or registers[14]!=0x57B35B or native['vtor']!=0x438000
            or ram[offset:offset+2]!=bytes.fromhex('c00f') or ram[offset+4:offset+6]!=bytes.fromhex('8100')):
        raise ValueError('Second original HCI header or resulting reply-payload guard differs')


def audit(folder, profile, components, lane, *, reference, derive_lane=derive, later_payload=False,
          later_idle=False, verify_header=verify_reply_header, extra_samples=0, later_idle_sample=False,
          verify_retention=confirm.verify_cleanup_retention, retained_command=None,later_write_sample=False,version_confirmed=False):
    output = folder/'exports'
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane=='stock24':
        return confirm.audit(folder,profile,components,lane,reference=reference)
    result = confirm.read_logged(folder,NAME,RECORD)
    prior = confirm.read_logged(folder,confirm.NAME,confirm.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    header = confirm.read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    ram = (output/'main-state-sram.bin').read_bytes()
    accepted = verify_reply(result,prior,native,header,ram,retained_command=retained_command,version_confirmed=version_confirmed)
    if accepted:
        peer = confirm.read_logged(folder,idle.payload.NAME,idle.payload.RECORD)['final_peer']
        verify_header(native,header,peer,result,ram)
    report = confirm.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                           extra_samples=extra_samples+int(accepted)+int(later_payload),later_header=accepted,
                           later_payload=later_payload,later_idle=later_idle,later_idle_sample=later_idle_sample,
                           verify_retention=verify_retention,retained_command=retained_command,
                           later_write_sample=later_write_sample,version_confirmed=version_confirmed)
    if accepted and report['outcome']!='modeled-boundary':
        raise ValueError('Competing stop at original reply payload')
    report['hci_reply_ready'] = dict(result,original_high=accepted,later_header_observed=accepted)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference',
                  'write-confirm-reference','output'):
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
    retained_idle = idle.audit(args.idle_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    original.check_pair(baseline,retained_idle)
    retained_ready = ready.audit(args.write_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    stock = confirm.audit((args.write_confirm_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    retained_confirm = confirm.audit(args.write_confirm_reference/'faceclaw38',profile,components,'faceclaw38',reference=stock)
    original.check_pair(stock,retained_ready)
    original.check_pair(stock,retained_confirm)
    if (stock['outcome']!='first-frame' or retained_idle['stop_pc']!=ready.PC
            or retained_ready['stop_pc']!=confirm.CONFIRM or not retained_ready['hci_write_ready']['original_high']
            or retained_confirm['outcome']!='modeled-boundary' or retained_confirm['stop_pc']!=PC
            or not retained_confirm['hci_write_confirm']['original_high']):
        raise ValueError('Retained write-confirm comparison lacks the exact reply-ready stop')
    audit_lane = partial(audit,reference=stock)
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['hci_reply_ready']['original_high'] else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    capture = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if capture['hci_reply_ready']['original_high'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
