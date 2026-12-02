"""Create the existing workbench UI from retained frame-scenario evidence."""
import argparse
import hashlib
import json
from pathlib import Path

from faceclaw_main import ROOT, frame_png, valid_result
from blackwall_report import write_report

TRACE_LABELS = {10:'Touch interrupt',11:'Touch callback',0:'Input handler',52:'Display request producer',
                53:'Wake gate',54:'UI request producer',55:'UI dispatch call',56:'UI callback'}


def verify_entries(witness, records):
    passed = witness.get('frame_valid') is True
    if not passed and not witness.get('entry'):
        return
    scenario = witness.get('scenario')
    if scenario == 'stimulus-driven-main-reset' and not witness.get('entry'):
        return  # Historical direct-main captures had no reset observer.
    if scenario not in ('stimulus-driven-main-reset', 'stimulus-driven-boot-reset'):
        return
    expected = {'main-reset'} if scenario == 'stimulus-driven-main-reset' else {'boot-reset', 'main-reset'}
    if not isinstance(records, list) or len(records) != len(expected) or any(not isinstance(x, dict) for x in records):
        raise ValueError('Missing boot entry observer records')
    observed = {p.get('label'): {k:v for k,v in p.items() if k!='label'} for p in records}
    claimed = {k:{key:v for key,v in value.items() if key!='label'} for k,value in (witness.get('entry') or {}).items()}
    if set(observed) != expected or observed != claimed:
        raise ValueError('Boot entry observer records do not match witness')
    if not passed:
        for point in observed.values():
            hits, first = point.get('hits'), point.get('first')
            if type(hits) is not int or hits < 0 or type(first) is not int or first < 0 or ((hits == 0) != (first == 0)):
                raise ValueError('Invalid failure entry observation')
        if len(observed) == 2 and observed['boot-reset']['hits'] and observed['main-reset']['hits'] and observed['boot-reset']['first'] >= observed['main-reset']['first']:
            raise ValueError('Invalid boot entry order')
        return
    for point in observed.values():
        hits, first = point.get('hits'), point.get('first')
        if type(hits) is not int or hits <= 0 or type(first) is not int or first <= 0:
            raise ValueError('Invalid successful entry observation')
    if scenario == 'stimulus-driven-main-reset':
        return
    boot,main=observed['boot-reset'],observed['main-reset']
    if boot['first'] >= main['first']:
        raise ValueError('Invalid boot entry order')


def build_model(witness, manifest, touch, boot, frame=None, memory=None):
    passed = witness.get('frame_valid') is True
    if passed:
        if not isinstance(frame, bytes) or hashlib.sha256(frame).hexdigest()!=witness.get('frame_sha256'):
            raise ValueError('Frame hash mismatch')
        if not isinstance(memory, bytes) or not any(type(o) is int and o>=0 and memory[o:o+len(frame)]==frame for o in witness.get('guest_sram_offsets', [])):
            raise ValueError('Frame missing from guest SRAM')
        if not witness.get('main_unchanged') or not valid_result(boot,touch,frame):
            raise ValueError('Frame, device or image validation failed')
    time_available = 'ticks' in boot or 'ticks' in touch
    ticks = boot.get('ticks', touch.get('ticks', 0))
    if type(ticks) is not int or ticks < 0:
        raise ValueError('Invalid observation timestamp')
    timed=[]
    start = (touch.get('before') or {}).get('ticks')
    if (touch.get('injected') or {}).get('accepted') and type(start) is int:
        if start<0 or start>ticks: raise ValueError('Invalid input timestamp')
        timed.append({'time_us':start//1000,'text':'[INPUT] Virtual touch accepted'})
    for row in touch.get('rows', []):
        if not isinstance(row,list) or len(row)<11 or type(row[0]) is not int or type(row[1]) is not int or type(row[10]) is not int:
            raise ValueError('Invalid trace row')
        if row[10]<0 or row[10]>ticks: raise ValueError('Invalid trace timestamp')
        if row[0] in TRACE_LABELS:
            timed.append({'time_us':row[10]//1000,'text':f'[TRACE] {TRACE_LABELS[row[0]]} · PC 0x{row[1]:x}'})
    entry=witness.get('entry') or {}
    points=[]
    for name,item in sorted(entry.items(),key=lambda pair:pair[1].get('first',0)):
        if item.get('hits',0)>0:
            points.append({'name':name,'pc':(item.get('context') or {}).get('pc',0),'sequence':item.get('first')})
    stages=[{'name':'Boot reset observed','observedUntimed':True} for p in points if p['name']=='boot-reset']
    stages += [{'name':'Main reset observed','observedUntimed':True} for p in points if p['name']=='main-reset']
    for item in timed:
        if item['text'].startswith('[INPUT]'):
            stages.append({'name':'Virtual touch accepted','at':item['time_us']})
        elif item['text'].startswith('[TRACE] UI dispatch call'):
            stages.append({'name':'UI dispatch call observed','at':item['time_us'],'soc':True})
    if passed:
        stages.append({'name':'Final frame captured; onset time unknown','at':ticks//1000})
    packets=[]
    for x in (touch.get('uart_dma') or {}).get('transfers', []):
        if isinstance(x.get('data'),str):packets.append('UART0 TX / time unavailable: '+x['data'])
    reply=touch.get('display_reply') or {}
    if isinstance(reply.get('bytes'),list):
        packets.append('UART0 virtual RX / time unavailable: '+' '.join(f'{v:02X}' for v in reply['bytes']))
    failure_stage = witness.get('stage')
    if not failure_stage and reply.get('accepted') and reply.get('ui_dispatch_stopped') is False:
        failure_stage = 'waiting-for-ui-dispatch'
    failure = None if passed else str(witness.get('failure','frame-unavailable'))+' · '+str(failure_stage or 'unknown stage')
    custom = witness.get('custom_pc_observations') or {}
    observed = [x for x in (custom.get('start'), custom.get('end'))
                if isinstance(x, dict) and type(x.get('address')) is int and 0 <= x['address'] <= 0xffffffff
                and type(x.get('hits')) is int and x['hits'] > 0 and type(x.get('first')) is int and x['first'] > 0]
    if failure and observed:
        last = max(observed, key=lambda x: x['first'])
        failure += f" · last observed configured PC 0x{last['address']:x}"
    if failure and isinstance(witness.get('runtime_error'), str):
        failure += ' · ' + witness['runtime_error'][:500]
    checkpoint = witness.get('startup_checkpoint')
    if failure and isinstance(checkpoint, dict):
        details = [f'{label} 0x{checkpoint[key]:x}' for key, label in (('pc', 'PC'), ('cfsr', 'CFSR'), ('hfsr', 'HFSR')) if type(checkpoint.get(key)) is int and 0 <= checkpoint[key] <= 0xffffffff]
        if details:
            failure += ' · ' + ', '.join(details)
    return {'report_kind':'frame-experiment','identity_title':str(witness.get('variant') or manifest.get('variant') or 'unknown')+' virtual frame scenario',
            'scenario':witness.get('scenario','unknown'),'passed':passed,'execution_passed':passed,
            'boundary':'frame-capture' if passed else 'capture-failure','virtual_us':ticks//1000,'time_available':time_available,'points':points,
            'replies':[],'requests':[],'timed':timed,'checks':[],'device_events':[],'firmware_events':[],
            'uart_tx':[],'trace_quality':[],'failure':failure,'identity':{'main_sha256':manifest.get('candidate_sha256'),
            'boot_sha256':manifest.get('boot_sha256'),'renode_image':manifest.get('renode_image'),
            'shared_iom':manifest.get('experimental_shared_iom'),'renode_image_source':manifest.get('renode_image_source'),
            'renode_image_platform':manifest.get('renode_image_platform')},'untimed_packets':packets,
            'limitations':['Reset-entry time unavailable; ordering only.', 'Frame timestamp is capture time; first draw time is unknown.',
                           'Virtual touch, UART replies and peripheral behavior are modeled, not physical observations.',
                           'PCB positions are approximate; activity markers indicate observed events only.'] + (['Explicitly selected container image is unreviewed.'] if manifest.get('renode_image_source') == 'explicit-unreviewed' else []),
            'screen':passed,'enhanced':False,'screenshot':'screen.png','frames':[],'stages':stages}


def build(capture, output):
    capture=Path(capture).expanduser().resolve();output=Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT) or (output.is_relative_to(capture) and output != capture/'dashboard'):
        raise ValueError('Output must be a new directory outside the repository and capture, or the capture dashboard directory')
    witness=json.loads((capture/'frame-witness.json').read_text());manifest=json.loads((capture/'experiment-manifest.json').read_text())
    exports=capture/'exports'
    def optional_json(name):
        p=exports/name
        return json.loads(p.read_text()) if p.is_file() else {}
    touch,boot=optional_json('touch.json'),optional_json('family-boot.json')
    entry_path=exports/'boot-main-entry.json'
    records=json.loads(entry_path.read_text()) if entry_path.is_file() else []
    verify_entries(witness,records)
    if 'custom_pc_observations' in witness:
        from frame_comparison import validate_pc_observations
        expected=manifest.get('observation_pcs')
        if expected is None:
            raise ValueError('Missing custom PC observation configuration')
        actual=validate_pc_observations(expected,json.loads((exports/'custom-pc.json').read_text()))
        if actual != witness['custom_pc_observations']:
            raise ValueError('Custom PC observations do not match witness')
    frame=(exports/'family-screen.bin').read_bytes() if witness.get('frame_valid') is True else None
    ram=(exports/'touch-sram.bin').read_bytes() if frame is not None else None
    model=build_model(witness,manifest,touch,boot,frame,ram)
    screen=capture/'screen.png' if model['screen'] else None
    if screen is not None and screen.read_bytes()!=frame_png(frame):raise ValueError('Screen PNG does not match verified frame')
    write_report(model,output,screen)
    return output/'index.html'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print('Report:',build(a.capture,a.output))


if __name__=='__main__':main()
