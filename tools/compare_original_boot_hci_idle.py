"""Trace the original Faceclaw idle-ready read after the virtual controller frame."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_hci_payload as payload
from compare_original_boot_iom6 import HANDLE as IOM_HANDLE, POINTS as IOM_POINTS

gpio = payload.gpio
original = payload.original
boot = payload.boot
SOURCE = Path(__file__).with_name('renode-original-boot-hci-idle.cs')
IDLE = 0x54a408
ADDRESS = 0x40010410
PINS = {'stock24': 0x501ab0, 'faceclaw38': IDLE}
WINDOW = '9a4bd45f7db3e9cfaffad07927f2b38662f5c852a1edee5b82bc8f5951ade6d3'
NAME = 'hci-idle.json'
RECORD = 'BLACKWALL_BOOT_HCI_IDLE '


def check_windows(main,lane,pin):
    payload.check_windows(main,lane,pin)
    offset=PINS[lane]-pin['address']
    if hashlib.sha256(main[offset:offset+16]).hexdigest()!=WINDOW:
        raise ValueError('Original HCI idle instruction window differs from its pin')


def derive(profile,components,lane):
    files=payload.derive(profile,components,lane)
    if lane=='stock24':
        return files
    files['board.repl']=gpio.replace_once(files['board.repl'].decode(),
        '    idlePc: 0x501ab0\n    writePc: 0x501676\n',
        '    idlePc: 0x54a408\n    writePc: 0x501676\n').encode()
    source=files['strict.cs'].decode()
    check='else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source=gpio.replace_once(source,check,'''else if(HciIdleComparison!=null && HciIdleComparison.IsIdleSite)
                    {
                        if(HciIdleComparison.TryRead(address,cfg,out var idleValue))return idleValue;
                    }
                    '''+check)
    member='        public IBlackwallEm9305Reset Em9305Reset { get; }'
    source=gpio.replace_once(source,member,member+'\n        public BlackwallOriginalBootHciIdle HciIdleComparison { get; set; }')
    files['strict.cs']=source.encode()+b'\n'+SOURCE.read_bytes()
    runtime=files['run.py'].decode()
    start='start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup=f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciIdle
def idle_lineage():
 return payload_lineage() and payload_model.Before is not None and payload_model.After is not None and header_observer.ChipSelect.Count==3 and [int(edge[3]) for edge in header_observer.ChipSelect]==[1,0,1]
idle_model=BlackwallOriginalBootHciIdle(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],Func[bool](idle_lineage),{payload.RX_SHA!r})
m['sysbus.guard'].HciIdleComparison=idle_model
observer.AddPoint('hci-idle-check',0x54a408)
observer.AddPoint('hci-idle-return',0x54a40c)
observer.AddPoint('hci-idle-branch-low',0x54a4d0)
'''
    runtime=gpio.replace_once(runtime,start,setup+start)
    output="Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime=gpio.replace_once(runtime,output,output+f"""
def idle_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','payload_sha256'):values[key]=str(item.Value)
  elif key in ('cs_known','cs_high','pending'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
idle_result=dict(before=idle_fields(idle_model.Before),after=idle_fields(idle_model.After))
File.WriteAllText('/work-output/{NAME}',json.dumps(idle_result))
Console.WriteLine({RECORD!r}+json.dumps(idle_result))
""")
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_idle(record,native,report,*,later_idle=False,later_idle_sample=False):
    before,after=record['before'],record['after']
    events=[event for event in native['events'] if event['label'].startswith('hci-idle-')]
    expected=[('hci-idle-check',IDLE),('hci-idle-return',IDLE+4),('hci-idle-branch-low',0x54a4d0)]
    if later_idle:
        expected.append(('hci-idle-check',IDLE))
    if later_idle_sample:
        expected.extend((('hci-idle-return',IDLE+4),('hci-idle-branch-low',0x54a4d0)))
    if [(event['label'],event['pc']) for event in events]!=expected[:len(events)]:
        raise ValueError('Unexpected original HCI idle read observations')
    if before is None or after is None:
        if before is not None or after is not None or report['stop_pc']!=IDLE or report['outcome']!='modeled-boundary':
            raise ValueError('Missing idle sample without original modeled boundary')
        return False
    earlier=[event['sequence'] for event in native['events'] if event['label']=='hci-payload-return']
    if (len(earlier)!=1+int(later_idle) or len(events)<2 or earlier[0]>=events[0]['sequence']
            or (later_idle and (len(events)!=4+2*int(later_idle_sample) or not events[2]['sequence']<earlier[1]<events[3]['sequence']))
            or any(a['sequence']>=b['sequence'] for a,b in zip(events,events[1:]))):
        raise ValueError('Original idle read lacks ordered payload lineage')
    rows=report['hci_header']['chip_select']
    prev=[row for row in rows if row[2]<=before['instructions']]
    if [row[3] for row in prev]!=[1,0,1] or prev[-1][0]>before['ticks']:
        raise ValueError('No committed HIGH chip select after original payload')
    required=dict(r8=ADDRESS,sp=0x20048918,lr=0x54a409,vtor=0x438000,peer='Consumed',cs_known=True,
                  cs_high=True,ready=0,headers=1,payloads=1,payload_bytes=4,frames=1,aborts=0,pending=False,
                  length=4,direction=1,destination=0x2004898c,payload_sha256=payload.RX_SHA)
    if any(not boot.same(snapshot[key],value) for snapshot in (before,after) for key,value in required.items()):
        raise ValueError('Original idle sample differs from the exact consumed peer and RX evidence')
    if (before['pc']!=IDLE or after['pc']!=IDLE+4 or after['r0']!=0 or after['last_read_pc']!=IDLE
            or after['samples']!=before['samples']+1 or not before['instructions']<after['instructions']<=native['instructions']
            or not before['ticks']<=after['ticks']<=native['virtual_ticks']):
        raise ValueError('Original HCI idle GPIO word or one-read budget differs')
    return len(events)==3+int(later_idle)+2*int(later_idle_sample) and events[2]['r0']==0


def cleanup_retention_count(record,native,peer,*,write_boundary=0x549fce):
    if peer['retention_reads']==1:
        return 0
    low=[event for event in native['events'] if event['label']=='hci-idle-branch-low']
    guards=[(row['name'],row['address'],row['width'],row['operation'],row['accesses'])
            for row in native['guards'] if row['accesses']]
    iom_events=[event for event in native['events'] if event['label'].startswith('iom6-retention-')]
    if ([(event['label'],event['pc']) for event in iom_events]!=list(IOM_POINTS)*2
            or [event['r0'] for event in iom_events]!=[IOM_HANDLE,0,IOM_HANDLE,0]
            or len(low)!=1 or not iom_events[0]['sequence']<iom_events[1]['sequence']<low[0]['sequence']
            <iom_events[2]['sequence']<iom_events[3]['sequence']):
        raise ValueError('Missing distinct original IOM6 cleanup call/return after idle LOW')
    if (peer['retention_reads']!=2 or record['after'] is None or record['after']['r0']!=0
            or len(low)!=1 or low[0]['pc']!=0x54a4d0 or low[0]['r0']!=0
            or native['pc']!=write_boundary or native['registers'][0]!=ADDRESS
            or guards!=[('guard',ADDRESS,4,'read',1)]
            or peer['final_peer']!=dict(state='WriteHeaderReady',headers=1,payloads=1,payload_bytes=4,frames=1,aborts=0)):
        raise ValueError('Later retention count lacks this original idle cleanup and write-ready stop')
    return 1


def audit(folder,profile,components,lane,*,reference,derive_lane=derive,
          retention_count=cleanup_retention_count,extra_samples=0,later_header=False,later_payload=False,later_idle=False,later_idle_sample=False):
    output=folder/'exports'
    result=None
    later_retention=0
    if lane=='faceclaw38':
        result=boot.read_json(output/NAME)
        if not boot.same(result,boot.logged_json((folder/'renode.log').read_text(),RECORD)):
            raise ValueError('HCI idle evidence differs from its native log')
        later_retention=retention_count(result,boot.read_json(output/'boot-reset.json'),
                                                 boot.read_json(output/payload.NAME))

    def verify_previous(record,native,report,ram):
        if result['after'] is None:
            return payload.verify_received_payload(record,native,report,ram)
        return verify_idle(result,native,report,later_idle=later_idle,later_idle_sample=later_idle_sample)

    report=payload.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                        extra_samples=extra_samples+int(result is not None and result['after'] is not None),verify_received=verify_previous,
                        later_retention=later_retention,later_header=later_header,later_payload=later_payload)
    for prefix in ('initial-',''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if result is not None:
        if (result['before'] is not None
                and result['before']['samples']!=report['hci_payload']['after']['samples']):
            raise ValueError('Original idle sample does not follow the accepted payload readiness sample')
        result['original_low_branch']=verify_idle(result,boot.read_json(output/'boot-reset.json'),report,later_idle=later_idle,later_idle_sample=later_idle_sample)
        if later_retention:
            result['cleanup_retention']=dict(later_reads=later_retention,distinct_eligible_epoch_inferred=True,second_epoch=None)
        report['hci_idle']=result
    return report


def audit_reference(matched,prior_xip,prior_gpio27,prior_iom,prior_reset,prior_header,prior_payload,profile,components):
    reference=payload.audit_reference(matched,prior_xip,prior_gpio27,prior_iom,prior_reset,prior_header,profile,components)
    stock=payload.audit((prior_payload/'stock24').resolve(),profile,components,'stock24',reference=reference)
    folder=prior_payload/'faceclaw38'
    candidate=payload.audit(folder,profile,components,'faceclaw38',reference=reference)
    original.check_pair(stock,candidate)
    native=boot.read_json(folder/'exports/boot-reset.json')
    if (stock['outcome']!='first-frame' or candidate['outcome']!='modeled-boundary' or candidate['stop_pc']!=IDLE
            or not candidate['hci_payload']['payload_received'] or native['registers'][8]!=ADDRESS
            or native['registers'][14]!=0x54a409 or native['vtor']!=0x438000):
        raise ValueError('Reference lacks the original Faceclaw idle-ready stop')
    return stock


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference',
                  'header-reference','payload-reference','output'):
        parser.add_argument('--'+stage,type=Path,required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--package',type=Path)
    parser.add_argument('--boot',type=Path)
    parser.add_argument('--stock-main',type=Path)
    args=parser.parse_args()
    try:
        profile,components=original.inputs()
        reference=audit_reference(args.reference.resolve(),args.xip_reference.resolve(),args.gpio27_reference.resolve(),
            args.iom6_reference.resolve(),args.gpio117_reference.resolve(),args.header_reference.resolve(),
            args.payload_reference.resolve(),profile,components)
        audit_lane=partial(audit,reference=reference)
        if args.audit:
            stock=audit_lane((args.output.resolve()/'stock24').resolve(),profile,components,'stock24')
            candidate=audit_lane(args.output.resolve()/'faceclaw38',profile,components,'faceclaw38')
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


if __name__=='__main__':
    sys.exit(main())
