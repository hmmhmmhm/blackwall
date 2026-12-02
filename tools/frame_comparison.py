"""Compare retained virtual frame runs using explicit configuration evidence."""
import copy
import hashlib
import html
import json
from pathlib import Path

from faceclaw_main import ROOT, frame_png
from frame_workbench import build_model, verify_entries

KEYS = ('scenario', 'renode_image', 'runtime_sha256', 'model_sha256', 'boot_sha256',
        'experimental_shared_iom', 'display_wait_ms', 'startup_wait_seconds', 'profile')
OPTIONAL_NULL = {'boot_sha256'}


def normalized_profile(profile):
    p = copy.deepcopy(profile)
    if not isinstance(p, dict) or not isinstance(p.get('wake'), dict):
        raise ValueError('Invalid frame profile')
    p.pop('main_sha256', None)
    p['wake'].pop('raw_sha256', None)
    return p


def compare_conditions(left, right):
    differences = []
    for key in KEYS:
        if key not in left or key not in right or (key not in OPTIONAL_NULL and (left[key] is None or right[key] is None)):
            differences.append(key)
            continue
        a, b = left[key], right[key]
        if key == 'profile':
            a, b = normalized_profile(a), normalized_profile(b)
        if a != b:
            differences.append(key)
    return differences


def compare_pixels(left, right):
    if left is None or right is None:
        return None
    if len(left) != len(right):
        raise ValueError('Frame dimensions differ')
    return {'pixels': len(left), 'different_pixels': sum(a != b for a, b in zip(left, right)),
            'same_bytes': left == right}


def difference_mask(left, right):
    if left is None or right is None:
        return None
    if len(left) != len(right):
        raise ValueError('Frame dimensions differ')
    return bytes(15 if a != b else 0 for a, b in zip(left, right))


def validate_pc_observations(expected, records):
    if expected is None:
        return None
    if (not isinstance(expected, list) or len(expected) != 2 or
            any(type(value) is not int for value in expected) or not isinstance(records, list) or len(records) != 2):
        raise ValueError('Invalid custom PC observation metadata')
    if any(not isinstance(point, dict) for point in records):
        raise ValueError('Invalid custom PC observation records')
    points = {point.get('label'): point for point in records}
    if set(points) != {'custom-start', 'custom-end'}:
        raise ValueError('Missing custom PC observation records')
    start, end = points['custom-start'], points['custom-end']
    for point, address in ((start, expected[0]), (end, expected[1])):
        if (point.get('address') != address or type(point.get('hits')) is not int or point['hits'] < 0 or
                type(point.get('first')) is not int or point['first'] < 0):
            raise ValueError('Custom PC observation does not match configuration')
    return {'start': start, 'end': end, 'ordered': start['hits'] > 0 and end['hits'] > 0 and 0 < start['first'] < end['first']}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_capture(path):
    root = Path(path).expanduser().resolve()
    manifest = json.loads((root/'experiment-manifest.json').read_text())
    witness = json.loads((root/'frame-witness.json').read_text())
    if witness.get('scenario') == 'stimulus-driven-boot-reset' and not manifest.get('boot_sha256'):
        raise ValueError('Boot-reset capture has no boot image identity')
    profile_data = (root/'touch-profile.json').read_bytes()
    if digest(profile_data) != manifest.get('profile_sha256'):
        raise ValueError('Frame profile hash mismatch')
    profile = json.loads(profile_data)
    if profile.get('main_sha256') != manifest.get('candidate_sha256') or profile.get('wake', {}).get('raw_sha256') != manifest.get('candidate_sha256'):
        raise ValueError('Frame profile input identity mismatch')
    for filename, expected in [('run.py', manifest.get('runtime_sha256'))] + list((manifest.get('model_sha256') or {}).items()):
        if filename not in ('run.py', 'strict.cs', 'board.repl', 'probe.resc') or digest((root/filename).read_bytes()) != expected:
            raise ValueError('Frame runtime or model hash mismatch')
    if set(manifest.get('model_sha256') or {}) != {'strict.cs', 'board.repl', 'probe.resc'}:
        raise ValueError('Incomplete frame model identity')
    exports = root/'exports'
    def optional(name):
        path=exports/name
        return json.loads(path.read_text()) if path.is_file() else {}
    touch, boot = optional('touch.json'), optional('family-boot.json')
    records=optional('boot-main-entry.json')
    verify_entries(witness, records if isinstance(records,list) else [])
    frame=(exports/'family-screen.bin').read_bytes() if witness.get('frame_valid') is True else None
    memory=(exports/'touch-sram.bin').read_bytes() if frame is not None else None
    model=build_model(witness,manifest,touch,boot,frame,memory)
    conditions = {key: manifest.get(key) for key in KEYS if key not in ('scenario','profile') and key in manifest}
    conditions.update(scenario=witness.get('scenario'), profile=profile)
    custom = validate_pc_observations(manifest.get('observation_pcs'), optional('custom-pc.json'))
    summary={'main_sha256':manifest.get('candidate_sha256'),'boot_sha256':manifest.get('boot_sha256'),
             'frame_valid':model['passed'],'frame_sha256':witness.get('frame_sha256'),
             'entry':witness.get('entry'),'custom_pc_observations':custom,'virtual_ticks':boot.get('ticks'),
             'touch_accepted':(touch.get('injected') or {}).get('accepted'),
             'display_reply_accepted':(touch.get('display_reply') or {}).get('accepted')}
    return conditions, summary, frame


def evaluate_expectation(expected, conditions_match, pixels):
    if expected not in ('equal', 'different'):
        raise ValueError('Expected frame outcome must be equal or different')
    if not conditions_match:
        status = 'incomparable'
    elif pixels is None:
        status = 'frame-unavailable'
    else:
        different = pixels['different_pixels'] > 0
        status = 'passed' if different == (expected == 'different') else 'failed'
    return {'expected': expected, 'status': status}


def compare(left, right, output, expected=None):
    a, sa, fa = load_capture(left); b, sb, fb = load_capture(right)
    differences=compare_conditions(a,b)
    result={'conditions_match':not differences,'different_conditions':differences,'left':sa,'right':sb,
            'pixels':compare_pixels(fa,fb),
            'limitations':['Only declared settings and validated artifacts are compared; timing and unmodeled state may differ.',
                           'Matching conditions or pixels do not prove causal equivalence or physical-device compatibility.',
                           'Captured frames are final observed buffers, not necessarily first draw times.']}
    if expected is not None:
        result['expectation'] = evaluate_expectation(expected, result['conditions_match'], result['pixels'])
    output=Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    output.mkdir(mode=0o700,parents=True)
    for name,frame in (('left',fa),('right',fb)):
        if frame is not None:(output/(name+'.png')).write_bytes(frame_png(frame))
    mask = difference_mask(fa, fb)
    if mask is not None:
        (output/'difference.png').write_bytes(frame_png(mask))
    (output/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    images=''.join('<figure><img src="'+name+'.png" alt="'+name+' frame"><figcaption>'+name+'</figcaption></figure>' for name,frame in (('left',fa),('right',fb)) if frame is not None)
    if mask is not None:
        images += '<figure><img src="difference.png" alt="Pixel difference mask"><figcaption>Difference: white marks changed pixels</figcaption></figure>'
    warning='Declared conditions match' if not differences else 'Conditions differ; do not attribute differences solely to firmware'
    (output/'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Frame comparison</title>'
        '<style>*{box-sizing:border-box}body{background:#101113;color:#eee;font:16px system-ui;margin:0;padding:clamp(16px,3vw,40px)}'
        '.frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:16px}'
        'figure{margin:0;min-width:0}img{display:block;max-width:100%;height:auto;image-rendering:pixelated}figcaption{padding:8px 0}'
        'pre{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%}</style><body><h1>Frame comparison</h1><p>'
        +html.escape(warning)+'</p><div class="frames">'+images+'</div><pre>'+html.escape(json.dumps(result,indent=2))+'</pre></body></html>')
    return output/'index.html'
