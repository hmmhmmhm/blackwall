"""Bounded virtual Faceclaw39 frame experiment derived from the Faceclaw38 profile.

This is a hash-pinned research fixture, not a generic compatibility profile.
No device connection or persistent hardware write is performed.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

REF_SHA = '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f'
CANDIDATE_SHA = 'f9d754ea1a7a3695e52607dfaf9ce9a1a23b13f0e82522797a086a58e508c648'
PATCH_OUTPUT_SHA = '2a31417f04cec16ecd4e4c3e575d89ce77fb3c5386b47cdb49b9753aaefb1c32'
FACECLAW39_PATCH_SHA = '8d86ce01c41758ca9c16882b6e9a046e496f7d3d867aa5bd67f9d5ea0b782eb1'
BASE = 0x438000
OLD_WAKE = 0x7d3c00
OLD_FORWARD = 0x7d5824
PARSER = 0x44484a


def with_display_wait(source, milliseconds):
    if type(milliseconds) is not int or not 100 <= milliseconds <= 1000:
        raise ValueError('Display observation window must be 100..1000 virtual milliseconds')
    anchor = ('while not end.Stopped and not m.IsPaused and time.time()<deadline and '
              'int(m.ElapsedVirtualTime.TimeElapsed.Ticks)-started<100*int(TimeInterval.TicksPerMillisecond):time.sleep(0.01)')
    if source.count(anchor) != 1:
        raise ValueError('Unexpected display observation window')
    return source.replace(anchor, anchor.replace('<100*', '<'+str(milliseconds)+'*'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid_entry_context(points, main_image, boot_image=None):
    """Check observed reset contexts against the supplied image vectors."""
    if not isinstance(points, list) or any(not isinstance(p, dict) for p in points):
        return False
    labels = [p.get('label') for p in points]
    expected = ['main-reset'] if boot_image is None else ['boot-reset', 'main-reset']
    if len(labels) != len(expected) or set(labels) != set(expected):
        return False
    try:
        by_label = {p['label']: p for p in points}
        for label, image, base in [('main-reset', main_image, BASE)] + (
                [('boot-reset', boot_image, 0x410000)] if boot_image is not None else []):
            sp, pc = struct.unpack_from('<II', image)
            point = by_label[label]
            context = point.get('context')
            if (type(point.get('hits')) is not int or point['hits'] < 1
                    or type(point.get('first')) is not int or point['first'] < 1
                    or not isinstance(context, dict) or context.get('pc') != (pc & ~1)
                    or context.get('sp') != sp or context.get('vtor') != base):
                return False
        return boot_image is None or by_label['boot-reset']['first'] < by_label['main-reset']['first']
    except (KeyError, TypeError, struct.error):
        return False


def with_startup_checkpoint(source, wait_seconds):
    if type(wait_seconds) is not int or not 1 <= wait_seconds <= 600:
        raise ValueError('Startup wait must be 1..600 host seconds')
    wait = 'live_seconds<120:'
    checkpoint = '    blackwall_paused_before_host=bool(m.IsPaused)\n    e.PauseAll()\n'
    if source.count(wait) != 1 or source.count(checkpoint) != 1:
        raise ValueError('Unexpected startup observation anchors')
    capture = ("    try:\n"
               "        checkpoint_cpu=m['sysbus.cpu'];checkpoint_bus=m.SystemBus\n"
               "        checkpoint=dict(pc=int(checkpoint_cpu.PC.RawValue),instructions=int(checkpoint_cpu.ExecutedInstructions),"
               "cfsr=int(checkpoint_bus.ReadDoubleWord(0xe000ed28)),hfsr=int(checkpoint_bus.ReadDoubleWord(0xe000ed2c)),"
               "held=bool(activation_hold.Held),lockup=bool(m['sysbus.nvic'].Lockup.IsSet),paused_before_host=blackwall_paused_before_host,"
               "host_wait_seconds=live_seconds,virtual_ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks))\n"
               "        with open('/work-output/startup-checkpoint.json','w') as f:json.dump(checkpoint,f)\n"
               "    except Exception as checkpoint_error:\n"
               "        Console.WriteLine('BLACKWALL_STARTUP_CHECKPOINT_ERROR '+str(checkpoint_error))\n")
    hold = 'while not m.IsPaused and not activation_hold.Held and '
    if source.count(hold) != 1:
        raise ValueError('Unexpected startup hold condition')
    return source.replace(hold, hold + "not m['sysbus.nvic'].Lockup.IsSet and ").replace(wait, 'live_seconds<' + str(wait_seconds) + ':').replace(checkpoint, checkpoint + capture)


def validate_reference_candidate(reference, candidate):
    """Bound a candidate to the reference layout; this does not certify compatibility."""
    if not PARSER - BASE + 32 <= len(reference) <= len(candidate) <= 0x3c0000:
        raise ValueError('Candidate size is outside the reference layout or mapped main region')
    if reference[:8] != candidate[:8]:
        raise ValueError('Candidate reset vectors differ from the reference')
    offset = PARSER - BASE
    if reference[offset:offset + 32] != candidate[offset:offset + 32]:
        raise ValueError('Candidate parser anchor differs from the reference')


def validate_patch(variant, candidate, patch_path, patch_output_sha):
    if variant in ('faceclaw38', 'reference-candidate'):
        if patch_path is not None:
            raise ValueError('Faceclaw 38 reference does not use a patch manifest')
        return None
    if patch_path is None:
        raise ValueError('A pinned candidate patch manifest is required')
    patch_bytes = Path(patch_path).read_bytes()
    if variant in ('faceclaw39', 'faceclaw39-candidate') and sha(patch_bytes) != FACECLAW39_PATCH_SHA:
        raise ValueError('Expected the pinned Faceclaw 39 patch manifest')
    source = json.loads(patch_bytes)
    if source.get('output_sha256') != patch_output_sha:
        raise ValueError('Expected the pinned candidate patch manifest')
    patches = [p for p in source['patches'] if p['offset'] == PARSER - 0x379bf5]
    if len(patches) != 1 or bytes.fromhex(patches[0]['new']) != candidate[PARSER-BASE:PARSER-BASE+4]:
        raise ValueError('Candidate parser branch does not match pinned patch')
    return sha(patch_bytes)


def derive_runtime(source, candidate_size, new_wake, wake_offsets=None):
    offsets = (0, 0x14, 0x74, 0x7e, 0x8e)
    wake_offsets = {offset: offset for offset in offsets} if wake_offsets is None else wake_offsets
    if set(wake_offsets) != set(offsets) or any(type(v) is not int or v < 0 for v in wake_offsets.values()):
        raise ValueError('Invalid candidate wake observation offsets')
    substitutions = {'3829832': str(candidate_size)}
    for offset in offsets:
        substitutions[hex(OLD_WAKE + offset)] = hex(new_wake + wake_offsets[offset])
    for old, new in substitutions.items():
        if source.count(old) != 1:
            raise ValueError('Unexpected reference runtime marker: ' + old)
        source = source.replace(old, new)
    return source


def derive_boot_runtime(source, main_reset):
    replacements = {
        '    memory_policy.Attach()': "    memory_policy.BindBootImage(m['sysbus.boot'],149773)\n    memory_policy.Attach()",
        "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)":
            "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n"
            "    observer.AddPoint('boot-reset',0x432cb2)\n"
            "    observer.AddPoint('main-reset'," + hex(main_reset) + ")\n"
            "    observer.CaptureCpuContext('boot-reset')\n"
            "    observer.CaptureCpuContext('main-reset')",
        '\n\ntry:\n    import clr,time,json':
            "\n\nboot_points=[]\n"
            "for point in observer.Points:\n"
            "    if str(point.Label) in ('boot-reset','main-reset'):\n"
            "        c=point.Context\n"
            "        boot_points.append(dict(label=str(point.Label),hits=int(point.Hits),first=int(point.FirstSequence),"
            "context=None if c is None else dict(pc=int(c.PC),sp=int(c.SP),vtor=int(c.VectorTableOffset))))\n"
            "with open('/work-output/boot-main-entry.json','w') as f: json.dump(boot_points,f)\n\n"
            "try:\n    import clr,time,json"
    }
    for old, new in replacements.items():
        if source.count(old) != 1:
            raise ValueError('Unexpected boot runtime anchor')
        source = source.replace(old, new)
    return source


def with_pc_observers(source, start, end, image_size):
    if any(type(v) is not int for v in (start, end, image_size)) or start % 2 or end % 2:
        raise ValueError('Observation PCs must be even instruction addresses')
    if start == end or not (BASE <= start < BASE + image_size and BASE <= end < BASE + image_size):
        raise ValueError('Observation PCs must be distinct addresses inside the main image')
    anchor = "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)"
    export = 'boot_points=[]' if 'boot_points=[]' in source else 'main_points=[]'
    if source.count(anchor) != 1 or source.count(export) != 1:
        raise ValueError('Unexpected PC observer runtime anchors')
    added = (anchor + "\n    observer.AddPoint('custom-start'," + hex(start) + ")"
             + "\n    observer.AddPoint('custom-end'," + hex(end) + ")")
    capture = ("custom_points=[]\n"
               "for point in observer.Points:\n"
               "    if str(point.Label) in ('custom-start','custom-end'):\n"
               "        custom_points.append(dict(label=str(point.Label),address=int(point.Address),hits=int(point.Hits),first=int(point.FirstSequence)))\n"
               "with open('/work-output/custom-pc.json','w') as f: json.dump(custom_points,f)\n\n")
    source = source.replace(anchor, added).replace(export, capture + export)
    touch_export = "    File.WriteAllText('/work-output/touch.json',json.dumps(result));Console.WriteLine('BLACKWALL_TOUCH_RUNTIME '+json.dumps(result))"
    if source.count(touch_export) > 1:
        raise ValueError('Unexpected touch observation export')
    if touch_export in source:
        indented = ''.join('    ' + line if line.strip() else line for line in capture.splitlines(keepends=True))
        source = source.replace(touch_export, indented + touch_export)
    return source


def derive_main_runtime(source, main_reset):
    replacements = {
        "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)":
            "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n"
            "    observer.AddPoint('main-reset'," + hex(main_reset) + ")\n"
            "    observer.CaptureCpuContext('main-reset')",
        '\n\ntry:\n    import clr,time,json':
            "\n\nmain_points=[]\n"
            "for point in observer.Points:\n"
            "    if str(point.Label) == 'main-reset':\n"
            "        c=point.Context\n"
            "        main_points.append(dict(label=str(point.Label),hits=int(point.Hits),first=int(point.FirstSequence),"
            "context=None if c is None else dict(pc=int(c.PC),sp=int(c.SP),vtor=int(c.VectorTableOffset))))\n"
            "with open('/work-output/boot-main-entry.json','w') as f: json.dump(main_points,f)\n\n"
            "try:\n    import clr,time,json"
    }
    for old, new in replacements.items():
        if source.count(old) != 1:
            raise ValueError('Unexpected main runtime anchor')
        source = source.replace(old, new)
    return source


def derive_profile(profile, candidate_sha, new_wake, new_forward, fallback_offset=0x7e):
    p = copy.deepcopy(profile)
    if p['wake']['scheduler_call_target'] != OLD_WAKE or p['wake']['hook_fallback'] != OLD_WAKE + 0x7e or p['flow']['forward'] != OLD_FORWARD:
        raise ValueError('Unexpected reference profile anchors')
    p['main_sha256'] = p['wake']['raw_sha256'] = candidate_sha
    p['wake']['scheduler_call_target'] = new_wake
    p['wake']['hook_fallback'] = new_wake + fallback_offset
    p['flow']['forward'] = new_forward
    p['ram_sha256'] = None  # Reference RAM is not a candidate RAM witness.
    return p


def unique_move(reference, candidate, address, length=32):
    offset = address - BASE
    needle = reference[offset:offset + length]
    if len(needle) != length:
        raise ValueError('Reference anchor outside firmware')
    found = candidate.find(needle)
    if found < 0 or candidate.find(needle, found + 1) != -1:
        raise ValueError('Candidate anchor is missing or ambiguous: ' + hex(address))
    return BASE + found


def classify_power_change(devices, proposed):
    if type(proposed) is not int or not 0 <= proposed <= 0xffffffff:
        raise ValueError('Invalid proposed power request')
    allowed = previous = 0
    for device in devices:
        mask, request = device['mask'], device['request']
        if type(mask) is not int or type(request) is not int or mask <= 0 or mask > 0xffffffff or mask & allowed or request & ~mask:
            raise ValueError('Invalid or overlapping power masks')
        allowed |= mask
        previous |= request
    changed = previous ^ proposed
    return {'previous': previous, 'proposed': proposed, 'changed': changed,
            'owners': [d['name'] for d in devices if d['mask'] & changed],
            'unmodeled_bits': proposed & ~allowed}


def partial_failure(exports, scenario, error):
    result = {'frame_valid': False, 'scenario': scenario, 'error': error,
              'failure': 'frame-unavailable', 'stage': 'runtime-not-collected', 'entry': {}, 'guards': []}
    try:
        points = json.loads((exports/'boot-main-entry.json').read_text())
        result['entry'] = {point['label']: point for point in points}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        from frame_comparison import validate_pc_observations
        manifest = json.loads((exports.parent/'experiment-manifest.json').read_text())
        expected = manifest.get('observation_pcs')
        if expected is not None:
            result['custom_pc_observations'] = validate_pc_observations(expected, json.loads((exports/'custom-pc.json').read_text()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        checkpoint = json.loads((exports/'startup-checkpoint.json').read_text())
        if isinstance(checkpoint, dict):
            result['startup_checkpoint'] = checkpoint
    except (OSError, ValueError, TypeError):
        pass
    try:
        touch = json.loads((exports/'touch.json').read_text())
        reply = touch.get('display_reply') or {}
        result['display_reply'] = reply
        result['display_request'] = touch.get('display_request')
        result['app_sync_queue_count'] = touch.get('app_sync_queue_count')
        result['stage'] = ('waiting-for-ui-dispatch' if reply.get('accepted') and not reply.get('ui_dispatch_stopped')
                           else 'frame-collection' if reply.get('ui_dispatch_stopped') else 'input-or-display-request')
        result['guards'] = [g for g in touch.get('guards', []) if g.get('accesses', 0)]
        result['pc'] = touch.get('pc')
        result['power_at_stop'] = touch.get('power_at_stop')
        power_guards = [g for g in result['guards'] if g.get('address') == 0x40021004 and g.get('operation') == 'write']
        if power_guards and isinstance(result['power_at_stop'], dict):
            try:
                result['power_change'] = classify_power_change(result['power_at_stop']['devices'], power_guards[0]['value'])
            except (KeyError, TypeError, ValueError) as exc:
                result['power_analysis_error'] = str(exc)
        if result['guards'] or touch.get('memory_violations', 0):
            result['failure'] = 'model-fault'
        elif touch.get('cfsr', 0) or touch.get('hfsr', 0):
            result['failure'] = 'cpu-fault'
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    if result['failure'] == 'frame-unavailable':
        try:
            with (exports.parent / 'renode.log').open(encoding='utf-8', errors='replace') as log:
                for line in log:
                    marker = 'BLACKWALL_TOUCH_RUNTIME_ERROR '
                    if line.startswith(marker) and line[len(marker):].strip():
                        message = line[len(marker):].strip()[:500]
                        result.update(failure='runtime-error', stage='runtime-initialization',
                                      runtime_error=message, error=message + '; ' + error)
                        break
        except OSError:
            pass
    checkpoint = result.get('startup_checkpoint') or {}
    faults = [checkpoint.get(key) for key in ('cfsr', 'hfsr')]
    if (result['failure'] in ('frame-unavailable', 'runtime-error')
            and all(type(value) is int and 0 <= value <= 0xffffffff for value in faults)
            and any(faults)):
        result['failure'] = 'cpu-fault'
        result['stage'] = 'startup-checkpoint'
    if result['failure'] in ('frame-unavailable', 'runtime-error', 'cpu-fault') and checkpoint.get('lockup') is True:
        result['failure'] = 'cpu-lockup'
        result['stage'] = 'startup-checkpoint'
    return result


def write_failure_report(output, witness, label):
    import html
    details = html.escape(json.dumps(witness, indent=2))
    name = html.escape(label)
    log = '<p><a href="renode.log">Execution log</a></p>' if (output/'renode.log').is_file() else '<p>Execution log not available.</p>'
    page = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>' + name + ' virtual frame failure</title><body style="background:#101113;color:#eee;font:16px system-ui;max-width:960px;margin:40px auto;padding:0 20px">'
            '<h1>' + name + ' — frame not verified</h1><p>The virtual scenario did not establish a valid guest frame.</p>'
            '<h2>Failure evidence</h2><pre style="overflow:auto">' + details + '</pre>'
            + log + '<p>Keep this output private; it can contain firmware and guest memory.</p></body></html>')
    (output/'frame-witness.json').write_text(json.dumps(witness, indent=2)+'\n')
    (output/'index.html').write_text(page, encoding='utf-8')


def frame_offsets(frame, memory):
    if not frame:
        return []
    offsets, cursor = [], 0
    while len(offsets) < 64:
        found = memory.find(frame, cursor)
        if found < 0:
            break
        offsets.append(found)
        cursor = found + 1
    return offsets


def render_html(witness, boot, touch, label='Faceclaw 39'):
    import html
    details = html.escape(json.dumps({'witness': witness, 'boot': boot,
                                     'faults': {k: touch.get(k) for k in ('cfsr', 'hfsr', 'memory_violations')}}, indent=2))
    entry = 'stock 2.4 bootloader reset' if witness.get('scenario') == 'stimulus-driven-boot-reset' else 'main reset'
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>' + html.escape(label) + ' virtual frame</title><body style="background:#101113;color:#eee;font:16px system-ui;max-width:960px;margin:40px auto;padding:0 20px">'
            '<h1>' + html.escape(label) + ' — virtual frame</h1><p>Experimental ' + entry + ' with virtual touch and UART replies; '
            'the scenario changes the emulator performance rate. This does not establish physical compatibility.</p>'
            '<img src="screen.png" alt="Guest framebuffer" style="max-width:100%;image-rendering:pixelated;background:black">'
            '<h2>Evidence</h2><pre style="overflow:auto">' + details + '</pre></body></html>')


def prepare(reference_path, candidate_path, patch_path, output, boot_path=None, shared_iom=False, variant='faceclaw39', source_path=None, display_wait_ms=100, startup_wait_seconds=120, observe_pc=None, observe_after_pc=None, renode_image=None, image_platform=None, baseline_path=None):
    from faceclaw_main import ROOT, MODEL, COMPONENTS, IMAGE
    from compare_firmware_anchors import profile_anchors
    if variant in ('faceclaw38', 'reference-candidate'):
        candidate_sha, patch_output_sha = REF_SHA, None
        wake_offsets = {offset: offset for offset in (0, 0x14, 0x74, 0x7e, 0x8e)}
        checked_offsets = tuple(wake_offsets)
    elif variant in ('faceclaw39', 'faceclaw39-candidate'):
        candidate_sha, patch_output_sha = CANDIDATE_SHA, PATCH_OUTPUT_SHA
        wake_offsets = {offset: offset for offset in (0, 0x14, 0x74, 0x7e, 0x8e)}
        checked_offsets = tuple(wake_offsets)
    elif variant == 'glassly':
        from audit_glassly_wake import audit, MAIN_SHA
        if source_path is None:
            raise ValueError('Glassly requires its pinned source checkout')
        audit(Path(candidate_path), Path(source_path))
        candidate_sha, patch_output_sha = MAIN_SHA, 'e6040ddfdebeb662f830aa974f45ff673491eeeabdab5c08a64d4c6be8907d1b'
        wake_offsets = {0:0, 0x14:0x14, 0x74:0x62, 0x7e:0x6c, 0x8e:0x7c}
        checked_offsets = (0, 0x14)
    else:
        raise ValueError('Unknown research variant')
    reference, candidate = Path(reference_path).read_bytes(), Path(candidate_path).read_bytes()
    if sha(reference) != REF_SHA:
        raise ValueError('Exact reviewed reference image required')
    if baseline_path is not None and variant != 'faceclaw39-candidate':
        raise ValueError('Baseline is only supported for Faceclaw 39 candidates')
    if variant == 'faceclaw39-candidate':
        if baseline_path is None:
            raise ValueError('Exact reviewed Faceclaw 39 baseline required')
        baseline = Path(baseline_path).read_bytes()
        if sha(baseline) != CANDIDATE_SHA:
            raise ValueError('Exact reviewed Faceclaw 39 baseline required')
        validate_reference_candidate(baseline, candidate)
        candidate_sha = sha(candidate)
    elif variant == 'reference-candidate':
        validate_reference_candidate(reference, candidate)
        candidate_sha = sha(candidate)
    elif sha(candidate) != candidate_sha:
        raise ValueError('Exact reviewed candidate image required')
    source_patch_sha = validate_patch(variant, candidate, patch_path, patch_output_sha)
    components = {}
    for name, expected in COMPONENTS.items():
        data = (MODEL / name).read_bytes()
        if sha(data) != expected:
            raise ValueError('Reference model hash mismatch: ' + name)
        components[name] = data
    profile = json.loads(components['touch-profile.json'])
    if profile['main_sha256'] != REF_SHA:
        raise ValueError('Reference profile hash mismatch')
    new_wake = unique_move(reference, candidate, OLD_WAKE)
    new_forward = unique_move(reference, candidate, OLD_FORWARD)
    for offset in checked_offsets:
        a, b = OLD_WAKE - BASE + offset, new_wake - BASE + offset
        if reference[a:a+16] != candidate[b:b+16] or candidate.count(reference[a:a+16]) != 1:
            raise ValueError('Candidate wake observation window is not uniquely verified')
    moved = {'wake.scheduler_call_target', 'wake.hook_fallback', 'flow.forward'}
    for name, address in profile_anchors(profile, len(reference)).items():
        if name in moved or name == 'ui.parser_boundary':
            continue
        offset = (address & ~1) - BASE
        if reference[offset:offset+32] != candidate[offset:offset+32]:
            raise ValueError('Candidate anchor differs: ' + name)
    runtime = derive_runtime(components['run.py'].decode(), len(candidate), new_wake, wake_offsets)
    runtime = with_display_wait(runtime, display_wait_ms)
    runtime = with_startup_checkpoint(runtime, startup_wait_seconds)
    guard_before = "item=m['sysbus.'+name];guards.append(dict(name=name,accesses=int(item.AccessCount),address=int(item.LastAddress)))"
    guard_after = "item=m['sysbus.'+name];guards.append(dict(name=name,accesses=int(item.AccessCount),address=int(item.LastAddress),operation=str(item.LastOperation),value=int(item.LastValue),width=int(item.LastWidth)))"
    if runtime.count(guard_before) != 1:
        raise ValueError('Unexpected guard-report anchor')
    runtime = runtime.replace(guard_before,guard_after)
    register_anchor = "    result['release']=dict("
    if runtime.count(register_anchor) != 1:
        raise ValueError('Unexpected register-report anchor')
    power_observation = ("    result['registers']=registers()\n"
        "    power_devices=[]\n"
        "    def note_power(name,unit,mask):\n"
        "        if unit is not None: power_devices.append(dict(name=name,mask=int(mask),request=int(unit.RequestWord),status=int(unit.StatusWord),phase=str(unit.Phase)))\n"
        "    note_power('gpu',g.GpuPower,0x40000)\n"
        "    note_power('adc',g.AdcPower,0x2000)\n"
        "    for module in g.UartPowers.Keys: note_power('uart'+str(module),g.UartPowers[module],g.UartPowers[module].Mask)\n"
        "    for module in g.IomPowers.Keys: note_power('iom'+str(module),g.IomPowers[module],g.IomPowers[module].Mask)\n"
        "    for name in ('Mspi0Power','Mspi1Power','OtpPower','CryptoPower'):\n"
        "        unit=getattr(g,name)\n"
        "        if unit is not None: note_power(name,unit,unit.Mask)\n"
        "    result['power_at_stop']=dict(devices=power_devices,buck_phase=str(g.BuckResponsePhase),adc_calibration=int(g.AdcCalibrationControl.Value),adc_scan_count=int(g.AdcScan.Count),adc_enabled=bool(g.AdcDisabledConfig.Enabled),adc_trigger_phase=str(g.AdcInternalTrigger.Phase))\n")
    runtime = runtime.replace(register_anchor,power_observation+register_anchor)
    derived = derive_profile(profile, candidate_sha, new_wake, new_forward, wake_offsets[0x7e])
    if shared_iom and boot_path is None:
        raise ValueError('Shared IOM experiment requires the reviewed boot fixture')
    boot = None
    if boot_path is not None:
        from generic_main_probe import apply_boot_fixture
        boot = Path(boot_path).read_bytes()
        if len(boot) != 149773 or sha(boot) != 'ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665':
            raise ValueError('Exact reviewed stock 2.4 boot image required')
        stock_profile = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())
        stock_spec = stock_profile['components']['strict.cs']
        stock = (ROOT/stock_spec['path']).read_bytes()
        if sha(stock) != stock_spec['sha256']:
            raise ValueError('Stock boot model hash mismatch')
        strict, board = apply_boot_fixture(stock.decode(), components['board.repl'].decode(), stock.decode())
        if shared_iom:
            from iom_shared_power_model import compose, board_profile
            strict, board = compose(strict), board_profile(board)
        components['strict.cs'], components['board.repl'] = strict.encode(), board.encode()
        old = b'cpu VectorTableOffset 0x438000'
        new = b'sysbus LoadBinary @/work/boot.bin 0x410000\ncpu VectorTableOffset 0x410000'
        if components['probe.resc'].count(old) != 1:
            raise ValueError('Unexpected reference reset script')
        components['probe.resc'] = components['probe.resc'].replace(old,new)
        runtime = derive_boot_runtime(runtime, 0x601a3e)
    else:
        from generic_main_probe import apply_observer_fixture
        stock_profile = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())
        stock_spec = stock_profile['components']['strict.cs']
        stock = (ROOT/stock_spec['path']).read_bytes()
        if sha(stock) != stock_spec['sha256']:
            raise ValueError('Stock observer model hash mismatch')
        components['strict.cs'] = apply_observer_fixture(components['strict.cs'].decode(), stock.decode()).encode()
        runtime = derive_main_runtime(runtime, 0x601a3e)
    if (observe_pc is None) != (observe_after_pc is None):
        raise ValueError('Both observation PCs are required')
    if observe_pc is not None:
        runtime = with_pc_observers(runtime, observe_pc, observe_after_pc, len(candidate))
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new private directory')
    output.mkdir(mode=0o700, parents=True)
    (output/'exports').mkdir(mode=0o700)
    for name, data in components.items():
        if name not in ('run.py', 'touch-profile.json'):
            (output/name).write_bytes(data)
    (output/'run.py').write_text(runtime)
    (output/'touch-profile.json').write_text(json.dumps(derived, indent=2)+'\n')
    (output/'main.bin').write_bytes(candidate)
    if boot is not None:
        (output/'boot.bin').write_bytes(boot)
    (output/'sram-fill.bin').write_bytes(b'\xa5'*3670016)
    (output/'itcm-fill.bin').write_bytes(b'\xa5'*262144)
    manifest = {'reference_sha256': REF_SHA, 'candidate_sha256': candidate_sha, 'baseline_sha256': CANDIDATE_SHA if variant == 'faceclaw39-candidate' else None, 'variant': variant, 'wake_offsets': wake_offsets, 'display_wait_ms': display_wait_ms,
                'startup_wait_seconds': startup_wait_seconds, 'observation_pcs': [observe_pc, observe_after_pc] if observe_pc is not None else None, 'source_patch_sha256': source_patch_sha, 'source_patch_output_sha256': patch_output_sha,
                'new_wake': new_wake, 'new_forward': new_forward, 'runtime_sha256': sha(runtime.encode()),
                'profile_sha256': sha((output/'touch-profile.json').read_bytes()), 'renode_image': renode_image or IMAGE,
                'renode_image_source': 'pinned-default' if not renode_image or renode_image == IMAGE else 'explicit-unreviewed',
                'renode_image_platform': image_platform,
                'boot_sha256': sha(boot) if boot is not None else None, 'experimental_shared_iom': shared_iom,
                'model_sha256': {n: sha(components[n]) for n in ('strict.cs','board.repl','probe.resc')},
                'warning': 'Experimental source-checked fixture; static checks do not establish runtime compatibility.'}
    (output/'experiment-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return output


def main():
    from faceclaw_main import IMAGE, valid_result, frame_png
    from run_renode_m55_probe import execute
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference', required=True, type=Path)
    p.add_argument('--baseline', type=Path, help='Exact reviewed Faceclaw 39 baseline for a derived candidate')
    p.add_argument('--candidate', required=True, type=Path)
    p.add_argument('--patch-json', type=Path, help='Pinned patch manifest required for Faceclaw 39 and Glassly')
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--boot-image', type=Path, help='Optional exact stock 2.4 boot image')
    p.add_argument('--shared-iom', action='store_true', help='Use experimental shared IOM power model with boot fixture')
    p.add_argument('--variant', choices=('faceclaw38', 'faceclaw39', 'faceclaw39-candidate', 'glassly', 'reference-candidate'), default='faceclaw39')
    p.add_argument('--source', type=Path, help='Pinned source checkout required for Glassly')
    p.add_argument('--display-wait-ms', type=int, default=100, help='Maximum virtual milliseconds to observe UI dispatch after reply (100-1000)')
    p.add_argument('--startup-wait-seconds', type=int, default=120, help='Maximum host seconds to wait for the modeled startup hold (1-600)')
    p.add_argument('--observe-pc', type=lambda value: int(value, 0), help='Optional first main-code instruction address')
    p.add_argument('--observe-after-pc', type=lambda value: int(value, 0), help='Optional later main-code instruction address')
    p.add_argument('--renode-image', help='Explicit full local Docker image SHA-256 ID')
    a = p.parse_args()
    selected = a.renode_image or IMAGE
    platform = None
    if a.renode_image is not None:
        import re
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', a.renode_image):
            raise ValueError('Renode image must be an immutable full sha256 image ID')
        if selected != IMAGE:
            from generic_main_probe import inspect_renode_image
            platform = inspect_renode_image(selected)
    output = prepare(a.reference, a.candidate, a.patch_json, a.output, a.boot_image, a.shared_iom, a.variant, a.source, a.display_wait_ms, a.startup_wait_seconds, a.observe_pc, a.observe_after_pc, selected, platform, a.baseline)
    command = ['docker','run','--rm','--network','none','--memory','768m','--cpus','1','--pids-limit','128',
               '--cap-drop','ALL','--security-opt','no-new-privileges','--mount',f'type=bind,source={output},target=/work,readonly',
               '--mount',f'type=bind,source={output / "exports"},target=/work-output',selected,
               '--disable-gui','--console','-p','-e','quit','/work/probe.resc']
    exports=output/'exports'
    label = {'glassly': 'Glassly', 'faceclaw38': 'Faceclaw 38', 'faceclaw39': 'Faceclaw 39', 'faceclaw39-candidate': 'Faceclaw 39 candidate', 'reference-candidate': 'Reference-family candidate'}[a.variant]
    scenario = 'stimulus-driven-boot-reset' if a.boot_image is not None else 'stimulus-driven-main-reset'
    try:
        execute(command, output, 'renode', timeout=a.startup_wait_seconds + 300, stream=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        witness = partial_failure(exports, scenario, str(error))
        witness['failure'] = 'host-timeout' if isinstance(error, subprocess.TimeoutExpired) else 'runner-error'
        witness['stage'] = 'emulator-execution'
        write_failure_report(output, witness, label)
        print(json.dumps({'frame_valid':False, 'output':str(output), 'scenario':scenario, 'report':str(output/'index.html')}))
        raise SystemExit(1)
    try:
        boot=json.loads((exports/'family-boot.json').read_text())
        touch=json.loads((exports/'touch.json').read_text())
        frame=(exports/'family-screen.bin').read_bytes()
        offsets=frame_offsets(frame,(exports/'touch-sram.bin').read_bytes())
        expected_sha = CANDIDATE_SHA if a.variant == 'faceclaw39' else json.loads((output/'experiment-manifest.json').read_text())['candidate_sha256']
        image_unchanged=sha((output/'main.bin').read_bytes()) == expected_sha
        points = json.loads((exports/'boot-main-entry.json').read_text())
        entry_valid = valid_entry_context(points, (output/'main.bin').read_bytes(),
                                          (output/'boot.bin').read_bytes() if a.boot_image is not None else None)
        entry = {point['label']: point for point in points
                 if isinstance(point, dict) and 'label' in point} if isinstance(points, list) else {}
        if a.boot_image is not None:
            entry_valid = (entry_valid and sha((output/'boot.bin').read_bytes()) ==
                           'ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665')
        valid=valid_result(boot,touch,frame) and bool(offsets) and image_unchanged and entry_valid
        witness={'frame_valid':valid, 'frame_sha256':sha(frame), 'guest_sram_offsets':offsets, 'variant':a.variant,
                 'main_unchanged':image_unchanged, 'entry':entry,
                 'scenario':'stimulus-driven-boot-reset' if a.boot_image is not None else 'stimulus-driven-main-reset'}
        if not valid:
            witness.update(failure='frame-validation-failed', stage='frame-validation',
                           validation={'guest_sram_match': bool(offsets), 'main_unchanged': image_unchanged,
                                       'entry_valid': entry_valid, 'frame_and_device_checks': bool(valid_result(boot,touch,frame))})
        if valid:
            (output/'screen.png').write_bytes(frame_png(frame))
            (output/'index.html').write_text(render_html(witness,boot,touch, label), encoding='utf-8')
    except (OSError, ValueError, KeyError, struct.error) as error:
        valid=False
        scenario='stimulus-driven-boot-reset' if a.boot_image is not None else 'stimulus-driven-main-reset'
        witness=partial_failure(exports, scenario, str(error))
        (output/'collection-error.txt').write_text(str(error)+'\n')
    if not valid:
        write_failure_report(output, witness, label)
    (output/'frame-witness.json').write_text(json.dumps(witness,indent=2)+'\n')
    print(json.dumps({'frame_valid':valid,'output':str(output),'scenario':scenario,'report':str(output/'index.html')}))
    if not valid:
        raise SystemExit(1)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, RuntimeError) as exc:
        print('Blackwall frame:', exc, file=sys.stderr)
        raise SystemExit(2)
