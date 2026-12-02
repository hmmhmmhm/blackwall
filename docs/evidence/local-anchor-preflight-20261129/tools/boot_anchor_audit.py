"""Compare a boot image with the stock-2.4 marker-read fixture; no execution."""
import hashlib
from pathlib import Path

from generic_main_probe import inspect_boot

BOOT_BASE = 0x410000
MARKER_PC = 0x42e582
REFERENCE_SHA = 'ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665'


def compare_anchor(reference, candidate, address, window=32):
    if type(address) is not int or type(window) is not int or not 8 <= window <= 128:
        raise ValueError('Invalid boot PC or window length')
    offset = address - BOOT_BASE
    if offset < 0 or offset + window > len(reference):
        raise ValueError('Boot fixture anchor is outside the reference image')
    status = ('outside-candidate' if offset + window > len(candidate) else
              'same-offset' if reference[offset:offset+window] == candidate[offset:offset+window] else 'different')
    return {'property': 'marker-consumer-pc', 'address': hex(address), 'status': status}


def audit(reference_path, candidate_path):
    reference_info = inspect_boot(reference_path)
    if reference_info['sha256'] != REFERENCE_SHA:
        raise ValueError('Reference boot does not match the reviewed stock 2.4 image')
    candidate_info = inspect_boot(candidate_path)
    reference, candidate = Path(reference_path).read_bytes(), Path(candidate_path).read_bytes()
    if hashlib.sha256(reference).hexdigest() != reference_info['sha256'] or hashlib.sha256(candidate).hexdigest() != candidate_info['sha256']:
        raise ValueError('Boot input changed during inspection')
    return {'reference_sha256': reference_info['sha256'], 'candidate_sha256': candidate_info['sha256'],
            'reference_reset': reference_info['reset'], 'candidate_reset': candidate_info['reset'],
            'window_bytes': 32, 'anchor': compare_anchor(reference, candidate, MARKER_PC),
            'compatibility': 'unknown', 'executed': False,
            'limitations': ['Only the marker-read PC window is compared; other boot and hardware assumptions are not checked.',
                            'Matching bytes do not establish ABI, boot or physical compatibility.']}
