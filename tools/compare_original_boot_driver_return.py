"""Observe the original EM9305 driver return and caller's force-DFU decision."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_hci_version_reply as version

boot,gpio,original,previous=version.boot,version.gpio,version.original,version.previous
SOURCE=Path(__file__).with_name('renode-original-boot-driver-return.cs')
NAME='driver-return.json'
RECORD='BLACKWALL_BOOT_DRIVER_RETURN '
END=0x4c9706
WINDOWS=(
    (0x549f08,14,'5e3b6552e2ea6d0b53ddbff944517d1b6f3208194f32a92ceabc43536466a535'),
    (0x54ae24,8,'96f3044d5c15a2b2b4c10f7f3e95cc2e24e4dfe8c0cbb360bff6657f1c07f8d6'),
    (0x54b2bc,4,'48cce69eea5a410ffdc6fd9d41bfaa95fa38f343adeca657b2dcf5edec91e537'),
    (0x4c96a4,102,'af73481f9077956d912dff411ad9fa100dbddd1b2a83bdeb97ee1d3baf14829e'),
    (0x549f1e,56,'dcb2dde55bd73b3e62fca41fd193f80dd570509f2f761a31217dca076007b7e1'),
)
FIELDS=('pc','instructions','ticks','vtor','sp','lr','r0','r1','r4','caller',
        'ready_byte','reset_status','version','force_dfu','retention','halted')


def check_windows(main,lane,pin):
    version.check_windows(main,lane,pin)
    if lane=='faceclaw38':
        for pc,length,digest in WINDOWS:
            start=pc-pin['address']
            if hashlib.sha256(main[start:start+length]).hexdigest()!=digest:
                raise ValueError(f'Driver return Thumb/literal window differs at {pc:#x}')


def derive(profile,components,lane):
    files=version.derive(profile,components,lane)
    if lane=='stock24':
        return files
    old='                    cpu.IsHalted=true;\n'
    source=gpio.replace_once(files['strict.cs'].decode(),old+'                }\n            });\n        }',
        '                }\n            });\n        }')
    files['strict.cs']=source.encode()+b'\n'+SOURCE.read_bytes()
    anchor='start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    runtime=gpio.replace_once(files['run.py'].decode(),anchor,
        "from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootDriverReturn\n"
        "driver_return=BlackwallOriginalBootDriverReturn(m,cpu,m['sysbus.iom6'])\n"+anchor)
    wire='try:\n from System import Func,Array,Byte'
    host_seconds=profile['budgets']['initial_host_seconds']
    stop_reason=("driver_initial_stop_reason=('strict-stop' if initial_result['aborted'] "
                 "else 'halted' if initial_result['halted'] else 'virtual-limit' if initial_result['fired'] "
                 f"else 'host-limit' if initial_wall.Elapsed.TotalSeconds>={host_seconds} else 'machine-paused')\n")
    runtime=gpio.replace_once(runtime,wire,stop_reason+
        "try:\n raise Exception('driver observation ends before wire activation')\n"
        ' from System import Func,Array,Byte')
    output=f'Console.WriteLine({version.RECORD!r}+json.dumps(version_reply_result))'
    runtime=gpio.replace_once(runtime,output,output+f'''
driver_result=dict(rows=[[int(value) for value in row] for row in driver_return.Rows],dropped=int(driver_return.Dropped),stop_reason=str(driver_initial_stop_reason))
File.WriteAllText('/work-output/{NAME}',json.dumps(driver_result))
Console.WriteLine({RECORD!r}+json.dumps(driver_result))
''')
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def prepare(root,profile,components,original_boot,main):
    lane='faceclaw38'
    check_windows(main,lane,original.main_pin(profile,lane))
    return gpio.prepare(root,lane,profile,components,original_boot,main,derive=derive)


def verify_observations(result,native):
    points=verify_trace(result,native)
    if points and points[-1]['pc']==END:
        if (native['pc']!=END or native['instructions']!=points[-1]['instructions']
                or native['halted'] is not True or native['cfsr'] or native['hfsr']):
            raise ValueError('Caller decision lacks an exact clean terminal halt')
    return points


def verify_trace(result,native):
    if result['dropped'] or native['events_dropped']:
        raise ValueError('Driver observations dropped')
    points=[dict(zip(FIELDS,row,strict=True)) for row in result['rows']]
    if not points:
        return []
    pcs=[row['pc'] for row in points]
    required=[0x549f08,0x54ae28,0x54ae2a,0x549f0e,0x4c96a8,0x4c96ae,
              0x4c96be,0x4c96c2,0x4c96ce,0x4c96f2,END]
    optional={0x4c96dc,0x4c96ea,0x4c9704}
    seen=[pc for pc in pcs if pc not in optional]
    if (len(set(pcs))!=len(pcs) or seen!=required[:len(seen)]
            or any(a['instructions']>=b['instructions'] or a['ticks']>b['ticks'] for a,b in zip(points,points[1:]))
            or any(row['vtor']!=0x438000 or row['halted'] or row['instructions']>native['instructions']
                   or row['ticks']>native['virtual_ticks'] for row in points)):
        raise ValueError('Driver observations are missing, duplicated, reordered, or lack CPU lineage')
    rows={row['pc']:row for row in points}
    checkpoint=points[0]
    if (checkpoint['sp']!=0x200489b8 or checkpoint['caller']!=0x4c96a9
            or checkpoint['version']!=0x01020304 or checkpoint['retention']!=6):
        raise ValueError('Invalid original driver caller or version checkpoint')
    for pc,row in rows.items():
        expected_sp=0x200489f0 if 0x4c96a8<=pc<=END else checkpoint['sp']
        if row['sp']!=expected_sp:
            raise ValueError('Original driver or caller stack changed')
    if (0x54ae28 in rows and (rows[0x54ae28]['r0']!=0 or rows[0x54ae28]['r1']!=0x2007839f
                            or rows[0x54ae28]['lr']!=0x549f0f)
            or 0x54ae2a in rows and (rows[0x54ae2a]['ready_byte']!=0
                                    or rows[0x54ae2a]['instructions']!=rows[0x54ae28]['instructions']+1)
            or 0x4c96a8 in rows and (rows[0x4c96a8]['r0']!=0 or rows[0x4c96a8]['sp']!=checkpoint['sp']+0x38)
            or 0x4c96be in rows and rows[0x4c96be]['r0']!=100):
        raise ValueError('Original store, driver return, or delay argument differs')
    for pc in (0x4c96ae,0x4c96f2):
        if pc in rows and rows[pc]['r0']!=int(rows[pc]['reset_status']==0x0301ff04):
            raise ValueError('Original reset-status return disagrees with the sampled word')
    if END in rows:
        dfu=rows[0x4c96f2]['r0']
        if (bool(dfu)!=(0x4c9704 in rows)
                or dfu and (rows[0x4c9704]['r0']!=1 or rows[0x4c9704]['r1']!=0x20078462
                            or rows[END]['force_dfu']!=1)
                or not dfu and rows[END]['force_dfu']!=checkpoint['force_dfu']
                or any(not (rows[0x4c96ce]['instructions']<rows[pc]['instructions']<rows[0x4c96f2]['instructions'])
                       for pc in (0x4c96dc,0x4c96ea) if pc in rows)
                or all(pc in rows for pc in (0x4c96dc,0x4c96ea))):
            raise ValueError('Original force-DFU control flow differs from the observed status')
    return points


def verify_terminal_memory(terminal,native,ram):
    words=(('ready_byte',0x7839f,1),('reset_status',0x774b0,4),
           ('version',0x774ac,4),('force_dfu',0x78462,1))
    registers=(('r0',0),('r1',1),('r4',4),('sp',13),('lr',14),('pc',15))
    if (len(ram)!=0x380000
            or any(int.from_bytes(ram[offset:offset+size],'little')!=terminal[key] for key,offset,size in words)
            or any(native['registers'][index]!=terminal[key] for key,index in registers)
            or native['vtor']!=terminal['vtor']):
        raise ValueError('Driver terminal witness differs from raw stopped SRAM or CPU registers')


def audit(folder,profile,components):
    output=folder/'exports'
    for prefix in ('initial-',''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),'faceclaw38',original.main_pin(profile,'faceclaw38'))
    report=gpio.audit(folder,profile,components,'faceclaw38',derive=derive)
    trace,native,observation,points,ram,transaction_result=audit_trace(folder,report,verify_observations)
    if trace is not None:
        return trace
    completed=points[-1]['pc']==END
    if completed:
        if report['outcome']!='unknown-stop' or observation['stop_reason']!='halted':
            raise ValueError('Competing boundary at the proposed driver endpoint')
        verify_terminal_memory(points[-1],native,ram)
        report['outcome']='driver-return-complete'
    elif report['outcome'] not in ('modeled-boundary','cpu-fault','watchdog-boundary'):
        raise ValueError('First stop after version checkpoint is ambiguous')
    return dict(report,hci_version_reply=transaction_result,
                driver_return=dict(completed=completed,checkpoints=points))


def audit_trace(folder,report,verify):
    output=folder/'exports'
    read=previous.confirm.read_logged
    native=boot.read_json(output/'boot-reset.json')
    observation=read(folder,NAME,RECORD)
    points=verify(observation,native)
    wire=read(folder,'wire-activation.json','BLACKWALL_BOOT_WIRE ')
    if (wire['requests'] or wire['replies'] or wire['stages'] or 'touch' in wire
            or wire['error']!='driver observation ends before wire activation'):
        raise ValueError('Unexpected external input during the driver observation')
    if report['outcome']=='unknown-stop' and observation['stop_reason'] in ('host-limit','virtual-limit'):
        report['outcome']='watchdog-boundary'
        report['watchdog']=observation['stop_reason']
    if not points:
        if report['outcome'] in ('modeled-boundary','cpu-fault','watchdog-boundary'):
            return dict(report,driver_return=dict(completed=False,checkpoints=[])),native,observation,points,None,None
        raise ValueError('Driver checkpoint not observed and first stop is ambiguous')
    checkpoint=points[0]
    transaction=read(folder,version.NAME,version.RECORD)
    witnessed=transaction['terminal']
    if any(witnessed[key]!=checkpoint[key] for key in ('pc','ticks','instructions','sp','vtor','version')):
        raise ValueError('Saved version transaction and driver checkpoint disagree')
    header=read(folder,previous.idle.payload.header.NAME,previous.idle.payload.header.RECORD)
    uart=read(folder,'retry-diagnostic.json','BLACKWALL_BOOT_DIAGNOSTIC ')
    response=(output/'hci-version-reply-rx.bin').read_bytes()
    transaction_result=version.verify_transaction(transaction,header['chip_select'],checkpoint['version'],
                                                 response,uart,bytes.fromhex('04030201'))
    version.verify_native_branches(native)
    ram=(output/'main-state-sram.bin').read_bytes()
    first_idle=read(folder,previous.reply_idle.NAME,previous.reply_idle.RECORD)
    peer=read(folder,previous.idle.payload.NAME,previous.idle.payload.RECORD)
    iom=previous.idle.payload.header.reset.iom
    prefix=version.verify_retention(native,peer,read(folder,iom.NAME,iom.RECORD),first_idle,ram)
    before=read(folder,previous.NAME,previous.RECORD)
    preceding=read(folder,previous.version.NAME,previous.version.RECORD)
    if not previous.verify_sample(before,preceding,prefix,header,ram,final_stack_retained=False):
        raise ValueError('Missing original version confirmation before driver return')
    return None,native,observation,points,ram,transaction_result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',required=True,type=Path,help='Retained version reply capture')
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    profile,components=original.inputs()
    stock=(args.reference/'stock24').resolve()
    baseline=boot.read_json(args.reference/'independent-audit.json')['lanes'][0]
    stock_report=previous.audit(stock,profile,components,'stock24',reference=baseline)
    retained=args.reference/'faceclaw38'
    prior=version.audit(retained,profile,components,'faceclaw38')
    original.check_pair(stock_report,prior)
    if stock_report['outcome']!='first-frame' or prior['outcome']!='version-reply-complete':
        raise ValueError('Retained stock frame or original version reply did not pass')
    if not args.audit:
        image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',profile['image_id']],
                                      text=True,timeout=15).strip()
        if image!=profile['image_id']:
            raise ValueError('Renode image differs from the canonical pin')
        args.output.mkdir(mode=0o700)
        (args.output/'stock24').symlink_to(stock,target_is_directory=True)
        command=prepare(args.output,profile,components,
                        original.read_pinned(retained/'input-boot.bin',profile['assets']['boot']),
                        original.read_pinned(retained/'reference/main.bin',original.main_pin(profile,'faceclaw38')))
        original.execute(command,args.output/'faceclaw38','renode',
                         timeout=profile['budgets']['docker_seconds'],stream=False)
    candidate=audit(args.output/'faceclaw38',profile,components)
    original.check_pair(stock_report,candidate)
    if not args.audit:
        boot.write_json(args.output/'independent-audit.json',dict(lanes=[stock_report,candidate]))
    print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
    return 0 if candidate['outcome']=='driver-return-complete' else 1


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
