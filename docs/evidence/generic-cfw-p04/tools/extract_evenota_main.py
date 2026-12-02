"""Extract checked executable images from an EVENOTA bundle without hardware access."""
import hashlib
import os
from pathlib import Path
import struct

from blackwall_package import parse_bundle
from generic_main_probe import MAIN_BASE, MAIN_CAPACITY, SRAM_START, SRAM_END

MAX_PACKAGE_BYTES = 32 * 1024 * 1024


def extract(package, output, component='main'):
    source = Path(package).expanduser().resolve()
    destination = Path(output).expanduser().resolve()
    if source.stat().st_size > MAX_PACKAGE_BYTES:
        raise ValueError('Package exceeds 32 MiB')
    data = source.read_bytes()
    if len(data) > MAX_PACKAGE_BYTES:
        raise ValueError('Package exceeds 32 MiB')
    components = parse_bundle(data)
    if component not in ('main', 'boot'):
        raise ValueError('Unknown component type')
    matches = [c for c in components if c.type_id == (0 if component == 'main' else 1)]
    if len(matches) != 1:
        raise ValueError('Package must contain exactly one ' + component + ' component')
    payload = matches[0].payload
    preamble = 32 if component == 'main' else 0
    raw = payload[preamble:]
    base = MAIN_BASE if component == 'main' else 0x410000
    capacity = MAIN_CAPACITY if component == 'main' else 0x28000
    if not 10 <= len(raw) <= capacity:
        raise ValueError('Extracted ' + component + ' does not fit the emulated memory map')
    stack, reset = struct.unpack_from('<II', raw)
    address = reset & ~1
    if (not SRAM_START < stack <= SRAM_END or stack % 8 or not reset & 1
            or not base + 8 <= address or address + 2 > base + len(raw)):
        raise ValueError('Extracted ' + component + ' vectors do not fit the emulated memory map')
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as file:
            file.write(raw)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return {'format': 'EVENOTA', 'package_sha256': hashlib.sha256(data).hexdigest(),
            'component_sha256': hashlib.sha256(payload).hexdigest(),
            'raw_sha256': hashlib.sha256(raw).hexdigest(), 'raw_bytes': len(raw),
            'component': component, 'removed_preamble_bytes': preamble, 'load_address': base,
            'stack': stack, 'reset': reset, 'output': str(destination)}
