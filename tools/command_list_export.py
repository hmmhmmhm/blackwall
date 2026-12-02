"""Extract one captured GPU command list as a length-prefixed binary record."""
import argparse
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
MAX_WORDS = 4096


def extract(snapshot, base, address, count):
    if any(type(x) is not int for x in (base, address, count)) or not 0 <= base <= 0xffffffff:
        raise ValueError('Invalid address or word count')
    if address < base or address > 0xffffffff or address % 4 or not 1 <= count <= MAX_WORDS:
        raise ValueError('Address must be aligned and count within 1..4096')
    offset = address - base
    if offset + count * 4 > len(snapshot):
        raise ValueError('Command list is outside the captured snapshot')
    return list(struct.unpack_from('<' + str(count) + 'I', snapshot, offset))


def pack_stream(words):
    if not 1 <= len(words) <= MAX_WORDS or any(type(x) is not int or not 0 <= x <= 0xffffffff for x in words):
        raise ValueError('Invalid command list')
    return b'NCL0' + struct.pack('<I', len(words)) + struct.pack('<' + str(len(words)) + 'I', *words)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--base', type=lambda x: int(x, 0), required=True)
    p.add_argument('--address', type=lambda x: int(x, 0), required=True)
    p.add_argument('--words', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.expanduser().resolve()
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError('Output must be a new file outside the repository')
    record = pack_stream(extract(a.snapshot.read_bytes(), a.base, a.address, a.words))
    with out.open('xb') as f:
        f.write(record)
    print('Command list:', out)


if __name__ == '__main__':
    main()
