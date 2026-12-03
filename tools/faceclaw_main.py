"""Run the reviewed Faceclaw 38 main-reset profile on the virtual board."""
import hashlib
import html
import json
from pathlib import Path
import struct
import subprocess
import zlib

from run_renode_m55_probe import execute

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'models/faceclaw38'
IMAGE = 'sha256:e840c2b9a83dbf9be060047839aaaf6d434e7d4c52635191319afc14f4217649'
MAIN_SIZE = 3829832
MAIN_SHA256 = '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f'
COMPONENTS = {
    'activation.cs': '3dea34f8c0be5bcc9e3b5ea548a1be5a80d74dc6942f92bad8c06c9f3e6140f5',
    'board.repl': 'a49cff74fa410454ce274bd8d05f5b392f26128a1541fce501fe35015db7207c',
    'probe.resc': 'ba1f50bac7f8f4db9897db79df22184b1588b0bf8ea43986595c0c8c53817feb',
    'run.py': 'd852a1390bf6d2e2f1b967ae88654a6d540a70adf9b02053f5529ea41e595908',
    'strict.cs': '45f01e572d6076b1d14b982e44937e7bde45b35fc981de4f7208f23dc7b67598',
    'touch-profile.json': '5b90c0397ebdaf8dbbae1730260c645a00065c7cd690bcd3a28f6a623ae64fcf',
}

FRAME_SIZE = 576 * 288
SRAM_BASE = 0x20000000
SRAM_SIZE = 0x380000
FRAME_ADDRESS = 0x20150810
CAPTURE_SCHEMA = 'blackwall-faceclaw-capture/1'
TOUCH_RECORD = 'BLACKWALL_TOUCH_RUNTIME '
FRAME_RECORD = 'BLACKWALL_FACECLAW_FRAME '
GUARDS = (
    'rstgen', 'guard', 'wdt', 'guard_high', 'ppb_guard', 'iom2', 'iom4', 'iom5', 'iom6', 'iom7',
    'guard_iom2_tail', 'guard_iom4_tail', 'guard_iom5_tail', 'guard_iom6_tail', 'guard_iom7_tail',
    'xip_guard', 'guard_mram_tail',
)
FILL_SIZES = {'sram-fill.bin': SRAM_SIZE, 'itcm-fill.bin': 0x40000}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_main(path):
    data = Path(path).read_bytes()
    if len(data) != MAIN_SIZE or digest(data) != MAIN_SHA256:
        raise ValueError('Expected the pinned Faceclaw 38 main image; other firmware is not supported by this profile')
    if struct.unpack_from('<II', data) != (0x2007fb00, 0x601a3f):
        raise ValueError('Faceclaw 38 main vectors do not match the reviewed profile')
    return data


def valid_result(boot, touch, frame):
    return (len(frame) == 576 * 288 and bool(frame) and max(frame) <= 15
            and boot.get('frame') is True and boot.get('nonzero') == sum(v != 0 for v in frame)
            and boot.get('nonzero', 0) > 0 and boot.get('instructions', 0) > 0
            and boot.get('gpu_rejections') == 0 and boot.get('gpu_fault') == ''
            and all(touch.get(k) == 0 for k in ('cfsr', 'hfsr', 'memory_violations'))
            and bool(touch.get('guards')) and all(g.get('accesses') == 0 for g in touch['guards']))


def frame_png(frame):
    if len(frame) != 576 * 288 or max(frame) > 15:
        raise ValueError('Invalid 576 x 288 grayscale frame')
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    raw = b''.join(b'\x00' + bytes(value * 17 for value in frame[y:y + 576]) for y in range(0, len(frame), 576))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 576, 288, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def capture_file(root, name, *, limit):
    path = root/name
    resolved = path.resolve(strict=True)
    if resolved != path or not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError(f'Unsafe capture file: {name}')
    if resolved.stat().st_size > limit:
        raise ValueError(f'Capture file exceeds its size limit: {name}')
    return resolved.read_bytes()


def capture_json(root, name):
    record = json.loads(capture_file(root,name,limit=4*1024*1024))
    if not isinstance(record, dict):
        raise ValueError(f'Expected a capture object: {name}')
    return record


def logged_record(log, prefix):
    found = [line[len(prefix):] for line in log.splitlines() if line.startswith(prefix)]
    if len(found)!=1:
        raise ValueError(f'Missing or ambiguous native {prefix.strip()} record')
    value = json.loads(found[0])
    if not isinstance(value,dict):
        raise ValueError(f'Invalid native {prefix.strip()} record')
    return value


def docker_command(capture):
    return ['docker','run','--rm','--pull=never','--network','none','--memory','768m','--cpus','1',
            '--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--mount',f'type=bind,source={capture},target=/work,readonly',
            '--mount',f'type=bind,source={capture/"exports"},target=/work-output',
            IMAGE,'--disable-gui','--console','-p','-e','quit','/work/probe.resc']


def observed_runtime(source):
    if digest(source)!=COMPONENTS['run.py']:
        raise ValueError('Faceclaw frame observer requires the pinned runtime')
    anchor = b"                File.WriteAllBytes('/work-output/family-screen.bin',gpu.CompleteScreenFrameBytes)"
    if source.count(anchor)!=1:
        raise ValueError('The pinned frame capture point differs from the reviewed runtime')
    return source.replace(anchor, b"""                from System import BitConverter
                from System.Security.Cryptography import SHA256
                frame_bytes=gpu.CompleteScreenFrameBytes
                sha=SHA256.Create()
                frame_hash=str(BitConverter.ToString(sha.ComputeHash(frame_bytes))).replace('-','').lower()
                sha.Dispose()
                frame_record=dict(address=int(gpu.CompleteScreenAddress),size=len(frame_bytes),sha256=frame_hash,boot=boot)
                Console.WriteLine('BLACKWALL_FACECLAW_FRAME '+json.dumps(frame_record))
"""+anchor)


def validate_launch(capture, manifest):
    expected_fields = {'schema','image_id','launch_directory','command','return_status'}
    if set(manifest)!=expected_fields or manifest['schema']!=CAPTURE_SCHEMA or manifest['image_id']!=IMAGE:
        raise ValueError('Invalid Faceclaw capture launch provenance')
    launch_dir = Path(manifest['launch_directory'])
    if (not launch_dir.is_absolute() or '..' in launch_dir.parts or manifest['command']!=docker_command(launch_dir)
            or type(manifest['return_status']) is not int or manifest['return_status']!=0):
        raise ValueError('Missing successful pinned Faceclaw launch')
    journal = capture_json(capture,'renode.process.json')
    if journal.get('status')!='removed' or journal.get('directory')!=str(launch_dir):
        raise ValueError('Faceclaw execution journal does not match the captured launch')
    main = capture_file(capture,'main.bin',limit=MAIN_SIZE)
    if len(main)!=MAIN_SIZE or digest(main)!=MAIN_SHA256 or struct.unpack_from('<II',main)!=(0x2007fb00,0x601a3f):
        raise ValueError('Captured Faceclaw main image differs from its pin')
    for name,size in FILL_SIZES.items():
        if capture_file(capture,name,limit=size)!=b'\xa5'*size:
            raise ValueError(f'Captured initial memory fill differs: {name}')


def audit_capture(directory):
    """Validate retained evidence and return a report summary and its frame bytes."""
    try:
        capture = Path(directory).expanduser().resolve(strict=True)
        if not capture.is_dir() or capture.is_relative_to(ROOT):
            raise ValueError('Faceclaw capture must be a private directory outside the repository')
        manifest_path = capture/'capture.json'
        versioned = manifest_path.exists() or manifest_path.is_symlink()
        # A damaged versioned capture cannot become a legacy capture by removing its manifest.
        native_runtime = capture_file(capture,'run.py',limit=4*1024*1024)
        log = capture_file(capture,'renode.log',limit=16*1024*1024).decode()
        if not versioned and (b'BLACKWALL_FACECLAW_FRAME ' in native_runtime or FRAME_RECORD in log):
            raise ValueError('Versioned Faceclaw capture is missing launch provenance')
        for name,pin in COMPONENTS.items():
            limit = 4*1024*1024
            expected = (observed_runtime((MODEL/name).read_bytes()) if versioned and name=='run.py' else None)
            data = capture_file(capture,name,limit=limit)
            if (expected is None and digest(data)!=pin) or (expected is not None and data!=expected):
                raise ValueError(f'Faceclaw capture component differs from its pin: {name}')

        if versioned:
            validate_launch(capture,capture_json(capture,'capture.json'))
        if any(marker in log for marker in ('BLACKWALL_TOUCH_RUNTIME_ERROR','There was an error executing','Could not compile')):
            raise ValueError('Native Faceclaw log contains a runtime failure')
        boot = capture_json(capture,'exports/family-boot.json')
        touch = capture_json(capture,'exports/touch.json')
        if json.dumps(logged_record(log,TOUCH_RECORD),sort_keys=True)!=json.dumps(touch,sort_keys=True):
            raise ValueError('Faceclaw input export differs from the native log')
        frame = capture_file(capture,'exports/family-screen.bin',limit=FRAME_SIZE)
        guarded = touch.get('guards')
        if (not isinstance(guarded,list) or len(guarded)!=len(GUARDS)
                or {entry['name'] for entry in guarded}!=set(GUARDS)
                or any(type(entry.get('accesses')) is not int or entry['accesses']!=0 for entry in guarded)
                or any(type(touch.get(field)) is not int or touch[field]!=0 for field in ('cfsr','hfsr','memory_violations'))
                or type(boot.get('gpu_rejections')) is not int or len(set(frame))<2
                or not valid_result(boot,touch,frame)):
            raise ValueError('Faceclaw capture has incomplete or failed fault, guard or frame evidence')
        profile = capture_json(capture,'touch-profile.json')
        if (boot['callback']['stopped'] is not True or boot['callback']['pc']!=profile['wake']['ui']['return_site']
                or boot['pc']!=touch['pc'] or boot['ticks']!=touch['ticks']
                or touch['stopped'] is not True or touch['overflow'] is not False
                or any(type(touch[key]) is not int or touch[key]!=expected for key,expected in
                       (('irq_entries',1),('handler_calls',1),('event_completed',1),('event_chunks',4)))):
            raise ValueError('Faceclaw original callback, input or stopped context differs')
        address = FRAME_ADDRESS
        if versioned:
            frame_record = logged_record(log,FRAME_RECORD)
            address = frame_record.get('address')
            if (type(address) is not int or not SRAM_BASE<=address<=SRAM_BASE+SRAM_SIZE-FRAME_SIZE
                    or frame_record.get('size')!=FRAME_SIZE or frame_record.get('sha256')!=digest(frame)
                    or json.dumps(frame_record.get('boot'),sort_keys=True)!=json.dumps(boot,sort_keys=True)):
                raise ValueError('Faceclaw frame export differs from the native frame record')
        sram = capture_file(capture,'exports/touch-sram.bin',limit=SRAM_SIZE)
        start = address-SRAM_BASE
        if len(sram)!=SRAM_SIZE or sram[start:start+FRAME_SIZE]!=frame:
            raise ValueError('Faceclaw raw frame differs from stopped guest SRAM')
    except (KeyError,TypeError,AttributeError) as error:
        raise ValueError('Malformed Faceclaw capture evidence') from error

    summary = dict(schema='blackwall-faceclaw-audit/1',profile='faceclaw38-main-reset',
                   evidence_level='versioned' if versioned else 'historical',
                   execution_provenance='recorded' if versioned else 'not-recorded',
                   execution_passed=True if versioned else None,semantic_checks_passed=True,
                   launcher_and_initial_inputs='checked' if versioned else 'not-recorded',
                   framebuffer_source='native-record' if versioned else 'not-recorded',
                   input_profile='virtual touch and UART display peer',
                   fault_scope='recorded stopped CPU, memory policy, strict guards and GPU; full fault history not recorded',
                   stop=dict(pc=touch['pc'],virtual_ticks=touch['ticks'],guard_accesses=0,
                             cfsr=0,hfsr=0,memory_violations=0),
                   frame=dict(width=576,height=288,nonzero=boot['nonzero'],sha256=digest(frame),
                              matches_stopped_sram=True),
                   display_scope='stock fallback screen from pinned Faceclaw 38 main reset',
                   full_boot_verified=False,physical_device_verified=False)
    return summary,frame


def new_output(path, capture=None):
    request = Path(path).expanduser()
    output = request.resolve()
    if (request.is_symlink() or output.exists() or output.is_relative_to(ROOT)
            or (capture is not None and (output.is_relative_to(capture) or capture.is_relative_to(output)))):
        raise ValueError('Output must be a new private directory outside the repository and capture')
    return output


def render_report(output, summary, frame):
    info = html.escape(json.dumps(summary,indent=2))
    (output/'audit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    (output/'screen.png').write_bytes(frame_png(frame))
    (output/'index.html').write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<title>Blackwall Faceclaw 38 main-reset report</title><body style="background:#101113;color:#eee;font:16px system-ui;max-width:960px;margin:40px auto;padding:0 20px">'
        '<h1>Faceclaw 38 main-reset audit</h1><p>Private report. Keep the screenshot and summary private.</p>'
        '<p>Evidence checks establish consistency with pinned inputs. This profile starts at main reset and observes the stock fallback screen.</p>'
        '<img src="screen.png" alt="Captured guest display frame" style="width:100%;max-width:576px;image-rendering:pixelated;background:black">'
        '<h2>Observed checks</h2><pre>'+info+'</pre></body></html>',encoding='utf-8')
    return output/'index.html'


def audit_report(directory, destination):
    capture = Path(directory).expanduser().resolve(strict=True)
    output = new_output(destination,capture)
    summary,frame = audit_capture(capture)
    output.mkdir(mode=0o700,parents=True)
    return render_report(output,summary,frame)


def run(main_image, output):
    main = validate_main(main_image)
    output = new_output(output)
    components = {}
    for name,expected in COMPONENTS.items():
        data = (MODEL/name).read_bytes()
        if digest(data)!=expected:
            raise ValueError('Faceclaw model hash mismatch: '+name)
        components[name] = data
    capture = output/'capture'
    if ',' in str(capture) or '"' in str(capture) or '\n' in str(capture):
        raise ValueError('Private output path cannot be passed to the Docker mount parser')
    inspected = subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',IMAGE],
                                        text=True,timeout=15).strip()
    if inspected!=IMAGE:
        raise ValueError('Local Renode image differs from the pinned Faceclaw image')
    output.mkdir(mode=0o700,parents=True)
    capture.mkdir(mode=0o700)
    (capture/'exports').mkdir(mode=0o700)
    components['run.py'] = observed_runtime(components['run.py'])
    for name,data in components.items():
        (capture/name).write_bytes(data)
    (capture/'main.bin').write_bytes(main)
    for name,size in FILL_SIZES.items():
        (capture/name).write_bytes(b'\xa5'*size)
    command = docker_command(capture)
    manifest = dict(schema=CAPTURE_SCHEMA,image_id=inspected,launch_directory=str(capture),
                    command=command,return_status=None)
    manifest_path = capture/'capture.json'
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    execute(command,capture,'renode',timeout=420,stream=True)
    manifest['return_status']=0
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    summary,frame = audit_capture(capture)
    return render_report(output,summary,frame)
