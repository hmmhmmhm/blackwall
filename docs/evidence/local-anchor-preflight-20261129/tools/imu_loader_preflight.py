"""Locate a known IMU write-function prefix by hash, without executing firmware."""
import hashlib

from board_anchor_audit import verified_image_bytes
from generic_main_probe import MAIN_BASE, inspect_image

# SHA-256 of the observed 32-byte function prefix, not the firmware bytes.
KNOWN_PREFIX_SHA256 = '6d3c085335ba3d4b09a3a8f2887bdc0a634b151a7c852504e85a424610ef4f33'
PREFIX_LENGTH = 32


def scan(data, expected_digest=KNOWN_PREFIX_SHA256):
    if not isinstance(expected_digest, str) or len(expected_digest) != 64:
        raise ValueError('Invalid signature digest')
    try:
        target = bytes.fromhex(expected_digest)
    except ValueError as exc:
        raise ValueError('Invalid signature digest') from exc
    if len(target) != 32:
        raise ValueError('Invalid signature digest')
    addresses, count = [], 0
    view = memoryview(data)
    for offset in range(0, len(data) - PREFIX_LENGTH + 1, 2):
        if hashlib.sha256(view[offset:offset + PREFIX_LENGTH]).digest() == target:
            count += 1
            if len(addresses) < 8:
                addresses.append(hex(MAIN_BASE + offset))
    return {'status': 'missing' if count == 0 else 'unique-aligned-match' if count == 1 else 'ambiguous',
            'aligned_count': count, 'addresses': addresses, 'addresses_truncated': count > len(addresses)}


def inspect(path, offset=0):
    info = inspect_image(path, offset=offset)
    data = verified_image_bytes(path, info)
    return {'main_sha256': info['sha256'], 'source_sha256': info['source_sha256'], 'offset': offset,
            'signature_sha256': KNOWN_PREFIX_SHA256, 'signature_length': PREFIX_LENGTH,
            'candidate': scan(data), 'executed': False, 'compatibility': 'unknown',
            'limitations': ['An exact prefix match does not prove function semantics, execution or physical compatibility.',
                            'A changed prefix can hide an otherwise equivalent function.',
                            'No candidate is selected for execution by this static inspection.']}
