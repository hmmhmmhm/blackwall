"""Compare source-checked byte windows without exposing firmware bytes.

Matches are static hints only, not evidence of equivalent execution or ABI.
"""
import argparse
import hashlib
import json
from pathlib import Path

BASE = 0x438000
MAX_MATCHES = 64


def compare(reference, candidate, offset, window=32):
    if type(offset) is not int or type(window) is not int or window < 8 or offset < 0 or offset + window > len(reference):
        raise ValueError('Reference anchor window is outside the input')
    needle = reference[offset:offset + window]
    positions = []
    cursor = 0
    while len(positions) <= MAX_MATCHES:
        found = candidate.find(needle, cursor)
        if found < 0:
            break
        positions.append(found)
        cursor = found + 1
    truncated = len(positions) > MAX_MATCHES
    positions = positions[:MAX_MATCHES]
    same = candidate[offset:offset + window] == needle
    status = ('ambiguous' if len(positions) > 1 or truncated else
              'same-offset' if same else 'moved-unique' if len(positions) == 1 else 'missing')
    return {'status': status, 'same_offset': same, 'match_offsets': positions, 'truncated': truncated}


def profile_anchors(profile, reference_size):
    found = {}
    def walk(node, prefix=''):
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f'{prefix}.{key}' if prefix else key)
        elif type(node) is int and BASE <= node < BASE + reference_size:
            found[prefix] = node
    walk(profile)
    return found


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--window', type=int, default=32)
    a = p.parse_args()
    reference, candidate = a.reference.read_bytes(), a.candidate.read_bytes()
    profile = json.loads(a.profile.read_text())
    source_hash = hashlib.sha256(reference).hexdigest()
    if profile.get('main_sha256') != source_hash:
        p.error('Reference does not match the profile firmware hash')
    results = {}
    for name, address in profile_anchors(profile, len(reference)).items():
        offset = (address & ~1) - BASE
        results[name] = {'address': address, **compare(reference, candidate, offset, a.window)}
    print(json.dumps({'reference_sha256': source_hash, 'candidate_sha256': hashlib.sha256(candidate).hexdigest(),
                      'window': a.window, 'anchors': results,
                      'warning': 'Static byte matches do not prove execution, ABI compatibility or safe hook reuse.'}, indent=2))


if __name__ == '__main__':
    main()
