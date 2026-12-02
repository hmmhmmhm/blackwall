"""Compare model fixture fingerprints with separately supplied references.

Output includes case labels and hashes; errors may include supplied paths.
Review labels, errors and output before sharing them.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path


def board_field(text, name):
    fields = re.findall(r'^[ \t]*' + re.escape(name) + r'[ \t]*:[^\r\n]*', text, re.M)
    if len(fields) != 1:
        raise ValueError('Expected exactly one hexadecimal field: ' + name)
    match = re.fullmatch(r'[ \t]*' + re.escape(name) + r'[ \t]*:[ \t]*"([0-9a-fA-F]+)"[ \t]*', fields[0])
    if match is None:
        raise ValueError('Invalid hexadecimal field: ' + name)
    try:
        return bytes.fromhex(match.group(1))
    except ValueError as exc:
        raise ValueError('Invalid hexadecimal field: ' + name) from exc


def fingerprint(value):
    return {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}


def audit(board, aes_fixtures, advertising_reference):
    aes = board_field(board, 'aesInitializationHex')
    advertising = board_field(board, 'advertisingInitializationHex')
    cases = aes_fixtures.get('cases')
    if not isinstance(cases, list) or not cases:
        raise ValueError('AES reference must contain cases')
    matches = {}
    for case in cases:
        name, pairs = case.get('case'), case.get('pairs')
        if not isinstance(name, str) or name in matches or not isinstance(pairs, list) or len(pairs) != 32:
            raise ValueError('Invalid or duplicate AES case')
        try:
            commands = [bytes.fromhex(p['command']) for p in pairs]
            responses = [bytes.fromhex(p['reply']) for p in pairs]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError('Invalid AES fixture pair') from exc
        if any(len(c) != 36 or len(r) != 23 for c, r in zip(commands, responses)):
            raise ValueError('Unexpected AES fixture lengths')
        packed = b''.join(c + r for c, r in zip(commands, responses))
        matches[name] = {'matches_private_reference': packed == aes,
                         'all_command_keys_zero': all(not any(c[4:20]) for c in commands)}
    return {'aes': {**fingerprint(aes), 'cases': matches},
            'advertising': {**fingerprint(advertising), 'matches_private_reference':
                            advertising == board_field(advertising_reference, 'advertisingInitializationHex')},
            'limitations': ['Matching bytes support provenance research; they do not establish origin, licensing or absence of sensitive data.',
                            'Zero AES key fields do not establish that all fixture data is safe to publish.']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--board', type=Path, required=True)
    p.add_argument('--aes-fixtures', type=Path, required=True)
    p.add_argument('--advertising-board', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(audit(a.board.read_text(), json.loads(a.aes_fixtures.read_text()),
                           a.advertising_board.read_text()), indent=2))


if __name__ == '__main__':
    main()
