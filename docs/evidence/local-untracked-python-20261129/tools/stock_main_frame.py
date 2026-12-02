"""Run the reviewed stock 2.4 main-reset display scenario, entirely virtually."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from blackwall_report import write_report
from faceclaw_main import COMPONENTS, IMAGE, MODEL, ROOT, digest, frame_png
from frame_workbench import TRACE_LABELS, build_model
from run_renode_m55_probe import execute

STOCK_SHA = 'df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a'
STOCK_SIZE = 3700068
RESET = 0x5fbe3e
STOCK_SP = 0x2007fb00
STOCK_VTOR = 0x438000
ASSETS = {'activation.cs': '878214fc44234d95e943513c73f67215163e4dc6a5e619ec91d43d168d122be1',
          'board.repl': '942bb063e5c8f992e1fc8e08f839a5288b730cb99fc7e99424df1cf882766ad8',
          'run.py': '4ded5a6b77f37597e2a191282fd09f632d7ea7101be4a100e65294660239a86a',
          'touch-profile.json': 'a152914f47a4fa21d2e433edd525b57752198a5db899a788c05a08abda0fa0d0'}


def derive_main_board(source):
    """Recreate the reviewed main-reset board from the pinned stock board."""
    if digest(source) != '84c94e1e2196e3f29766a07068585f7572aa6c0b5e0fdf78419e3684f4e4f72a':
        raise ValueError('Stock base model hash mismatch: board.repl')
    edits = (
        (b'    halLowUpperWrites: true\n    independentWeekday: true\n', b'    halLowUpperWrites: false\n'),
        (b'    boundedTxCapture: true\n', b''),
        (b'    startupAdvertisingParametersHex: "0106200f400640060001000000000000000700"\n'
         b'    startupAdvertisingDisableLimit: 1\n'
         b'    runtimeLocalVersionHex: "0d34120d5a007856"\n'
         b'    runtimeLocalVersionLimit: 32\n', b''),
        (b'    bootReadPc: 0x42e582\n', b''),
        (b'    jbdStatusHex: "5a01"\n', b''),
        (b'\nboot: Memory.MappedMemory @ sysbus 0x410000\n    size: 0x28000\n', b''),
    )
    for before, after in edits:
        if source.count(before) != 1:
            raise ValueError('Unexpected stock base board layout')
        source = source.replace(before, after, 1)
    if digest(source) != ASSETS['board.repl']:
        raise ValueError('Derived stock display board hash mismatch')
    return source


def capture_trace(touch):
    ticks = touch.get('ticks')
    if type(ticks) is not int or ticks < 0:
        raise ValueError('Missing capture timestamp')
    timed = []
    start = (touch.get('before') or {}).get('ticks')
    if (touch.get('injected') or {}).get('accepted'):
        if type(start) is not int or not 0 <= start <= ticks:
            raise ValueError('Invalid touch timestamp')
        timed.append({'time_us': start // 1000, 'text': '[INPUT] Virtual touch accepted'})
    for row in touch.get('rows', []):
        if not isinstance(row, list) or len(row) < 11 or any(type(row[i]) is not int for i in (0, 1, 10)) or not 0 <= row[10] <= ticks:
            raise ValueError('Invalid trace timestamp or row')
        if row[0] in TRACE_LABELS:
            timed.append({'time_us': row[10] // 1000, 'text': f'[TRACE] {TRACE_LABELS[row[0]]} · PC 0x{row[1]:x}'})
    packets = ['UART0 TX / time unavailable: ' + x['data'] for x in (touch.get('uart_dma') or {}).get('transfers', []) if isinstance(x.get('data'), str)]
    reply = (touch.get('display_reply') or {}).get('bytes')
    if isinstance(reply, list):
        packets.append('UART0 virtual RX / time unavailable: ' + ' '.join(f'{v:02X}' for v in reply))
    return sorted(timed, key=lambda x: x['time_us']), packets


def validate_capture(frame, ram, screen, touch, observation):
    points = [p for p in observation.get('points', []) if p.get('label') == 'main-reset']
    if len(points) != 1 or points[0].get('address') != RESET or points[0].get('hits', 0) < 1:
        raise ValueError('Main reset was not observed')
    context = points[0].get('context') or {}
    if any(context.get(k) != v for k, v in (('pc', RESET), ('sp', STOCK_SP), ('vtor', STOCK_VTOR))):
        raise ValueError('Main reset context does not match the stock vectors')
    if (len(frame) != 576 * 288 or max(frame) > 15 or not any(frame) or
            screen.get('width') != 576 or screen.get('height') != 288 or
            screen.get('has_detail') is not True or not screen.get('captures') or
            screen.get('nonzero_pixels') != sum(v != 0 for v in frame)):
        raise ValueError('Invalid guest display capture')
    if any(touch.get(k) != 0 for k in ('cfsr', 'hfsr', 'memory_violations')) or not touch.get('guards') or any(g.get('accesses') != 0 for g in touch['guards']):
        raise ValueError('CPU or model fault during display capture')
    offset = ram.find(frame)
    if offset < 0:
        raise ValueError('Frame is not present in captured guest SRAM')
    return {'frame_sha256': hashlib.sha256(frame).hexdigest(), 'guest_sram_offset': offset,
            'reset': points[0]}


def with_reset_context(source):
    anchor = b"    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n"
    point = b'hits=int(p.Hits),first_sequence=int(p.FirstSequence),snapshot='
    if source.count(anchor) != 1 or source.count(point) != 1:
        raise ValueError('Unexpected reset observer anchor')
    source = source.replace(anchor, anchor + b"    observer.AddPoint('main-reset',0x5fbe3e)\n    observer.CaptureCpuContext('main-reset')\n", 1)
    context = (b'hits=int(p.Hits),first_sequence=int(p.FirstSequence),'
               b'context=(dict(pc=int(p.Context.PC),sp=int(p.Context.SP),vtor=int(p.Context.VectorTableOffset)) '
               b'if p.Context is not None else None),snapshot=')
    return source.replace(point, context, 1)


def fail_with_dashboard(output, error, stage):
    witness = {'frame_valid': False, 'variant': 'stock24', 'scenario': 'stock24-main-reset-virtual-input',
               'failure': stage, 'stage': 'execution' if stage in ('runner-error', 'host-timeout') else 'capture-validation'}
    touch = {}
    try:
        touch = json.loads((output / 'exports/touch.json').read_text())
        if not isinstance(touch, dict):
            touch = {}
    except (OSError, ValueError):
        pass
    if any(touch.get(k, 0) for k in ('cfsr', 'hfsr')):
        witness['failure'] = 'cpu-fault'
    elif touch.get('memory_violations') or any(g.get('accesses', 0) for g in touch.get('guards', []) if isinstance(g, dict)):
        witness['failure'] = 'model-fault'
    try:
        lines = [line[len('BLACKWALL_OBSERVATION '):] for line in (output / 'renode.log').read_text().splitlines() if line.startswith('BLACKWALL_OBSERVATION ')]
        observations = json.loads(lines[0]) if len(lines) == 1 else {}
        points = [p for p in observations.get('points', []) if p.get('label') == 'main-reset' and p.get('address') == RESET and p.get('hits', 0) > 0]
        if len(points) == 1:
            witness['entry'] = {'main-reset': {'hits': points[0]['hits'], 'first': points[0].get('first_sequence'), 'context': {'pc': RESET}}}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    manifest = {'candidate_sha256': STOCK_SHA, 'renode_image': IMAGE, 'variant': 'stock24'}
    try:
        try:
            model = build_model(witness, manifest, touch, {})
        except (ValueError, TypeError, AttributeError, KeyError):
            model = build_model(witness, manifest, {}, {})
        model['failure'] += ' · ' + str(error)[:300]
        model['limitations'].append('Failure details and execution log remain in the private output directory.')
        write_report(model, output / 'dashboard')
        location = str(output / 'dashboard/index.html')
    except (OSError, ValueError, RuntimeError) as report_error:
        raise RuntimeError(f'{stage}: {error}; dashboard generation failed: {report_error}') from error
    raise RuntimeError(f'{stage}: {error}; dashboard: {location}') from error


def run(main_image, output):
    main = Path(main_image).read_bytes()
    if len(main) != STOCK_SIZE or digest(main) != STOCK_SHA or struct.unpack_from('<I', main, 4)[0] != RESET + 1:
        raise ValueError('Expected the reviewed stock 2.4 raw main image')
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    parts = {}
    for name, expected in ASSETS.items():
        data = (derive_main_board((ROOT / 'models/stock24/board.repl').read_bytes())
                if name == 'board.repl' else (ROOT / 'models/stock24-main' / name).read_bytes())
        if digest(data) != expected:
            raise ValueError('Stock display model hash mismatch: ' + name)
        parts[name] = data
    for name in ('strict.cs', 'probe.resc'):
        data = (MODEL / name).read_bytes()
        if digest(data) != COMPONENTS[name]:
            raise ValueError('Stock display base model hash mismatch: ' + name)
        parts[name] = data
    from generic_main_probe import apply_observer_fixture
    profile = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text())
    spec = profile['components']['strict.cs']
    stock_model = (ROOT / spec['path']).read_bytes()
    if digest(stock_model) != spec['sha256']:
        raise ValueError('Stock observer model hash mismatch')
    parts['strict.cs'] = apply_observer_fixture(parts['strict.cs'].decode(), stock_model.decode()).encode()
    parts['run.py'] = with_reset_context(parts['run.py'])
    output.mkdir(mode=0o700, parents=True)
    (output / 'exports').mkdir(mode=0o700)
    for name, data in parts.items():
        (output / name).write_bytes(data)
    (output / 'main.bin').write_bytes(main)
    (output / 'sram-fill.bin').write_bytes(b'\xa5' * 3670016)
    (output / 'itcm-fill.bin').write_bytes(b'\xa5' * 262144)
    cmd = ['docker', 'run', '--rm', '--network', 'none', '--memory', '768m', '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--mount', f'type=bind,source={output},target=/work,readonly', '--mount', f'type=bind,source={output / "exports"},target=/work-output', IMAGE, '--disable-gui', '--console', '-p', '-e', 'quit', '/work/probe.resc']
    try:
        execute(cmd, output, 'renode', timeout=420, stream=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        fail_with_dashboard(output, error, 'host-timeout' if isinstance(error, subprocess.TimeoutExpired) else 'runner-error')
    try:
        return collect_success(output)
    except (OSError, ValueError, RuntimeError) as error:
        fail_with_dashboard(output, error, 'capture-validation')


def collect_success(output):
    exports = output / 'exports'
    lines = [line[len('BLACKWALL_OBSERVATION '):] for line in (output / 'renode.log').read_text().splitlines() if line.startswith('BLACKWALL_OBSERVATION ')]
    if len(lines) != 1:
        raise ValueError('Missing or ambiguous observer output')
    observation = json.loads(lines[0])
    touch = json.loads((exports / 'touch.json').read_text())
    screen = json.loads((exports / 'screen-complete.json').read_text())
    gpu = json.loads((exports / 'gpu.json').read_text())
    if gpu.get('rejections') != 0 or gpu.get('fault') != '':
        raise ValueError('GPU model reported a fault')
    frame = (exports / 'screen-complete.bin').read_bytes()
    witness = validate_capture(frame, (exports / 'touch-sram.bin').read_bytes(), screen, touch, observation)
    if digest((output / 'main.bin').read_bytes()) != STOCK_SHA:
        raise ValueError('Main image changed during execution')
    witness.update(main_sha256=STOCK_SHA, scenario='stock24-main-reset-virtual-input', frame_valid=True)
    (output / 'frame-witness.json').write_text(json.dumps(witness, indent=2) + '\n')
    (output / 'screen.png').write_bytes(frame_png(frame))
    point = witness['reset']
    timed, packets = capture_trace(touch)
    data = {'report_kind': 'frame-experiment', 'identity_title': 'stock 2.4 virtual frame scenario',
            'scenario': witness['scenario'], 'passed': True, 'execution_passed': True, 'boundary': 'frame-capture',
            'virtual_us': touch.get('ticks', 0) // 1000, 'time_available': 'ticks' in touch,
            'points': [{'name': 'main-reset', 'pc': RESET, 'sequence': point.get('first_sequence')}],
            'replies': [], 'requests': [], 'timed': timed, 'checks': [], 'device_events': [], 'firmware_events': [],
            'uart_tx': [], 'trace_quality': [], 'failure': None, 'identity': {'main_sha256': STOCK_SHA, 'renode_image': IMAGE},
            'untimed_packets': packets, 'limitations': ['Reset time and first draw time are unavailable.',
            'Virtual touch, UART replies and peripherals are modeled.', 'PCB locations are approximate.'],
            'screen': True, 'enhanced': False, 'screenshot': 'screen.png', 'frames': [],
            'stages': [{'name': 'Main reset observed', 'observedUntimed': True},
                       {'name': 'Frame captured; onset time unknown', 'at': touch.get('ticks', 0) // 1000}]}
    write_report(data, output / 'dashboard', output / 'screen.png')
    return output / 'dashboard/index.html'
