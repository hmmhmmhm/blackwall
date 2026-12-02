"""Source/binary audit for one pinned Glassly wake profile; no device access."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

BASE = 0x438000
SOURCE_BASE = 0x379bf5
COMMIT = 'cc598c7d9ad17cf23c253ee4aa6aa84fed051900'
MAIN_SHA = '33576ba6fabeeec616d2283611873f4e33b81c7fcefa7ac9de2c5ad1049f50fe'
EXPECTED_CALLS = {
    0x467d68: ('faceclaw_display_start @', 0x7d557c, 'de4b9b0ba576112fcc4c898170cf9c5915720b32cee960245012c8e8f2a36363'),
    0x467e28: ('faceclaw_display_start_headup @', 0x7d571c, 'f12938e3b5550693814671d4d4e1b73ae8b5bd8a05a8dfb6557e8f5ff3a38cc1'),
    0x44484a: ('gesture_ring_press_mode', 0x7db980, '821851a32b788b6f86b52f6cce15d2e222b8b835a0a33b98759be12ac3432002'),
}
LAYOUT_SOURCE_SHA = {
    'cfw_context.h': 'f955610b33baad3b83d21f8a507133fc041baa150a8d34b97259a36c657f306d',
    'message_transport.h': '342cddacf7744ae9b511486c1d45a309f0309cd42886c38d4d203caf96e9baff',
    'volume_gate_core.h': '4602c431ff96e4d62c22f939701e39c56ab10e1875fd58d4b095fbd267af09b1',
}
PATCH_MANIFEST_SHA = 'c63d47b2798d79c0f1cf6381e06a3b1bf597b13b51e93733a63e3dd978937c60'
FIELDS = {'wake_lease_deadline': 0x138, 'wake_fallback_timer': 0x13c,
          'wake_nonce': 0x140, 'wake_dashboard_pending': 0x142,
          'direct_lease_deadline': 0x168}


def validate_layout_sources(patches):
    observed = {name: hashlib.sha256((patches/name).read_bytes()).hexdigest() for name in LAYOUT_SOURCE_SHA}
    if observed != LAYOUT_SOURCE_SHA:
        raise ValueError('Unreviewed layout source')
    return observed


def branch_bytes_match(data, expected):
    return len(data) == 4 and hashlib.sha256(data).hexdigest() == expected


def audit(main, source):
    data = main.read_bytes()
    if hashlib.sha256(data).hexdigest() != MAIN_SHA:
        raise ValueError('Unreviewed Glassly image')
    revision = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != COMMIT:
        raise ValueError('Unreviewed source revision')
    if subprocess.run(['git', '-C', str(source), 'diff', '--quiet', 'HEAD', '--', 'patches'], check=False).returncode != 0:
        raise ValueError('Source patches differ from the pinned revision')
    source_hashes = validate_layout_sources(source/'patches')
    manifest = (source/'patches/cfw_patches.json').read_bytes()
    if hashlib.sha256(manifest).hexdigest() != PATCH_MANIFEST_SHA:
        raise ValueError('Unreviewed patch manifest')
    patches = json.loads(manifest)['patches']
    calls = []
    for address, (description, target, expected_hash) in EXPECTED_CALLS.items():
        items = [p for p in patches if p['offset'] + SOURCE_BASE == address and description in p['desc']]
        if len(items) != 1 or data[address-BASE:address-BASE+4] != bytes.fromhex(items[0]['new']):
            raise ValueError('Patch does not match candidate at ' + hex(address))
        if not branch_bytes_match(data[address-BASE:address-BASE+4], expected_hash):
            raise ValueError('Branch differs from independently decoded baseline at ' + hex(address))
        calls.append({'address': hex(address), 'target': hex(target), 'description': description})
    return {'main_sha256': MAIN_SHA, 'source_commit': revision, 'calls': calls,
            'context_offsets': {k: hex(v) for k, v in FIELDS.items()},
            'layout_source_sha256': source_hashes, 'patch_manifest_sha256': PATCH_MANIFEST_SHA,
            'verification_method': 'exact source and instruction hashes matched to prior ARM Clang layout and Capstone branch audit; not dynamically decoded or compiled',
            'scope': 'static source and binary checks; no execution or physical behavior verified'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--main', type=Path, required=True)
    p.add_argument('--source', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(audit(args.main, args.source), indent=2))


if __name__ == '__main__':
    main()
