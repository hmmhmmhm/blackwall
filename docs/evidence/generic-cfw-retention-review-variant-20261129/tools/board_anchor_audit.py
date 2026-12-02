"""Compare board-configured PC windows against a hash-pinned reference image.

This is static evidence only. A match cannot establish ABI or boot compatibility.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from generic_main_probe import MAIN_BASE, MAIN_CAPACITY, apply_stock23_variant, inspect_image, read_bounded_image
from faceclaw_main import COMPONENTS, MODEL, ROOT

REFERENCE_SHA = {
    'faceclaw38': '4118af85ebb8e634493a61a3ce4a62ae37451e17cea6d0b8b08465f29538dd8f',
    'stock23': 'fffbf74b3439bf0e4752fb620a7990d0a133898c54f6fb08005ea6b7029655c5',
    'stock24': 'df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a',
    'shared-experimental': 'df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a',
}


def board_pcs(board, image_size):
    result = {}
    for key, value in re.findall(r'^\s*([A-Za-z][A-Za-z0-9_]*Pc):\s*(0x[0-9a-fA-F]+)\s*$', board, re.MULTILINE):
        address = int(value, 16)
        if MAIN_BASE <= address < MAIN_BASE + image_size:
            result.setdefault(key, []).append(address)
    return result


def compare_windows(reference, candidate, pcs, window=32):
    if type(window) is not int or not 8 <= window <= 128:
        raise ValueError('Window must be 8..128 bytes')
    result = []
    for key, addresses in pcs.items():
        for address in addresses:
            offset = address - MAIN_BASE
            if offset < 0 or offset + window > len(reference):
                raise ValueError('Board reference PC is outside its source image')
            status = ('outside-candidate' if offset + window > len(candidate) else
                      'same-offset' if reference[offset:offset+window] == candidate[offset:offset+window] else 'different')
            result.append({'property': key, 'address': hex(address), 'status': status})
    return result


def summarize_image_changes(reference, candidate):
    """Describe changed payload ranges without including firmware bytes."""
    ranges, total, changed, start = [], 0, 0, None

    def add(kind, offset, length):
        nonlocal total
        total += 1
        item = {'kind': kind, 'offset': hex(offset),
                'address': hex(MAIN_BASE + offset), 'length': length}
        if len(ranges) < 64:
            ranges.append(item)
        elif kind in ('added', 'removed'):
            # Retain the tail extent even when earlier changed ranges fill the list.
            ranges[-1] = item

    for offset, (left, right) in enumerate(zip(reference, candidate)):
        if left != right:
            changed += 1
            if start is None:
                start = offset
        elif start is not None:
            add('changed', start, offset - start)
            start = None
    common = min(len(reference), len(candidate))
    if start is not None:
        add('changed', start, common - start)
    added = max(0, len(candidate) - common)
    removed = max(0, len(reference) - common)
    if added:
        add('added', common, added)
    if removed:
        add('removed', common, removed)
    return {'changed_bytes': changed, 'added_bytes': added, 'removed_bytes': removed,
            'ranges_total': total, 'ranges': ranges, 'ranges_truncated': total > len(ranges)}


def verified_image_bytes(path, info):
    offset = info['offset']
    data = read_bounded_image(path, MAIN_CAPACITY + offset, 'Main image exceeds the mapped main region')
    if hashlib.sha256(data).hexdigest() != info['source_sha256']:
        raise ValueError('Main input changed during board inspection')
    payload = data[offset:]
    if hashlib.sha256(payload).hexdigest() != info['sha256']:
        raise ValueError('Main payload changed during board inspection')
    return payload


def audit(board, reference_path, candidate_path, offset=0, base_fixture=None):
    if board not in REFERENCE_SHA:
        raise ValueError('Unknown board')
    ref_info = inspect_image(reference_path)
    if ref_info['sha256'] != REFERENCE_SHA[board]:
        raise ValueError('Reference image does not match the selected board baseline')
    info = inspect_image(candidate_path, offset)
    if board in ('stock24', 'shared-experimental'):
        component = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())['components']['board.repl']
        board_data = (ROOT/component['path']).read_bytes()
        expected = component['sha256']
    else:
        board_data = (MODEL/'board.repl').read_bytes()
        expected = COMPONENTS['board.repl']
    from imu_base_template import hydrate_board
    board_data = hydrate_board(board_data, expected, base_fixture)
    if board == 'shared-experimental':
        from shared_board import assemble
        component = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())['components']['strict.cs']
        strict = (ROOT/component['path']).read_bytes()
        if hashlib.sha256(strict).hexdigest() != component['sha256']:
            raise ValueError('Strict model hash mismatch')
        _, board_data = assemble(strict, board_data)
    model = board_data.decode()
    if board == 'stock23':
        model = apply_stock23_variant(model)
    reference = verified_image_bytes(reference_path, ref_info)
    candidate = verified_image_bytes(candidate_path, info)
    pcs = board_pcs(model, len(reference))
    if not pcs:
        raise ValueError('No board PC properties found in reference mapping')
    rows = compare_windows(reference, candidate, pcs)
    counts = {name: sum(row['status'] == name for row in rows) for name in ('same-offset', 'different', 'outside-candidate')}
    return {'board': board, 'board_sha256': hashlib.sha256(model.encode()).hexdigest(),
            'reference_sha256': ref_info['sha256'], 'candidate_sha256': info['sha256'], 'source_sha256': info['source_sha256'],
            'offset': offset, 'window_bytes': 32, 'counts': counts, 'windows': rows,
            'image_changes': summarize_image_changes(reference, candidate),
            'compatibility': 'unknown', 'executed': False,
            'limitations': ['Static configured PC properties only; model code, runtime observer, RAM bindings and unlisted assumptions are not audited.',
                            'Same bytes do not prove ABI or boot compatibility; a difference does not alone prove incompatibility.',
                            'PCs outside the main image, including bootloader addresses, are not included.']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--board', choices=tuple(REFERENCE_SHA), required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--main-image', type=Path, required=True)
    p.add_argument('--main-offset', type=lambda value: int(value, 0), default=0)
    p.add_argument('--imu-base-fixture', type=Path, help='Exact base fixture for a redacted board template')
    a = p.parse_args()
    if a.imu_base_fixture is not None:
        from imu_base_template import read_base_fixture
        result = audit(a.board, a.reference, a.main_image, a.main_offset, base_fixture=read_base_fixture(a.imu_base_fixture))
    else:
        result = audit(a.board, a.reference, a.main_image, a.main_offset)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
