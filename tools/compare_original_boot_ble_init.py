"""Observe the encompassing original BLE initialization without new device inputs."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import compare_original_boot_driver_return as driver

boot,gpio,original=driver.boot,driver.gpio,driver.original
SOURCE=Path(__file__).with_name('renode-original-boot-ble-init.cs')
NAME='ble-init.json'
RECORD='BLACKWALL_BOOT_BLE_INIT '
START,UPDATE,END=0x4c9706,0x4c9732,0x4cc678
WINDOWS=(
    (0x4c9706,356,'65d2a7a96e058eb4829e4810e8bdf0ccba20d165d1eb086c5a4f2ed317df862c'),
    (0x54b3d8,20,'3e24a6bb562e8ef5a0e87b31659a593174c47c42e376c58a8b9cbccded09b6fe'),
    (0x54bd48,200,'671963bd5cc8db187f09c90884b158c2748a22e93d497612f3e025e4834adac8'),
    (0x54c0b8,38,'2687fdf8eb3e9fd3874845c17ff4cfc7bd89ff5419c223162975e2b29f971b5b'),
    (0x4c93b0,70,'2751a5ff0a02aafe73283b8e274c7f03860da0ced17a2b92e6dadf4423f7f21c'),
    (0x4cc672,10,'2147c21f3eb4008e14f676c82fff75195df79a588f9a1382251aee8fed6df0a8'),
)
FIELDS=('pc','instructions','ticks','vtor','sp','lr','r0','r1','r2','r4','caller',
        'file_version','file_handle','force_dfu','ring_read','ring_write','ring_count',
        'ring_capacity','ring_stride','ring_buffer','alternate_slot_word','callback_data','gpio_enable','halted')


def check_windows(main,lane,pin):
    driver.check_windows(main,lane,pin)
    if lane=='faceclaw38':
        for pc,length,digest in WINDOWS:
            start=pc-pin['address']
            if hashlib.sha256(main[start:start+length]).hexdigest()!=digest:
                raise ValueError(f'BLE init Thumb window differs at {pc:#x}')


def derive(profile,components,lane):
    files=driver.derive(profile,components,lane)
    if lane=='stock24':
        return files
    prior=driver.SOURCE.read_text()
    source=gpio.replace_once(files['strict.cs'].decode(),prior,
                             prior.replace('                if(pc==0x4c9706) cpu.IsHalted=true;\n','')
                                  .replace('            if(pc==0x4c9706) cpu.IsHalted=true;\n',''))
    files['strict.cs']=source.encode()+b'\n'+SOURCE.read_bytes()
    runtime=gpio.replace_once(files['run.py'].decode(),'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)',
        "from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootBleInit\n"
        "ble_init=BlackwallOriginalBootBleInit(m,cpu,m['sysbus.guard'])\n"
        'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)')
    anchor=f'Console.WriteLine({driver.RECORD!r}+json.dumps(driver_result))'
    runtime=gpio.replace_once(runtime,anchor,anchor+f'''
ble_init_result=dict(rows=[[int(value) for value in row] for row in ble_init.Rows],dropped=int(ble_init.Dropped))
File.WriteAllText('/work-output/{NAME}',json.dumps(ble_init_result))
Console.WriteLine({RECORD!r}+json.dumps(ble_init_result))
''')
    boot.validate_runtime(runtime)
    files['run.py']=runtime.encode()
    return files


def verify_trace(result,native,checkpoint):
    order=(START,0x54b3e6,0x4c970a,0x54bd9e,0x54bda2,0x54be02,0x4c9714,
           0x4c9722,UPDATE,0x4c9750,0x4c9774,0x4c97bc,0x4c97c0,0x4c93de,
           0x4c93c8,0x4c97ce,0x4c97d2,END)
    if result['dropped'] or native['events_dropped']:
        raise ValueError('BLE init observations dropped')
    points=[dict(zip(FIELDS,row,strict=True)) for row in result['rows']]
    if not points:
        return dict(points=[],outcome=None,file_open=None)
    pcs=[row['pc'] for row in points]
    rows={row['pc']:row for row in points}
    entry=points[0]
    if (pcs!=[pc for pc in order if pc in rows] or entry['pc']!=START
            or entry['sp']!=0x200489f0 or entry['caller']!=0x4cc679
            or not checkpoint or any(entry[key]!=checkpoint[key] for key in ('pc','sp','instructions','ticks','vtor'))
            or any(a['instructions']>=b['instructions'] or a['ticks']>b['ticks'] for a,b in zip(points,points[1:]))
            or any(row['vtor']!=0x438000 or row['halted'] or row['ticks']>native['virtual_ticks']
                   or row['instructions']>native['instructions'] for row in points)):
        raise ValueError('BLE init trace lacks the ordered original caller and CPU lineage')
    if 0x54bda2 in rows and 0x54bd9e not in rows:
        raise ValueError('Missing original file open call')
    if 0x54bd9e in rows and rows[0x54bd9e]['r0']!=0x7b2578:
        raise ValueError('Unexpected original file open argument')
    opened=rows[0x54bda2]['r0'] if 0x54bda2 in rows else None
    if 0x54be02 in rows and not opened:
        raise ValueError('Original header inspected without a returned file handle')
    status=rows[0x4c9714]['r0'] if 0x4c9714 in rows else None
    if status is not None and (opened is None or status not in (0,1) or status and not opened
                               or bool(opened)!=(0x54be02 in rows)):
        raise ValueError('Original file check status contradicts its open result')
    changed=points[-1]['pc']
    outcome=None
    if changed in (UPDATE,END):
        if (native['pc']!=changed or native['halted'] is not True or native['cfsr'] or native['hfsr']
                or native['instructions']!=points[-1]['instructions'] or native['vtor']!=0x438000):
            raise ValueError('BLE init endpoint is not an exact clean native halt')
        if not {START,0x4c970a,0x54bd9e,0x54bda2,0x4c9714}<=rows.keys():
            raise ValueError('Missing original BLE file decision witnesses')
    if changed==UPDATE:
        decision=rows.get(0x4c9722)
        if status!=1 or decision is None or not (decision['r0'] or points[-1]['force_dfu']):
            raise ValueError('Update halt lacks its original file/version or force-DFU branch')
        outcome='ble-update-entry'
    if changed==END:
        expected={0x4c9750,0x4c9774,0x4c97bc,0x4c97c0,0x4c93de,0x4c93c8,0x4c97ce,0x4c97d2}
        if not expected<=rows.keys() or UPDATE in rows or (status==1)!=(0x4c9722 in rows):
            raise ValueError('Incomplete original BLE initialization return')
        ring=rows[0x4c9774]
        if ([ring[key] for key in ('ring_read','ring_write','ring_count','ring_capacity','ring_stride','ring_buffer')]
                !=[0,0,0,0x820,0x104,0x20067770]
                or rows[0x4c97bc]['r2']!=0x4c98a9 or rows[0x4c97bc]['callback_data']!=0
                or not rows[0x4c97c0]['gpio_enable']&(1<<21)
                or (rows[0x4c93de]['r0'],rows[0x4c93de]['r1'],rows[0x4c93de]['r2'])!=(59,0x40,0xe000e400)
                or (rows[0x4c93c8]['r0'],rows[0x4c93c8]['r1'],rows[0x4c93c8]['r2'])!=(1,0xe000e100,1<<27)
                or rows[0x4c97d2]['sp']!=0x20048a3c or points[-1]['sp']!=0x20048a50
                or points[-1]['r0']!=entry['r4']):
            raise ValueError('BLE ring, IRQ setup, or caller return differs from original contract')
        outcome='ble-init-return'
    return dict(points=points,outcome=outcome,file_open=opened,file_check_status=status)


def verify_callback(ram,pointer):
    # In the registration helper, LSLS uses the original bank in R4, not R5's earlier bank+7.
    slot=0x20069f88+((117>>5)<<7)+(117&31)*4-0x20000000
    if int.from_bytes(ram[slot:slot+4],'little')!=pointer:
        raise ValueError('Original GPIO117 callback differs from its raw SRAM slot')


def audit(folder,profile,components):
    output=folder/'exports'
    for prefix in ('initial-',''):
        check_windows((output/f'{prefix}guest-main.bin').read_bytes(),'faceclaw38',original.main_pin(profile,'faceclaw38'))
    report=gpio.audit(folder,profile,components,'faceclaw38',derive=derive)
    early,native,observer,driver_points,ram,transaction=driver.audit_trace(folder,report,driver.verify_trace)
    saved=driver.previous.confirm.read_logged(folder,NAME,RECORD)
    checkpoint=driver_points[-1] if driver_points and driver_points[-1]['pc']==START else None
    evidence=verify_trace(saved,native,checkpoint)
    outcome=evidence['outcome']
    if early is not None:
        if evidence['points']:
            raise ValueError('BLE events contradict the missing driver checkpoint')
        report=early
    if outcome:
        if report['outcome']!='unknown-stop' or observer['stop_reason']!='halted':
            raise ValueError('Competing boundary at the BLE endpoint')
        terminal=evidence['points'][-1]
        if any(native['registers'][reg]!=terminal[key] for key,reg in (
                ('r0',0),('r1',1),('r2',2),('sp',13),('lr',14),('pc',15))):
            raise ValueError('BLE endpoint registers differ from the stopped guest')
        if outcome=='ble-init-return':
            inputs=driver.previous.confirm.read_logged(folder,'main-input-state.json','BLACKWALL_MAIN_INPUT_STATE ')
            if inputs['gpio']['enable'][3]!=terminal['gpio_enable']:
                raise ValueError('BLE terminal GPIO enable differs from the stopped model')
            for key,offset in (('ring_capacity',0x76cc8),('ring_stride',0x76ccc),
                               ('ring_buffer',0x76cd0),('callback_data',0x6a85c)):
                if int.from_bytes(ram[offset:offset+4],'little')!=terminal[key]:
                    raise ValueError('BLE endpoint configuration differs from raw SRAM')
            callback=next(point['r2'] for point in evidence['points'] if point['pc']==0x4c97bc)
            verify_callback(ram,callback)
            evidence['callback']=callback
        report['outcome']=outcome
    elif report['outcome'] not in ('modeled-boundary','cpu-fault','watchdog-boundary'):
        raise ValueError('First stop before BLE return or update is ambiguous')
    return dict(report,ble_init=evidence,driver_checkpoint=checkpoint,hci_version_reply=transaction)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',required=True,type=Path)
    parser.add_argument('--version-reference',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    profile,components=original.inputs()
    stock=(args.reference/'stock24').resolve()
    baseline=boot.read_json(args.version_reference/'independent-audit.json')['lanes'][0]
    stock_report=driver.previous.audit(stock,profile,components,'stock24',reference=baseline)
    retained_version=driver.version.audit(args.version_reference/'faceclaw38',profile,components,'faceclaw38')
    prior_folder=args.reference/'faceclaw38'
    prior=driver.audit(prior_folder,profile,components)
    original.check_pair(stock_report,retained_version)
    original.check_pair(stock_report,prior)
    if (stock_report['outcome']!='first-frame' or prior['outcome']!='driver-return-complete'
            or retained_version['outcome']!='version-reply-complete'):
        raise ValueError('Retained stock frame or original driver-return halt failed')
    if not args.audit:
        image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',profile['image_id']],
                                      text=True,timeout=15).strip()
        if image!=profile['image_id']:
            raise ValueError('Renode image differs from the canonical pin')
        image_main=original.read_pinned(prior_folder/'reference/main.bin',original.main_pin(profile,'faceclaw38'))
        image_boot=original.read_pinned(prior_folder/'input-boot.bin',profile['assets']['boot'])
        check_windows(image_main,'faceclaw38',original.main_pin(profile,'faceclaw38'))
        args.output.mkdir(mode=0o700)
        (args.output/'stock24').symlink_to(stock,target_is_directory=True)
        command=gpio.prepare(args.output,'faceclaw38',profile,components,image_boot,image_main,derive=derive)
        original.execute(command,args.output/'faceclaw38','renode',
                         timeout=profile['budgets']['docker_seconds'],stream=False)
    candidate=audit(args.output/'faceclaw38',profile,components)
    original.check_pair(stock_report,candidate)
    if not args.audit:
        boot.write_json(args.output/'independent-audit.json',dict(lanes=[stock_report,candidate]))
    print(f"faceclaw38: {candidate['outcome']} at {candidate['stop_pc']:#x}")
    return 0 if candidate['outcome'] in ('ble-init-return','ble-update-entry') else 1


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as error:
        print(error,file=sys.stderr)
        raise SystemExit(1)
