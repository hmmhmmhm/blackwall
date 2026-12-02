"""Reconstruct the bounded shared experimental board from frozen stock components."""
import hashlib
import json
import re
from pathlib import Path

DELTA = Path(__file__).resolve().parents[1] / 'models/generic-main/shared-board-delta.json'
DELTA_SHA256 = 'dd13fe83c390d3ee2812cf5dad34ff4b3263a9da827a8dab1c5f9a276c5bee43'
SHARED_STRICT_SHA256 = 'cf23a0ce5da9931fc341410bf92395d1d71a0abfbd876fdbbd470a091ee19d8f'
IMU_BOOTSTRAP_REDACTED_SHA256 = '3c45b0198fc8f5e38866dffef28bf8d43073ade6348edfded8aa0b667584898f'
IMU_BOOTSTRAP_BASE_SHA256 = '5dee5e85f2213d92e21a16479f307fab572e3c2f3c4ffe40703b8c08e615d234'
IMU_BOOTSTRAP_BOARD_SHA256 = '8dff0316413b0240a70694a5b55fff371935a3f32a63532e8c01c9df235764ef'
IMU_BOOTSTRAP_FEATURE = bytes(375)
# Exact boot SHA-256 to (release, marker read PC, resulting board SHA-256).
SHARED_BOOT_MARKERS = {
    '22a2b98e606b4d296e957a3a8b600a2158497638d79485c817c2025536329ba7': (
        '2.3.2.14', '0x42e572', 'fe5882e58b5428f6a1b03cc30373b30dd3d698aa6859ca74981bdd148e076d5f'),
    '52ed1c4d043f278f9011d2f2e6555b668ef2ff1e312695f5c28fa7986523b75b': (
        '2.3.0.24', '0x42e56e', '87e4219828fd88c4b3a375effaff48e2af1ff607f1f78bb5585139664b592555'),
}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _apply(data, spec):
    if _digest(data) != spec['base_sha256']:
        raise ValueError('Shared-board base component hash mismatch')
    lines = data.decode('utf-8').splitlines(keepends=True)
    pieces = []
    cursor = 0
    for change in spec['changes']:
        start, end = change['start'], change['end']
        if type(start) is not int or type(end) is not int or not cursor <= start <= end <= len(lines):
            raise ValueError('Invalid shared-board delta')
        pieces.extend(lines[cursor:start])
        pieces.append(change['replacement'])
        cursor = end
    pieces.extend(lines[cursor:])
    result = ''.join(pieces).encode('utf-8')
    if _digest(result) != spec['result_sha256']:
        raise ValueError('Shared-board result component hash mismatch')
    return result


def _isolate_mspi1_clock(data):
    """Keep MSPI0 clock changes from aborting an MSPI1 transfer."""
    source = data.decode('utf-8')
    start = source.index('class BlackwallMspi1ClockStorage')
    end = source.index('\nnamespace Antmicro.', start)
    clock = source[start:end]
    replacements = (
        ('Reads=Writes=ChangeEpoch=0;', 'Reads=Writes=ChangeEpoch=Mspi1ChangeEpoch=0;'),
        ('if(Value!=value)ChangeEpoch++;',
         'if(Value!=value){if(((Value^value)&0x3e0u)!=0)Mspi1ChangeEpoch++;ChangeEpoch++;}'),
        ('        public uint ChangeEpoch { get; private set; }',
         '        public uint ChangeEpoch { get; private set; }\n        public uint Mspi1ChangeEpoch { get; private set; }'),
    )
    for old, new in replacements:
        if clock.count(old) != 1:
            raise ValueError('Unexpected shared-board MSPI clock layout')
        clock = clock.replace(old, new, 1)
    source = source[:start] + clock + source[end:]
    start = source.index('class BlackwallMspi1PioReset')
    end = source.index('\nnamespace Antmicro.', start)
    pio = source[start:end]
    for old, new in (('clockEpoch=clock.ChangeEpoch', 'clockEpoch=clock.Mspi1ChangeEpoch'),
                     ('clock.ChangeEpoch!=clockEpoch', 'clock.Mspi1ChangeEpoch!=clockEpoch')):
        if pio.count(old) != 1:
            raise ValueError('Unexpected shared-board MSPI1 PIO layout')
        pio = pio.replace(old, new, 1)
    return (source[:start] + pio + source[end:]).encode('utf-8')


def assemble(strict, board, *, imu_bootstrap=False):
    """Return the exact experimental components; reject any unreviewed base."""
    data = DELTA.read_bytes()
    if _digest(data) != DELTA_SHA256:
        raise ValueError('Shared-board delta hash mismatch')
    manifest = json.loads(data)
    model = _isolate_mspi1_clock(_apply(strict, manifest['strict.cs']))
    if _digest(model) != SHARED_STRICT_SHA256:
        raise ValueError('Shared-board clock-adjusted model hash mismatch')
    spec = manifest['board.repl']
    if imu_bootstrap:
        from imu_base_template import PLACEHOLDER
        if _digest(board) not in (spec['base_sha256'], IMU_BOOTSTRAP_REDACTED_SHA256):
            raise ValueError('IMU bootstrap board hash mismatch')
        pattern = rb'(?m)^([ \t]*patchFeatureHex: ")([0-9a-fA-F]{750}|' + re.escape(PLACEHOLDER) + rb')("$)'
        board, matches = re.subn(pattern, lambda match: (
            match[1] + IMU_BOOTSTRAP_FEATURE.hex().encode('ascii') + match[3]), board)
        if matches != 1:
            raise ValueError('Expected one IMU bootstrap fixture field')
        spec = dict(spec, base_sha256=IMU_BOOTSTRAP_BASE_SHA256,
                    result_sha256=IMU_BOOTSTRAP_BOARD_SHA256)
    return model, _apply(board, spec)


def select_shared_boot_marker(board, boot_sha256):
    """Select the reviewed marker consumer for an exact shared-board boot image."""
    version, pc, expected_board_sha256 = SHARED_BOOT_MARKERS[boot_sha256]
    old = b'    bootReadPc: 0x42e582\n'
    if board.count(old) != 1:
        raise ValueError('Unexpected shared-board boot marker layout')
    result = board.replace(old, f'    bootReadPc: {pc}\n'.encode('ascii'), 1)
    if _digest(result) != expected_board_sha256:
        raise ValueError(f'Stock {version} boot-board hash mismatch')
    return result
