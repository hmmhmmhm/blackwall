"""Inspect a small set of shared-board code anchors without executing firmware."""
import re
import json
from generic_main_probe import MAIN_BASE, inspect_image
from board_anchor_audit import verified_image_bytes
from faceclaw_main import ROOT

# These are only four of the assumptions in the experimental fixture. A match
# does not establish control flow, stack state, ABI, or physical behavior.
SIGNATURES = (
    ('mspi0-retention-read', 'd1f8b012c5f8b818696810eb0131d1f81411', 0),
    ('normal-sleep-flush', '0068c046c04630bfbff36f8f5046c0b2', 0),
    ('retention-store', '51ea00119df8020001437e480160002001b07047', 12),
    ('retention-return', '02208df800006a4600210020', 0),
)


def marker_setter_patterns(base_fixture=None, *, imu_bootstrap=False):
    """Read the verified model's masks; do not duplicate firmware bytes."""
    from shared_board import assemble
    from imu_base_template import hydrate_board
    spec = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text())['components']['board.repl']
    board = (ROOT / spec['path']).read_bytes()
    if not imu_bootstrap:
        board = hydrate_board(board, spec['sha256'], base_fixture)
    strict, _ = assemble((ROOT / 'models/stock24/strict.cs').read_bytes(), board, imu_bootstrap=imu_bootstrap)
    text = strict.decode('utf-8')
    start = text.index('private bool MatchesMarkerSetter(uint pc)')
    end = text.index('\n        private ', start + 1)
    section = text[start:end]
    match = re.search(r'byte\[\]\[\] patterns\s*=\s*\{(.*?)\};\s*byte\[\]\[\] masks\s*=\s*\{(.*?)\};', section, re.S)
    if not match:
        raise ValueError('Unexpected marker-setter signature layout')
    def arrays(block):
        return [bytes(int(n, 16) for n in re.findall(r'0x([0-9a-fA-F]{2})', row))
                for row in re.findall(r'new byte\[\]\{([^}]+)\}', block)]
    patterns, masks = arrays(match.group(1)), arrays(match.group(2))
    if len(patterns) != 3 or len(masks) != 3 or any(len(v) != 32 for v in patterns + masks):
        raise ValueError('Unexpected marker-setter signature size')
    if any(not any(mask) or any(v not in (0, 255) for v in mask) for mask in masks):
        raise ValueError('Unexpected marker-setter mask')
    return list(zip(patterns, masks))


def marker_setter_matches(data, patterns):
    results = []
    for index, (pattern, mask) in enumerate(patterns):
        runs = list(re.finditer(b'\xff+', mask))
        if len(pattern) != 32 or len(mask) != 32 or not runs or any(v not in (0, 255) for v in mask):
            raise ValueError('Invalid marker-setter signature')
        anchor = max(runs, key=lambda x: x.end() - x.start())
        fragment = pattern[anchor.start():anchor.end()]
        pos, count, addresses = data.find(fragment), 0, []
        while pos != -1:
            start = pos - anchor.start()
            if (start >= 0 and start + 32 <= len(data) and (MAIN_BASE + start) % 2 == 0
                    and all(not mask[i] or data[start+i] == pattern[i] for i in range(32))):
                count += 1
                if len(addresses) < 8:
                    addresses.append(hex(MAIN_BASE + start))
            pos = data.find(fragment, pos + 1)
        results.append({'index': index, 'status': 'missing' if count == 0 else 'unique-aligned-match' if count == 1 else 'ambiguous',
                        'aligned_count': count, 'addresses': addresses, 'addresses_truncated': count > len(addresses)})
    return {'patterns': results, 'executed': False,
            'limitation': 'Static masked byte matches do not prove the access occurs or required CPU registers match.'}


def retention_call(data, rows):
    by_name = {row['name']: row for row in rows}
    store = by_name['retention-store']
    caller = by_name['retention-return']
    if store['aligned_count'] != 1 or caller['aligned_count'] != 1:
        return {'status': 'unavailable', 'reason': 'store and return must each have one aligned match'}
    store_pc = int(store['addresses'][0], 16)
    return_pc = int(caller['addresses'][0], 16)
    offset = return_pc - MAIN_BASE
    if offset < 4 or store_pc < MAIN_BASE + 0x36:
        return {'status': 'unavailable', 'reason': 'call or function entry is outside the main image'}
    first = int.from_bytes(data[offset-4:offset-2], 'little')
    second = int.from_bytes(data[offset-2:offset], 'little')
    if first & 0xf800 != 0xf000 or second & 0xd000 != 0xd000:
        return {'status': 'not-thumb-bl'}
    sign = (first >> 10) & 1
    i1 = 1 ^ (((second >> 13) & 1) ^ sign)
    i2 = 1 ^ (((second >> 11) & 1) ^ sign)
    displacement = (sign << 24) | (i1 << 23) | (i2 << 22) | ((first & 0x3ff) << 12) | ((second & 0x7ff) << 1)
    if sign:
        displacement -= 1 << 25
    target = (return_pc + displacement) & 0xffffffff
    expected = store_pc - 0x36
    return {'status': 'target-matches-store-function' if target == expected else 'target-differs',
            'target': hex(target), 'expected_target': hex(expected)}


def assess(data):
    rows = []
    for name, encoded, pc_offset in SIGNATURES:
        pattern = bytes.fromhex(encoded)
        addresses = []
        count = 0
        pos = data.find(pattern)
        while pos != -1:
            address = MAIN_BASE + pos + pc_offset
            if address % 2 == 0:
                count += 1
                if len(addresses) < 8:
                    addresses.append(hex(address))
            pos = data.find(pattern, pos + 1)
        rows.append({'name': name,
                     'status': 'missing' if count == 0 else 'unique-aligned-match' if count == 1 else 'ambiguous',
                     'aligned_count': count, 'addresses': addresses,
                     'addresses_truncated': count > len(addresses)})
    return {'executed': False, 'compatibility': 'unknown', 'signatures': rows,
            'retention_call': retention_call(data, rows),
            'limitations': ['Only selected static signatures are inspected; other model assumptions are not covered.',
                            'Matching bytes do not prove execution path, ABI, hardware behavior, or boot compatibility.',
                            'Existing fixed-PC paths may not require matching signatures.']}


def inspect(path, offset=0, base_fixture=None, *, imu_bootstrap=False):
    info = inspect_image(path, offset=offset)
    data = verified_image_bytes(path, info)
    result = assess(data)
    result['marker_setter'] = marker_setter_matches(data, marker_setter_patterns(base_fixture, imu_bootstrap=imu_bootstrap))
    result['main_sha256'] = info['sha256']
    result['source_sha256'] = info['source_sha256']
    result['offset'] = offset
    return result
