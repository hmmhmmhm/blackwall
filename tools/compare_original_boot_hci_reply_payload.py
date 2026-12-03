"""Trace the original first command's synthetic reply payload."""

import argparse
from functools import partial
import hashlib
import re
from pathlib import Path
import sys

import compare_original_boot_hci_reply_ready as reply

boot, gpio, idle, original, ready = reply.boot, reply.gpio, reply.idle, reply.original, reply.ready
confirm = reply.confirm
PC, AFTER, BRANCH, HIGH, RECEIVED = 0x54A388, 0x54A38C, 0x54A392, 0x54A394, 0x54A3EE
POINTS = (('hci-payload-return',AFTER),('hci-reply-payload-branch',BRANCH),
          ('hci-reply-payload-high',HIGH),('hci-reply-payload-received',RECEIVED))
WIDTHS = (4,4,2,2,2,2,2,2,2,4,4,2,2,2,4,2,4,2,2,2,4,2,2,2,2,2,2,2,2,4,2,4,2,2,2,2,2,2,2,2,4,2)
WINDOWS = {'stock24': 'a6d487e6531fc991dc16ea5782106b212e71070f4e58cd3a6f7a3135cf17b403',
           'faceclaw38': '8bebb43ab055ebc1139fecb93d47d92b3b889f05ce05a69e60851f25905bc734'}
SOURCE = Path(__file__).with_name('renode-original-boot-hci-reply-payload.cs')
NAME = 'hci-reply-payload.json'
RECORD = 'BLACKWALL_BOOT_HCI_REPLY_PAYLOAD '


def verify_thumb_hooks(window, points=POINTS):
    offset = 0
    actual = []
    for index,width in enumerate(WIDTHS):
        first = int.from_bytes(window[offset:offset+2],'little')
        if width != (4 if first>>11 in (0b11101,0b11110,0b11111) else 2):
            raise ValueError('Original reply-payload Thumb instruction width differs')
        if index in (1,3,4,len(WIDTHS)-1):
            actual.append(PC+offset)
        offset += width
    if tuple(actual)!=tuple(address for _,address in points):
        raise ValueError('Reply-payload observer is outside its pinned instruction boundary')


def check_windows(main,lane,pin):
    reply.check_windows(main,lane,pin)
    offset = (0x501A30 if lane=='stock24' else PC)-pin['address']
    window = main[offset:offset+0xA8]
    if hashlib.sha256(window).hexdigest()!=WINDOWS[lane]:
        raise ValueError('Original reply-payload instruction window differs')
    verify_thumb_hooks(window)
    if lane=='faceclaw38':
        caller = 0x54A6C2-pin['address']
        if hashlib.sha256(main[caller:caller+8]).hexdigest()!='4c0a2c8260103c3709d69d4609e19f7f9f21b823d169984af8e3cdecfff7c9d1':
            raise ValueError('Original reply receive caller differs')


def derive(profile,components,lane):
    files = reply.derive(profile,components,lane)
    if lane=='stock24':
        return files
    strict = files['strict.cs'].decode()
    read = '                        if(HciPayloadComparison.TryRead(address,cfg,out var payloadValue))return payloadValue;'
    strict = gpio.replace_once(strict,read,read+
        '\n                        if(HciReplyPayloadComparison!=null && HciReplyPayloadComparison.TryRead(address,cfg,out var replyPayloadValue))return replyPayloadValue;')
    member = '        public BlackwallOriginalBootHciReplyReady HciReplyReadyComparison { get; set; }'
    strict = gpio.replace_once(strict,member,member+
        '\n        public BlackwallOriginalBootHciReplyPayload HciReplyPayloadComparison { get; set; }')
    files['strict.cs'] = strict.encode()+b'\n'+SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciReplyPayload
def reply_payload_lineage():
 edges=header_observer.ChipSelect
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 if reply_ready_model.After is None or payload_model.After is None or edges.Count!=7:return False
 if int(m['sysbus.iom6'].RetentionSnapshotReads)!=3 or points['hci-reply-ready-high']!=1:return False
 if int(header_observer.ReadHits)!=2 or int(header_observer.ReturnHits)!=2 or points['hci-payload-check']!=2:return False
 if [int(edge[3]) for edge in edges]!=[1,0,1,0,0,1,0]:return False
 if [int(edge[1]) for edge in edges]!=[0x48a81c,0x48a804,0x48a81c,0x48a804,0x48a804,0x48a81c,0x48a804]:return False
 for i in range(1,7):
  if int(edges[i-1][0])>=int(edges[i][0]) or int(edges[i-1][2])>=int(edges[i][2]):return False
 return int(reply_ready_model.After['instructions'])<int(edges[6][2])<int(cpu.ExecutedInstructions)
reply_payload_model=BlackwallOriginalBootHciReplyPayload(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],reply_ready_model,Func[bool](reply_payload_lineage),{ready.COMMAND_SHA!r},{AFTER:#x},{RECEIVED:#x})
m['sysbus.guard'].HciReplyPayloadComparison=reply_payload_model
for label,pc in {POINTS[1:]!r}:
 observer.AddPoint(label,pc)
'''
    runtime = gpio.replace_once(runtime,start,setup+start)
    output = f'Console.WriteLine({reply.RECORD!r}+json.dumps(reply_ready_result))'
    runtime = gpio.replace_once(runtime,output,output+f"""
def reply_payload_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','command_sha256','reply_sha256'):values[key]=str(item.Value)
  elif key in ('cs_known','cs_high','pending','spi_quiescent'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
reply_payload_result=dict(before=reply_payload_fields(reply_payload_model.Before),after=reply_payload_fields(reply_payload_model.After),received=reply_payload_fields(reply_payload_model.Received))
File.WriteAllText('/work-output/{NAME}',json.dumps(reply_payload_result))
Console.WriteLine({RECORD!r}+json.dumps(reply_payload_result))
""")
    boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_payload(result, predecessor, native, header, ram, expected_reply, *, continued=False):
    before, after, received = (result[key] for key in ('before','after','received'))
    events = native['events']
    prior = [event for event in events if event['label']=='hci-reply-ready-high']
    if len(prior)!=1:
        raise ValueError('Original reply payload lacks one preceding reply-ready HIGH')
    scoped = [event for event in events
              if event['sequence']>prior[0]['sequence'] and event['label'] in dict(POINTS)]
    if before is None and after is None and received is None and not scoped and native['pc']==PC:
        return False,False
    context = dict(r4=0,r5=0x2007713C,r6=0x20048964,r7=0x2007713C,r8=ready.ADDRESS,r9=15,r10=0x200488E8,
        sp=0x200488D8,lr=0x57B35B,vtor=0x438000,caller=0x54A6C7,peer='ReplyPayloadReady',
        cs_known=True,cs_high=False,ready=1,headers=3,payloads=2,frames=2,payload_bytes=4,
        position=2,commands=1,replies=0,aborts=0,runtime_events=0,pending=False,header=0x0FC0,tx_header=0x81,
        command_sha256=ready.COMMAND_SHA,length=2,direction=2,tx_buffer=0x200488DC,rx_buffer=0x200488D8,
        spi_word=0x0FC0,spi_quiescent=True)
    if (before is None or after is None
            or any(not boot.same(w[key],value) for w in (before,after) for key,value in context.items())
            or not predecessor['after'] or before['samples']!=predecessor['after']['samples']+1
            or before['last_read_pc']!=0x54A264 or after['last_read_pc']!=PC or after['samples']!=before['samples']+1
            or before['pc']!=PC or before['r0']!=15 or after['pc']!=AFTER or after['r0']!=1<<21
            or after['instructions']!=before['instructions']+1
            or not before['ticks']<=after['ticks']<=native['virtual_ticks']
            or any(after[key]!=before[key] for key in ('spi_completed','spi_bytes'))
            or tuple((event['label'],event['pc']) for event in scoped)!=POINTS[:3+int(received is not None)]
            or [event['r0'] for event in scoped[:3]]!=[1<<21,1,1]):
        raise ValueError('Original reply-payload HIGH lacks the complete live peer and descriptor witness')
    commits = [edge for edge in header['chip_select'] if edge[2]<=after['instructions']]
    if (len(commits)!=7 or not reply.verify_commits(commits[:6])
            or commits[-1][1]!=0x48A804 or commits[-1][3]!=0
            or not commits[-2][0]<commits[-1][0]<=before['ticks']
            or not predecessor['after']['instructions']<commits[-1][2]<before['instructions']
            or not all(a['sequence']<b['sequence'] for a,b in zip(scoped,scoped[1:]))):
        raise ValueError('Original reply payload lacks the seventh ordered LOW commit')
    if received is None:
        return True,False

    raw_reply = ram[0x48968:0x48968+15]
    digest = hashlib.sha256(expected_reply).hexdigest()
    fields = dict(pc=RECEIVED,r0=0,caller=0x54A6C7,peer='AwaitReplyRelease',cs_known=True,cs_high=False,
        headers=3,payloads=3,frames=2,payload_bytes=19,position=15,commands=1,replies=0,aborts=0,pending=False,
        length=15,direction=1,rx_buffer=0x20048968,spi_quiescent=True,reply_sha256=digest)
    if (any(not boot.same(received[key],value) for key,value in fields.items())
            or scoped[-1]['r0']!=0 or received['samples']!=after['samples']
            or received['last_read_pc']!=PC or received['spi_completed']!=after['spi_completed']+1
            or received['spi_bytes']!=after['spi_bytes']+15
            or not after['instructions']<received['instructions']<=native['instructions']
            or not after['ticks']<=received['ticks']<=native['virtual_ticks']
            or (not continued and hashlib.sha256(raw_reply).hexdigest()!=digest)):
        raise ValueError('Original receive did not deliver the full configured synthetic reply into guest SRAM')
    return True,True


def verify_later_header(native,header,peer,previous,ram,*,result):
    before = result['before']
    events = native['events']
    expected = (reply.POINTS[-1],('hci-header-check',0x54A264),('hci-header-accepted-read',0x54A268),
                ('hci-payload-check',PC))
    matches = [i for i,e in enumerate(events) if e['label']==reply.POINTS[-1][0]]
    sequence = events[matches[0]:matches[0]+4] if len(matches)==1 else []
    if (tuple((e['label'],e['pc']) for e in sequence)!=expected
            or [e['r0'] for e in sequence]!=[1,0,1<<21,15]
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(sequence,sequence[1:]))
            or header['read_hits']!=2 or header['return_hits']!=2 or before['header']!=0x0FC0):
        raise ValueError('Missing actual second header exchange and original reply readiness sequence')


def audit(folder,profile,components,lane,*,reference,derive_lane=derive,later_idle_sample=False,
          verify_retention=confirm.verify_cleanup_retention,retained_command=None,later_write_sample=False,extra_samples=0,version_confirmed=False):
    output = folder/'exports'
    for prefix in ('initial-',''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane=='stock24':
        return reply.audit(folder,profile,components,lane,reference=reference)
    result = confirm.read_logged(folder,NAME,RECORD)
    predecessor = confirm.read_logged(folder,reply.NAME,reply.RECORD)
    header = confirm.read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    ram = (output/'main-state-sram.bin').read_bytes()
    orig_board = reply.derive(profile,components,'faceclaw38')['board.repl']
    data, = re.findall(rb'^    readDataHex: "([0-9a-f]{16})"$',orig_board,re.MULTILINE)
    expected_reply = bytes((4,14,12,1,1,253,0))+bytes.fromhex(data.decode())
    accepted,delivered = verify_payload(result,predecessor,native,header,ram,expected_reply,continued=later_idle_sample)
    later_idle = (native['pc']==idle.IDLE or later_idle_sample) and delivered
    verifier = partial(verify_later_header,result=result) if accepted else reply.verify_reply_header
    report = reply.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                         later_payload=accepted,later_idle=later_idle,verify_header=verifier,
                         extra_samples=extra_samples+int(later_idle_sample),later_idle_sample=later_idle_sample,
                         verify_retention=verify_retention,retained_command=retained_command,
                           later_write_sample=later_write_sample,version_confirmed=version_confirmed)
    if later_idle and not later_idle_sample:
        stopped_peer = confirm.read_logged(folder,idle.payload.NAME,idle.payload.RECORD)['final_peer']
        if (report['outcome']!='modeled-boundary'
                or [(g['name'],g['address'],g['width'],g['operation'],g['accesses']) for g in report['boundary']]
                   !=[('guard',ready.ADDRESS,4,'read',1)]
                or native['registers'][8]!=ready.ADDRESS or native['registers'][13]!=0x200488D8
                or native['registers'][14]!=0x54A409 or native['vtor']!=0x438000
                or stopped_peer!=dict(state='Consumed',headers=3,payloads=3,frames=3,payload_bytes=19,aborts=0)
                or int.from_bytes(ram[0x48964:0x48968],'little')!=15
                or len(header['chip_select'])!=8 or header['chip_select'][-1][1]!=0x48A81C
                or header['chip_select'][-1][3]!=1
                or not result['received']['instructions']<header['chip_select'][-1][2]<=native['instructions']):
            raise ValueError('Missing original CS release and single reply idle boundary')
    report['hci_reply_payload'] = dict(result,original_high=accepted,reply_delivered=delivered)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference',
                  'write-confirm-reference','reply-ready-reference','output'):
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
    stock = reply.audit((args.reply_ready_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    previous_reply = reply.audit(args.reply_ready_reference/'faceclaw38',profile,components,'faceclaw38',reference=stock)
    for lane in (previous_idle,previous_write,previous_confirm,previous_reply):
        original.check_pair(stock,lane)
    if (stock['outcome']!='first-frame' or previous_idle['stop_pc']!=ready.PC
            or previous_write['stop_pc']!=confirm.CONFIRM or not previous_write['hci_write_ready']['original_high']
            or previous_confirm['stop_pc']!=reply.PC or not previous_confirm['hci_write_confirm']['original_high']
            or previous_reply['outcome']!='modeled-boundary' or previous_reply['stop_pc']!=PC
            or not previous_reply['hci_reply_ready']['original_high']):
        raise ValueError('Retained chain lacks exact original reply-payload stop')
    audit_lane = partial(audit,reference=stock)
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['outcome']=='modeled-boundary' and candidate['hci_reply_payload']['reply_delivered'] else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    capture = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if capture['hci_reply_payload']['reply_delivered'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
