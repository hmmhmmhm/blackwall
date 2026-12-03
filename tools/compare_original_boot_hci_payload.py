"""Trace the original Faceclaw payload-ready read with the existing peer."""

import argparse
from functools import partial
import hashlib
from pathlib import Path
import struct
import subprocess
import sys

import compare_original_boot_hci_header as header

gpio = header.gpio
original = header.original
boot = header.boot
SOURCE = Path(__file__).with_name('renode-original-boot-hci-payload.cs')
PAYLOAD = 0x54a388
ADDRESS = 0x40010410
PINS = {'stock24': 0x501a30, 'faceclaw38': PAYLOAD}
WINDOW = '1589ebee6cd5c91c9dc34250d21b63b430999eb810c2a74d86ca2d2f6b2915b7'
RX_SHA = 'f8b133f6d8c4ba8864794af79e317180b6695c65f77ec96da14e8401d0150afe'
NAME = 'hci-payload.json'
RECORD = 'BLACKWALL_BOOT_HCI_PAYLOAD '


def check_windows(main, lane, pin):
    header.check_windows(main,lane,pin)
    offset=PINS[lane]-pin['address']
    if hashlib.sha256(main[offset:offset+16]).hexdigest()!=WINDOW:
        raise ValueError('Original HCI payload instruction window differs from its pin')


def derive(profile,components,lane):
    files=header.derive(profile,components,lane)
    if lane=='stock24':
        return files
    board=files['board.repl'].decode()
    block='    payloadPc: 0x501a30\n    idlePc: 0x501ab0\n'
    files['board.repl']=gpio.replace_once(board,block,block.replace('0x501a30','0x54a388')).encode()
    source=files['strict.cs'].decode()
    check='if(GpioConfig.Values.TryGetValue(0x400101d4,out cfg) && Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source=gpio.replace_once(source,check,'''if(GpioConfig.Values.TryGetValue(0x400101d4,out cfg))
                {
                    if(HciPayloadComparison!=null && HciPayloadComparison.IsPayloadSite)
                    {
                        if(HciPayloadComparison.TryRead(address,cfg,out var payloadValue))return payloadValue;
                    }
                    else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;
                }''')
    member='        public IBlackwallEm9305Reset Em9305Reset { get; }'
    source=gpio.replace_once(source,member,member+'\n        public BlackwallOriginalBootHciPayload HciPayloadComparison { get; set; }')
    files['strict.cs']=source.encode()+b'\n'+SOURCE.read_bytes()
    runtime=files['run.py'].decode()
    start='start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup='''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciPayload
def payload_lineage():
 points=dict((str(point.Label),int(point.Hits)) for point in observer.Points)
 return role_lineage() and role_input.Reads==5 and m['sysbus.xip_guard'].FontHeaderReads==2 and points['gpio117-exit-high-wait']==1 and header_observer.ReadHits==header_observer.ReturnHits==1 and m['sysbus.iom6'].RetentionSnapshotReads==1
payload_model=BlackwallOriginalBootHciPayload(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],Func[bool](payload_lineage))
m['sysbus.guard'].HciPayloadComparison=payload_model
observer.AddPoint('hci-payload-check',0x54a388)
observer.AddPoint('hci-payload-return',0x54a38c)
'''
    runtime=gpio.replace_once(runtime,start,setup+start)
    output="Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime=gpio.replace_once(runtime,output,output+f"""
def payload_fields(fields):
 if fields is None:return None
 values={{}}
 for item in fields:
  key=str(item.Key)
  if key in ('peer','reset_phase','tx'):values[key]=str(item.Value)
  elif key in ('released','cs_known','cs_high','spi_quiescent'):values[key]=bool(item.Value)
  else:values[key]=int(item.Value)
 return values
payload_peer=m['sysbus.guard'].Em9305Reset.HciPeer
payload_result=dict(before=payload_fields(payload_model.Before),after=payload_fields(payload_model.After),retention_reads=int(m['sysbus.iom6'].RetentionSnapshotReads),final_peer=dict(state=str(payload_peer.State),headers=int(payload_peer.Headers),payloads=int(payload_peer.Payloads),payload_bytes=int(payload_peer.PayloadBytes),frames=int(payload_peer.Frames),aborts=int(payload_peer.Aborts)))
File.WriteAllText('/work-output/{NAME}',json.dumps(payload_result))
Console.WriteLine({RECORD!r}+json.dumps(payload_result))
""")
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_payload(record,native,report,*,later_header=False,later_payload=False):
    before,after=record['before'],record['after']
    events=[event for event in native['events'] if event['label'].startswith('hci-payload-')]
    expected=[('hci-payload-check',PAYLOAD)]
    if after is not None:
        expected.append(('hci-payload-return',PAYLOAD+4))
    if later_header:
        expected.append(('hci-payload-check',PAYLOAD))
    if later_payload:
        expected.append(('hci-payload-return',PAYLOAD+4))
    if [(event['label'],event['pc']) for event in events]!=expected:
        raise ValueError('Unexpected original HCI payload read observations')
    if before is None or after is None:
        if before is not None or after is not None or report['stop_pc']!=PAYLOAD or report['outcome']!='modeled-boundary':
            raise ValueError('Missing payload sample without the original modeled boundary')
        return False
    earlier=[event['sequence'] for event in native['events'] if event['label']=='hci-header-accepted-read']
    if len(earlier)!=1+int(later_header) or not earlier[0]<events[0]['sequence']<events[1]['sequence']:
        raise ValueError('Original payload read lacks ordered header lineage')
    hci_header=report['hci_header']
    if hci_header['after'] is None or before['samples']!=hci_header['after']['samples']:
        raise ValueError('Original payload read lacks its prior header sample')
    rows=hci_header['chip_select']
    prior=[row for row in rows if row[2]<=before['instructions']]
    if not prior or prior[-1][3]!=0 or prior[-1][0]>before['ticks']:
        raise ValueError('No committed LOW chip select before payload read')
    expected_state=dict(r8=ADDRESS,sp=0x20048918,lr=0x57b35b,r9=4,vtor=0x438000,
        released=True,peer='PayloadReady',cs_known=True,cs_high=False,ready=1,headers=1,position=2,
        payloads=0,payload_bytes=0,frames=0,aborts=0,tx='8100',header=0x04c0,
        spi_word=0x04c0,spi_completed=1,spi_bytes=2,spi_quiescent=True)
    if any(not boot.same(snapshot[key],value) for snapshot in (before,after)
           for key,value in expected_state.items()):
        raise ValueError('Original payload snapshot violates the exact model state gate')
    if (before['pc']!=PAYLOAD or after['pc']!=PAYLOAD+4 or after['r0']!=0x200000
            or after['samples']!=before['samples']+1 or after['last_read_pc']!=PAYLOAD
            or after['reset_phase']!='hci-PayloadReady' or not before['instructions']<after['instructions']<=native['instructions']
            or not before['ticks']<=after['ticks']<=native['virtual_ticks']):
        raise ValueError('Original payload GPIO result or one-read budget differs')
    return True


def verify_received_payload(record,native,report,ram):
    final=record['final_peer']
    if not final['payloads']:
        return False
    if final!=dict(state='Consumed',headers=1,payloads=1,payload_bytes=4,frames=1,aborts=0):
        raise ValueError('Unexpected completion of the virtual HCI event')
    if (report['outcome']!='modeled-boundary' or report['stop_pc']!=0x54a408
            or [(g['name'],g['address'],g['width'],g['operation']) for g in report['boundary']]
            !=[('guard',ADDRESS,4,'read')]):
        raise ValueError('Original HCI RX lacks its distinct idle-read boundary')
    sp=native['registers'][13]
    if sp!=0x20048918 or len(ram)!=0x380000:
        raise ValueError('Invalid same-run original RX stack export')
    position=sp-0x20000000
    size=struct.unpack_from('<I',ram,position+0x20)[0]
    destination=struct.unpack_from('<I',ram,position+0x2c)[0]
    offset=destination-0x20000000
    rows=report['hci_header']['chip_select']
    after=record['after']
    if (size!=4 or ram[position+0x24]!=1 or not 0<=offset<=len(ram)-size
            or hashlib.sha256(ram[offset:offset+size]).hexdigest()!=RX_SHA
            or not rows or rows[-1][3]!=1 or rows[-1][2]<=after['instructions']):
        raise ValueError('Original RX descriptor, payload bytes, or subsequent CS release differ')
    return True


def audit(folder,profile,components,lane,*,reference,derive_lane=derive,extra_samples=0,verify_received=verify_received_payload,later_retention=0,later_header=False,later_payload=False):
    exports=folder/'exports'
    result=None
    if lane=='faceclaw38':
        result=boot.read_json(exports/NAME)
        if not boot.same(result,boot.logged_json((folder/'renode.log').read_text(),RECORD)):
            raise ValueError('HCI payload evidence differs from its native log')
        if result['retention_reads']!=1+later_retention:
            raise ValueError('Unexpected later IOM6 retention count')
    report=header.audit(folder,profile,components,lane,reference=reference,derive_lane=derive_lane,
                        extra_samples=extra_samples+int(result is not None and result['after'] is not None),
                        later_retention=later_retention,later_header=later_header)
    for prefix in ('initial-',''):
        check_windows((exports/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    if result is not None:
        native=boot.read_json(exports/'boot-reset.json')
        result['payload_ready_observed']=verify_payload(result,native,report,later_header=later_header,later_payload=later_payload)
        result['payload_received']=verify_received(result,native,report,(exports/'main-state-sram.bin').read_bytes())
        report['hci_payload']=result
    return report


def audit_reference(matched,prior_xip,prior_gpio27,prior_iom,prior_reset,prior_header,profile,components):
    reference=header.audit_reference(matched,prior_xip,prior_gpio27,prior_iom,prior_reset,profile,components)
    stock=header.audit((prior_header/'stock24').resolve(),profile,components,'stock24',reference=reference)
    folder=prior_header/'faceclaw38'
    candidate=header.audit(folder,profile,components,'faceclaw38',reference=reference)
    original.check_pair(stock,candidate)
    raw=boot.read_json(folder/'exports/boot-reset.json')
    offset=0x20048918-0x20000000
    if (stock['outcome']!='first-frame' or candidate['outcome']!='modeled-boundary' or candidate['stop_pc']!=PAYLOAD
            or candidate['hci_header']['disposition']!='peer-readiness-sampled' or raw['registers'][8]!=ADDRESS
            or (folder/'exports/stopped-stack.bin').read_bytes()[:4]!=b'\xc0\x04\0\0'
            or (folder/'exports/main-state-sram.bin').read_bytes()[offset:offset+4]!=b'\xc0\x04\0\0'
            or [(g['name'],g['address'],g['width'],g['operation']) for g in candidate['boundary']]
            !=[('guard',ADDRESS,4,'read')]):
        raise ValueError('Reference lacks the original Faceclaw payload-ready stop and header stack evidence')
    return stock


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for stage in ('reference','xip-reference','gpio27-reference','iom6-reference','gpio117-reference','header-reference','output'):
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
            args.iom6_reference.resolve(),args.gpio117_reference.resolve(),args.header_reference.resolve(),profile,components)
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
