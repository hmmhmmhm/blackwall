"""Trace one original Faceclaw write-ready read for the controller version request."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import sys

import compare_original_boot_hci_reply_idle as reply_idle

payload, reply, confirm, ready = reply_idle.payload, reply_idle.reply, reply_idle.confirm, reply_idle.ready
boot, gpio, original, idle = reply_idle.boot, reply_idle.gpio, reply_idle.original, reply_idle.idle
PC, AFTER, HIGH = ready.PC, ready.AFTER_LOAD, 0x549FD8
COMMAND, STACK = 0x20048894, 0x200485B8
COMMAND_SHA = '98126c100098bc7a913bf6598904f30051af713f0cac7a67d53c74ad8a9175ba'
CALLERS = (
    (0x54A1A4,'9563e4cd4e01dcb1b92a5e5d3a6e6742c0f6041c135de2225e55e22df88a1e53'),
    (0x54A682,'7bd0e076929830160261c0eab272f2ed6044fd2013fedd18da5b8fc9466802fd'),
    (0x54AB00,'b3d01c1af7d0ccfd2ad84e067508a8e247bdf7678720b88ee98d9794777cd80b'),
)
SOURCE = Path(__file__).with_name('renode-original-boot-hci-version-write-ready.cs')
NAME = 'hci-version-write-ready.json'
RECORD = 'BLACKWALL_BOOT_HCI_VERSION_WRITE_READY '


def check_windows(main,lane,pin):
    reply_idle.check_windows(main,lane,pin)
    if lane=='faceclaw38':
        for pc,digest in CALLERS:
            offset = pc-pin['address']
            if hashlib.sha256(main[offset:offset+8]).hexdigest()!=digest:
                raise ValueError('Original version-command BL window differs')
        offset = PC-pin['address']
        steps = tuple(opcode for _,opcode in ready.THUMB_STEPS)
        if PC+sum(map(len,steps[:4]))!=HIGH or main[offset:offset+16]!=b''.join(steps):
            raise ValueError('Version write-ready observer is outside the pinned Thumb branch')


def derive(profile,components,lane):
    files = reply_idle.derive(profile,components,lane)
    if lane=='stock24':
        return files
    source = files['strict.cs'].decode()
    read = '                        if(HciWriteReadyComparison.TryRead(address,cfg,out var writeReadyValue))return writeReadyValue;'
    source = gpio.replace_once(source,read,read+
        '\n                        if(HciVersionWriteReadyComparison!=null && HciVersionWriteReadyComparison.TryRead(address,cfg,out var versionReadyValue))return versionReadyValue;')
    prop = '        public BlackwallOriginalBootHciReplyIdle HciReplyIdleComparison { get; set; }'
    source = gpio.replace_once(source,prop,prop+
        '\n        public BlackwallOriginalBootHciVersionWriteReady HciVersionWriteReadyComparison { get; set; }')
    files['strict.cs'] = source.encode()+b'\n'+SOURCE.read_bytes()
    runtime = files['run.py'].decode()
    start = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup = f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciVersionWriteReady
def version_write_ready_lineage():
 edges=header_observer.ChipSelect
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 if reply_idle_model.After is None or edges.Count!=9 or int(m['sysbus.iom6'].RetentionSnapshotReads)!=4:return False
 if points['hci-idle-branch-low']!=2 or points['hci-write-ready-check']!=2:return False
 if [int(edge[3]) for edge in edges]!=[1,0,1,0,0,1,0,1,0]:return False
 if [int(edge[1]) for edge in edges]!=[0x48a81c,0x48a804,0x48a81c,0x48a804,0x48a804,0x48a81c,0x48a804,0x48a81c,0x48a804]:return False
 for i in range(1,9):
  if int(edges[i-1][0])>int(edges[i][0]) or int(edges[i-1][2])>=int(edges[i][2]):return False
 return int(reply_idle_model.After['instructions'])<int(edges[8][2])<int(cpu.ExecutedInstructions)
version_write_ready_model=BlackwallOriginalBootHciVersionWriteReady(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],reply_idle_model,Func[bool](version_write_ready_lineage),{COMMAND_SHA!r},{AFTER:#x})
m['sysbus.guard'].HciVersionWriteReadyComparison=version_write_ready_model
observer.AddPoint('hci-version-write-ready-high',{HIGH:#x})
'''
    runtime = gpio.replace_once(runtime,start,setup+start)
    output = f'Console.WriteLine({reply_idle.RECORD!r}+json.dumps(reply_idle_result))'
    runtime = gpio.replace_once(runtime,output,output+f"""
def version_write_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','command_sha256'):values[key]=str(item.Value)
  elif key in ('cs_known','cs_high','pending','spi_quiescent','version_scenario'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
version_write_result=dict(before=version_write_fields(version_write_ready_model.Before),after=version_write_fields(version_write_ready_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(version_write_result))
Console.WriteLine({RECORD!r}+json.dumps(version_write_result))
""")
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_version_sample(result,previous,native,header,ram,*,version_confirmed=False):
    before,after = result['before'],result['after']
    low = [event['sequence'] for event in native['events'] if event['label']=='hci-idle-branch-low']
    if len(low)!=2 or previous['after'] is None:
        raise ValueError('Version write-ready lacks both original idle branches')
    labels = {'hci-write-ready-check','hci-write-ready-return','hci-write-ready-confirm','hci-version-write-ready-high'}
    events = [event for event in native['events'] if event['sequence']>low[-1] and event['label'] in labels]
    guards = [(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
              for row in native['guards'] if row['accesses']]
    if (before is None and after is None and native['pc']==PC
            and [(event['label'],event['pc']) for event in events]==[ready.POINTS[0]]
            and guards==[('guard',ready.ADDRESS,4,'read',1)]):
        return False
    common = dict(r4=0x2007713C,r5=0,length=9,command=COMMAND,sp=STACK,lr=0x549FB7,vtor=0x438000,
        caller=0x54A1A9,write_wrapper=0x54A687,version_caller=0x54AB05,header_request=0x42,
        peer='WriteHeaderReady',cs_known=True,cs_high=False,ready=1,position=15,headers=3,
        payloads=3,frames=3,payload_bytes=19,commands=1,write_headers=1,command_bytes=0,replies=1,
        aborts=0,runtime_events=0,pending=False,spi_quiescent=True,version_scenario=True,command_sha256=COMMAND_SHA)
    expected = (ready.POINTS[0],ready.POINTS[1],('hci-version-write-ready-high',HIGH),ready.POINTS[2])
    if (before is None or after is None
            or (not version_confirmed and (native['pc']!=ready.CONFIRM
                or guards!=[('guard',ready.ADDRESS,4,'read',1)]))
            or any(not boot.same(s[key],value) for s in (before,after) for key,value in common.items())
            or tuple((e['label'],e['pc']) for e in events)!=expected
            or [e['r0'] for e in events]!=[ready.ADDRESS,1<<21,1,ready.ADDRESS]
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(events,events[1:]))
            or before['pc']!=PC or before['r0']!=ready.ADDRESS or before['last_read_pc']!=reply_idle.PC
            or before['samples']!=previous['after']['samples']
            or after['pc']!=AFTER or after['r0']!=1<<21 or after['last_read_pc']!=PC
            or after['samples']!=before['samples']+1 or after['instructions']!=before['instructions']+1
            or after['instructions']>native['instructions']
            or not previous['after']['ticks']<=before['ticks']<=after['ticks']<=native['virtual_ticks']):
        raise ValueError('Version write-ready does not show one original HIGH and distinct strict confirmation')
    rows = header['chip_select']
    if version_confirmed:
        rows = [row for row in rows if row[2]<=after['instructions']]
    if (len(rows)!=9 or not reply.verify_commits(rows[:6])
            or [row[3] for row in rows[-3:]]!=[0,1,0]
            or [row[1] for row in rows[-3:]]!=[0x48A804,0x48A81C,0x48A804]
            or any(a[0]>b[0] or a[2]>=b[2] for a,b in zip(rows,rows[1:]))
            or not previous['after']['instructions']<rows[-1][2]<before['instructions']
            or rows[-1][0]>before['ticks']):
        raise ValueError('Version write-ready lacks the ninth ordered original LOW commit')
    start = COMMAND-0x20000000
    stack = STACK-0x20000000
    saved = ((0x1AC,0x54A687,4),(0x1CC,0x54AB05,4))
    if not version_confirmed:
        saved += ((4,0x42,2),(0x44,0x54A1A9,4))
    if (hashlib.sha256(ram[start:start+9]).hexdigest()!=COMMAND_SHA
            or any(int.from_bytes(ram[stack+offset:stack+offset+size],'little')!=value
                   for offset,value,size in saved)):
        raise ValueError('Stopped original version command or saved caller words differ')
    return True


def audit(folder,profile,components,lane,*,reference,retained_command=None,derive_lane=derive,
          version_confirmed=False,verify_retention=reply_idle.verify_fourth_retention):
    output = folder/'exports'
    for prefix in ('initial-', ''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if lane=='stock24':
        return reply_idle.audit(folder,profile,components,lane,reference=reference)
    record = confirm.read_logged(folder,NAME,RECORD)
    previous = confirm.read_logged(folder,reply_idle.NAME,reply_idle.RECORD)
    native = boot.read_json(output/'boot-reset.json')
    header = confirm.read_logged(folder,idle.payload.header.NAME,idle.payload.header.RECORD)
    accepted = verify_version_sample(record,previous,native,header,(output/'main-state-sram.bin').read_bytes(),
                                     version_confirmed=version_confirmed)
    report = reply_idle.audit(folder,profile,components,lane,reference=reference,
                             retained_command=retained_command,derive_lane=derive_lane,later_write_sample=accepted,
                             version_confirmed=version_confirmed,verify_retention=verify_retention)
    if accepted and report['outcome']!='modeled-boundary':
        raise ValueError('Competing stop at the second original write confirmation')
    report['hci_version_write_ready'] = dict(record,original_high=accepted)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','idle-reference','write-ready-reference',
                  'write-confirm-reference','reply-ready-reference','reply-payload-reference',
                  'reply-idle-reference','output'):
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
    previous_payload = payload.audit(args.reply_payload_reference/'faceclaw38',profile,components,'faceclaw38',reference=baseline)
    ram = (args.reply_payload_reference/'faceclaw38/exports/main-state-sram.bin').read_bytes()
    first_command = ready.COMMAND-0x20000000
    retained_command = ram[first_command:first_command+9]
    stock = reply_idle.audit((args.reply_idle_reference/'stock24').resolve(),profile,components,'stock24',reference=baseline)
    previous_reply_idle = reply_idle.audit(args.reply_idle_reference/'faceclaw38',profile,components,'faceclaw38',
                                          reference=stock,retained_command=retained_command)
    expectations = ((previous_idle,ready.PC),(previous_write,confirm.CONFIRM),(previous_confirm,reply.PC),
                    (previous_reply,payload.PC),(previous_payload,reply_idle.PC),(previous_reply_idle,PC))
    for old,pc in expectations:
        original.check_pair(stock,old)
        if old['outcome']!='modeled-boundary' or old['stop_pc']!=pc:
            raise ValueError('Retained chain differs from its original stopping points')
    old_ram = (args.reply_idle_reference/'faceclaw38/exports/main-state-sram.bin').read_bytes()
    offset = COMMAND-0x20000000
    if (stock['outcome']!='first-frame' or not previous_reply_idle['hci_reply_idle']['original_low']
            or hashlib.sha256(old_ram[offset:offset+9]).hexdigest()!=COMMAND_SHA):
        raise ValueError('Retained idle comparison lacks the exact original version request')
    audit_lane = partial(audit,reference=stock,retained_command=retained_command)
    if args.audit:
        fresh = audit_lane((args.output/'stock24').resolve(),profile,components,'stock24')
        candidate = audit_lane(args.output/'faceclaw38',profile,components,'faceclaw38')
        original.check_pair(fresh,candidate)
        print(f"stock24: {fresh['outcome']}")
        print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
        return 0 if candidate['hci_version_write_ready']['original_high'] else 1
    if args.boot is None or args.stock_main is None:
        parser.error('--package requires --boot and --stock-main')
    status = original.compare(args,prepare_lane=prepare,audit_lane=audit_lane,stream=False)
    if status:
        return status
    capture = boot.read_json(args.output/'comparison.json')['lanes'][-1]
    return 0 if capture['hci_version_write_ready']['original_high'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
