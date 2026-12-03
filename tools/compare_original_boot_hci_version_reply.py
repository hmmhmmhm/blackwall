"""Bound the second original-boot HCI command at its version reply and log."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_hci_version_write_confirm as previous

boot, gpio, original = previous.boot, previous.gpio, previous.original
SOURCE = Path(__file__).with_name('renode-original-boot-hci-version-reply.cs')
NAME = 'hci-version-reply.json'
RECORD = 'BLACKWALL_BOOT_HCI_VERSION_REPLY '
TERMINAL = 0x549f08
POINTS = (0x54a6a0, 0x54a264, 0x54a388, 0x54a408)
AFTER = (0x54a6a2, 0x54a268, 0x54a38c, 0x54a40c)
EDGE_LEVELS = (1,0,1,0,0,1,0,1,0,0,1,0,1)
WINDOWS = (
    (0x549ed0,60,'2876679f6d1e8c496be233b904a205b261fdc2e7ae5e9cf85be61cd7f1c991c6'),
    (0x54a264,12,'615d139831934b0b29845e9ff226b486a23ddc59c9bf2322960d1e0cf30b4828'),
    (0x54a388,104,'8455139f9b9c78251c68b13c8ba5d14d640f18eb164ff23eea13a5b03087c7a8'),
    (0x54a408,24,'255aa34edb21d93ce11b87e975bdd5b11ad6baf249804f85c187ebd5a18a2052'),
    (0x54ab04,64,'da27a8f505d1585a03019ef2ac004d0487c2c04d0b7a1b063dc4ff78efe073ae'),
)


def check_windows(main,lane,pin):
    previous.check_windows(main,lane,pin)
    if lane=='faceclaw38':
        for pc,length,digest in WINDOWS:
            start=pc-pin['address']
            if hashlib.sha256(main[start:start+length]).hexdigest()!=digest:
                raise ValueError(f'Original version reply Thumb instructions differ at {pc:#x}')


def derive(profile,components,lane):
    files=previous.derive(profile,components,lane)
    if lane=='stock24':
        return files
    source=files['strict.cs'].decode()
    for anchor in (
        'if(HciReplyReadyComparison.TryRead(address,cfg,out var replyValue))return replyValue;',
        'if(HciReplyPayloadComparison!=null && HciReplyPayloadComparison.TryRead(address,cfg,out var replyPayloadValue))return replyPayloadValue;',
        'if(HciReplyIdleComparison!=null && HciReplyIdleComparison.TryRead(address,cfg,out var replyIdleValue))return replyIdleValue;',
    ):
        source=gpio.replace_once(source,anchor,anchor+
            '\n                        if(HciVersionReplyComparison!=null && HciVersionReplyComparison.TryRead(address,cfg,out var versionReplyValue))return versionReplyValue;')
    anchor='else if(Em9305Reset.TryRead(address,cfg,out var readyValue))return readyValue;'
    source=gpio.replace_once(source,anchor,'''else if(HciVersionReplyComparison!=null && HciVersionReplyComparison.OwnsHeaderSite)
                    {
                        if(HciVersionReplyComparison.TryRead(address,cfg,out var versionHeaderValue))return versionHeaderValue;
                    }
                    '''+anchor)
    anchor='        public BlackwallOriginalBootHciVersionWriteReady HciVersionWriteConfirmComparison { get; set; }'
    source=gpio.replace_once(source,anchor,anchor+
        '\n        public BlackwallOriginalBootHciVersionReply HciVersionReplyComparison { get; set; }')
    files['strict.cs']=source.encode()+b'\n'+SOURCE.read_bytes()
    runtime=files['run.py'].decode()
    anchor='start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    setup=f'''from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootHciVersionReply
def version_reply_lineage(stage):
 edges=[[int(value) for value in row] for row in header_observer.ChipSelect]
 expected={list(EDGE_LEVELS)!r}[:[11,11,12,13][int(stage)]]
 return len(edges)==len(expected) and [row[3] for row in edges]==expected and all(row[1]==(0x48a81c if row[3] else 0x48a804) for row in edges) and all(a[0]<=b[0] and a[2]<b[2] for a,b in zip(edges,edges[1:]))
version_reply_model=BlackwallOriginalBootHciVersionReply(m,cpu,m['sysbus.guard'],m['sysbus.iom6'],version_confirm_model,Func[int,bool](version_reply_lineage),{previous.version.COMMAND_SHA!r})
m['sysbus.guard'].HciVersionReplyComparison=version_reply_model
'''
    runtime=gpio.replace_once(runtime,anchor,setup+anchor)
    anchor=f'Console.WriteLine({previous.RECORD!r}+json.dumps(version_confirm_result))'
    runtime=gpio.replace_once(runtime,anchor,anchor+f'''
version_reply_result=dict((str(row.Key),dict((str(item.Key),str(item.Value) if str(item.Key) in ('peer','reply_sha256') else bool(item.Value) if str(item.Key) in ('cs_known','cs_high') else int(item.Value)) for item in row.Value)) for row in version_reply_model.Evidence)
if version_reply_model.ReplyBytes is not None:
 File.WriteAllBytes('/work-output/hci-version-reply-rx.bin',version_reply_model.ReplyBytes)
File.WriteAllText('/work-output/{NAME}',json.dumps(version_reply_result))
Console.WriteLine({RECORD!r}+json.dumps(version_reply_result))
''')
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,lane,profile,components,original_boot,main):
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_evidence(record,native,edges,ram,response,uart,configured):
    if 'terminal' not in record:
        raise ValueError('Missing exact version reply read/delivery/copy/terminal witnesses')
    if (native['pc']!=TERMINAL or native['vtor']!=0x438000 or native['events_dropped']
            or native['halted'] is not True or native['cfsr'] or native['hfsr']
            or native['instructions']!=record['terminal']['instructions']
            or native['virtual_ticks']<record['terminal']['ticks']):
        raise ValueError('Version reply did not end at the original log boundary')
    return verify_transaction(record,edges,int.from_bytes(ram[0x774ac:0x774b0],'little'),
                              response,uart,configured)


def verify_transaction(record,edges,version_at_boundary,response,uart,configured):
    keys={f'{prefix}{step}' for step in range(1,5) for prefix in ('before','after')}
    if set(record)!=keys|{'received','copied','log_call','terminal'}:
        raise ValueError('Missing exact version reply read/delivery/copy/terminal witnesses')
    if (tuple(row[3] for row in edges)!=EDGE_LEVELS
            or any(row[1]!=(0x48a81c if row[3] else 0x48a804) for row in edges)
            or any(a[0]>b[0] or a[2]>=b[2] for a,b in zip(edges,edges[1:]))):
        raise ValueError('Original chip select commits differ')
    phases=('ReplyQueued','ReplyQueued','ReplyPayloadReady','Consumed')
    trace=[]
    for step,(pc,after_pc,phase) in enumerate(zip(POINTS,AFTER,phases),1):
        before,after=(record[f'{prefix}{step}'] for prefix in ('before','after'))
        if (before['pc']!=pc or after['pc']!=after_pc or after['r0']!=(0 if step==4 else 1<<21)
                or after['instructions']!=before['instructions']+1 or after['samples']!=before['samples']+1
                or after['last_read_pc']!=pc or after['ticks']<before['ticks']
                or before['peer']!=phase or after['peer']!=phase or not before['cs_known']
                or before['cs_high']!=(step!=3) or before['ready']!=(0 if step==4 else 1)
                or before['vtor']!=0x438000 or after['vtor']!=0x438000):
            raise ValueError(f'Invalid version GPIO sample {step}')
        if trace and (trace[-1]['instructions']>=before['instructions'] or trace[-1]['samples']!=before['samples']):
            raise ValueError('Version GPIO sample sequence differs')
        trace.append(after)
    received,copied,terminal=(record[key] for key in ('received','copied','terminal'))
    log_call=record['log_call']
    version=int.from_bytes(configured,'little')
    if (len(response)!=11 or received['pc']!=0x54a3ee or received['peer']!='AwaitReplyRelease'
            or received['r0']!=0 or received['length']!=11 or received['direction']!=1
            or received['rx_buffer']!=0x20048790 or received['reply_sha256']!=hashlib.sha256(response).hexdigest()
            or response[:7]!=bytes.fromhex('040e080101fd00') or response[7:11]!=configured
            or received['spi_completed']!=record['before3']['spi_completed']+1
            or received['spi_bytes']!=record['before3']['spi_bytes']+11
            or record['before3']['spi_completed']!=record['before2']['spi_completed']+1
            or record['before3']['spi_bytes']!=record['before2']['spi_bytes']+2
            or copied['pc']!=0x549edc or copied['r0']!=0 or copied['version']!=version
            or log_call['pc']!=0x549f04 or log_call['version']!=version
            or terminal['pc']!=TERMINAL or terminal['version']!=version
            or version_at_boundary!=version
            or not any(b'BLE FW Ver: 1.2.3.4' in bytes(row['tx']) for row in uart['uarts'])
            or not edges[10][2]<record['before1']['instructions']<record['before2']['instructions']
                   <edges[11][2]<record['before3']['instructions']<received['instructions']
                   <edges[12][2]<record['before4']['instructions']<copied['instructions']<log_call['instructions']<terminal['instructions']
            or record['before3']['header']!=0x0bc0 or record['before3']['spi_word']!=0x0bc0
            or (terminal['headers'],terminal['payloads'],terminal['frames'],terminal['payload_bytes'],
                terminal['commands'],terminal['replies'],terminal['aborts'])!=(5,5,5,30,2,2,0)):
        raise ValueError('Version response, original copy/log, or final counters differ')
    return dict(reply_sha256=received['reply_sha256'],version_word=version)


def verify_native_branches(native):
    events=native['events']
    starts=[e['sequence'] for e in events if e['label']=='hci-reply-ready-check']
    if len(starts)!=2:
        raise ValueError('Missing distinct original second reply branch')
    expected=(
        ('hci-reply-ready-check',0x54a6a0,0x40010410),
        ('hci-reply-ready-return',0x54a6a2,1<<21),
        ('hci-reply-ready-branch',0x54a6a8,1),
        ('hci-reply-ready-high',0x54a6b4,1),
        ('hci-header-check',0x54a264,0),
        ('hci-header-accepted-read',0x54a268,1<<21),
        ('hci-payload-check',0x54a388,11),
        ('hci-payload-return',0x54a38c,1<<21),
        ('hci-reply-payload-branch',0x54a392,1),
        ('hci-reply-payload-high',0x54a394,1),
        ('hci-reply-payload-received',0x54a3ee,0),
        ('hci-idle-check',0x54a408,0),
        ('hci-idle-return',0x54a40c,0),
        ('hci-idle-branch-low',0x54a4d0,0),
    )
    observed=[e for e in events if e['sequence']>=starts[1] and e['label'].startswith('hci-')]
    if (tuple((e['label'],e['pc'],e['r0']) for e in observed)!=expected
            or any(a['sequence']+1!=b['sequence'] for a,b in zip(observed,observed[1:]))):
        raise ValueError('Original second reply branches differ from the captured instructions')


def verify_retention(native,peer,retention,first_idle,ram):
    events=native['events']
    calls=[e for e in events if e['label'].startswith('iom6-retention-')]
    reply_checks=[e for e in events if e['label']=='hci-reply-ready-check']
    lows=[e['sequence'] for e in events if e['label']=='hci-idle-branch-low']
    saved=previous.idle.IOM_HANDLE+0x884-0x20000000
    if (len(reply_checks)!=2 or len(lows)!=3 or len(calls)!=12
            or any(a['sequence']>=b['sequence'] for a,b in zip(calls,calls[1:]))
            or [(e['label'],e['pc']) for e in calls]!=list(previous.idle.IOM_POINTS)*6
            or [e['r0'] for e in calls]!=[previous.idle.IOM_HANDLE,0]*6
            or not calls[9]['sequence']<reply_checks[1]['sequence']<lows[-1]<calls[10]['sequence']
            or any(retention[key]!=6 for key in ('read_hits','store_hits','reads'))
            or peer['retention_reads']!=6 or retention['global_input']!=-1
            or retention['per_disable'] is not True or retention['budget']!=1
            or ram[saved:saved+4]!=bytes.fromhex('408c0000')):
        raise ValueError('Original six IOM6 retention epochs lack source-consistent evidence')
    prefix=dict(native,events=[e for e in events if e['sequence']<=reply_checks[1]['sequence']])
    # The exact first five call/return pairs are audited in their prefix. The native final counters
    # above independently include one more accepted read and store after idle, under the same policy.
    previous.verify_fifth_retention(first_idle,prefix,peer,subsequent_retained_reads=1)
    return prefix


def audit(folder,profile,components,lane):
    for prefix in ('initial-',''):
        check_windows((folder/'exports'/f'{prefix}guest-main.bin').read_bytes(),lane,original.main_pin(profile,lane))
    report=gpio.audit(folder,profile,components,lane,derive=derive)
    if lane=='stock24':
        return report
    read=previous.confirm.read_logged
    output=folder/'exports'
    record=read(folder,NAME,RECORD)
    native=boot.read_json(output/'boot-reset.json')
    if report['outcome']=='modeled-boundary' and 'terminal' not in record:
        report['hci_version_reply']=dict(completed=False,witnesses=sorted(record))
        return report
    if report['outcome']!='unknown-stop' or report['stop_pc']!=TERMINAL:
        raise ValueError('Competing original boot stop')
    header=read(folder,previous.idle.payload.header.NAME,previous.idle.payload.header.RECORD)
    uart=read(folder,'retry-diagnostic.json','BLACKWALL_BOOT_DIAGNOSTIC ')
    ram=(output/'main-state-sram.bin').read_bytes()
    first_idle=read(folder,previous.reply_idle.NAME,previous.reply_idle.RECORD)
    retention=read(folder,previous.idle.payload.NAME,previous.idle.payload.RECORD)
    iom=previous.idle.payload.header.reset.iom
    raw_retention=read(folder,iom.NAME,iom.RECORD)
    verify_native_branches(native)
    prefix=verify_retention(native,retention,raw_retention,first_idle,ram)
    before=read(folder,previous.NAME,previous.RECORD)
    preceding=read(folder,previous.version.NAME,previous.version.RECORD)
    if not previous.verify_sample(before,preceding,prefix,header,ram,final_stack_retained=False):
        raise ValueError('Missing the original second write confirmation')
    report['hci_version_reply']=dict(completed=True,**verify_evidence(record,native,header['chip_select'],ram,(output/'hci-version-reply-rx.bin').read_bytes(),uart,bytes.fromhex('04030201')))
    report['iom6_retention']=dict(accepted=6,distinct_epochs_inferred=True,final_word=0x8c40)
    report['outcome']='version-reply-complete'
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',required=True,type=Path,help='Audited second version write-confirm capture')
    parser.add_argument('--receipt-reference',required=True,type=Path,help='Retained first command reply-payload capture')
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    profile,components=original.inputs()
    stock=(args.reference/'stock24').resolve()
    candidate=args.reference/'faceclaw38'
    baseline=previous.boot.read_json(args.reference/'independent-audit.json')['lanes'][0]
    stock_report=previous.audit(stock,profile,components,'stock24',reference=baseline)
    if stock_report['outcome']!='first-frame':
        raise ValueError('Original stock frame evidence is invalid')
    receipt=args.receipt_reference/'faceclaw38'
    old_receipt=previous.payload.audit(receipt,profile,components,'faceclaw38',reference=stock_report)
    if old_receipt['outcome']!='modeled-boundary' or old_receipt['stop_pc']!=previous.reply_idle.PC:
        raise ValueError('Retained first reply payload lacks its original read boundary')
    ram=(receipt/'exports/main-state-sram.bin').read_bytes()
    offset=previous.ready.COMMAND-0x20000000
    prior=previous.audit(candidate,profile,components,'faceclaw38',reference=stock_report,
                         retained_command=ram[offset:offset+9])
    original.check_pair(stock_report,prior)
    if prior['outcome']!='modeled-boundary' or prior['stop_pc']!=POINTS[0]:
        raise ValueError('Retained version command lacks its original reply-ready boundary')
    for pin in ('boot','main'):
        path=candidate/('input-boot.bin' if pin=='boot' else 'reference/main.bin')
        original.read_pinned(path,profile['assets']['boot'] if pin=='boot' else original.main_pin(profile,'faceclaw38'))
    if not args.audit:
        image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',profile['image_id']],
                                      text=True,timeout=15).strip()
        if image!=profile['image_id']:
            raise ValueError('Renode source image differs from the profile')
        args.output.mkdir(mode=0o700)
        (args.output/'stock24').symlink_to(stock,target_is_directory=True)
        command=prepare(args.output,'faceclaw38',profile,components,
            (candidate/'input-boot.bin').read_bytes(),(candidate/'reference/main.bin').read_bytes())
        original.execute(command,args.output/'faceclaw38','renode',timeout=profile['budgets']['docker_seconds'],stream=False)
    candidate_report=audit(args.output/'faceclaw38',profile,components,'faceclaw38')
    original.check_pair(stock_report,candidate_report)
    report=dict(lanes=[stock_report,candidate_report])
    if not args.audit:
        boot.write_json(args.output/'independent-audit.json',report)
    print(f"faceclaw38: {candidate_report['outcome']} at {candidate_report['stop_pc']:#x}")
    return 0 if candidate_report['outcome']=='version-reply-complete' else 1


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
