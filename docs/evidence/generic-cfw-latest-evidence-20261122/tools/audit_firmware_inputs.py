"""Audit real firmware preflight and synthetic negative controls without running Renode."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'blackwall'


def invoke(*args):
    return subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True)


def preflight(main, boot, *extra):
    result = invoke('probe-main', '--board', 'stock24', '--main-image', main, '--boot-image', boot, '--preflight', *extra)
    if result.returncode:
        raise ValueError('Preflight unexpectedly failed: ' + result.stderr.strip())
    report = json.loads(result.stdout)
    if report.get('executed') is not False or report.get('compatibility') != 'unknown':
        raise ValueError('Preflight asserted execution or compatibility')
    return report['input']


def audit(paths, boot):
    results = {'inputs': {}, 'negative_controls': [], 'scope': 'preflight only; no firmware execution or physical compatibility established'}
    boot_bytes = boot.read_bytes()
    boot_stack, boot_reset = struct.unpack_from('<II', boot_bytes)
    boot_sha = hashlib.sha256(boot_bytes).hexdigest()
    with tempfile.TemporaryDirectory(prefix='blackwall-input-audit-') as folder:
        temporary = Path(folder)
        for name, path in paths.items():
            data = path.read_bytes()
            info = preflight(path, boot)
            if info['sha256'] != hashlib.sha256(data).hexdigest() or info['size'] != len(data):
                raise ValueError('Input hash or size mismatch for ' + name)
            if (info['boot']['sha256'], info['boot']['stack'], info['boot']['reset']) != (boot_sha, boot_stack, boot_reset):
                raise ValueError('Boot image identity or vectors differ for ' + name)
            results['inputs'][name] = {key: info[key] for key in ('sha256', 'size', 'stack', 'reset')}
        glassly = paths['glassly'].read_bytes()
        prefixed = temporary/'prefixed.bin'
        prefixed.write_bytes(b'B'*160 + glassly)
        info = preflight(prefixed, boot, '--main-offset', '0xa0')
        if info['sha256'] != hashlib.sha256(glassly).hexdigest() or info['source_sha256'] == info['sha256']:
            raise ValueError('Explicit-prefix payload was not preserved')
        results['prefix'] = {'offset': info['offset'], 'source_sha256': info['source_sha256'], 'payload_sha256': info['sha256']}
        reference = paths['faceclaw38'].read_bytes()
        changed = bytearray(reference)
        changed[0x2000] ^= 1
        changed_path = temporary/'changed.bin'
        changed_path.write_bytes(changed)
        changed_info = preflight(changed_path, boot)
        if changed_info['sha256'] == results['inputs']['faceclaw38']['sha256']:
            raise ValueError('Changed candidate did not change hash')
        results['changed_candidate'] = {'sha256': changed_info['sha256'], 'compatibility': 'unknown', 'executed': False}
        output = temporary/'forbidden-frame-output'
        pinned = invoke('frame', '--variant', 'faceclaw38', '--main-image', changed_path, '--output', output)
        if pinned.returncode == 0 or output.exists() or 'reviewed' not in pinned.stderr.lower():
            raise ValueError('Pinned frame profile failed to reject changed image before output')
        results['negative_controls'].append({'case': 'changed-image-pinned-frame', 'rejected': True, 'exit_code': pinned.returncode, 'output_created': output.exists()})
        good = struct.pack('<II', 0x2007fb00, 0x438011) + bytes(24)
        cases = {'truncated-main': (b'bad', 'raw G2 main image'),
                 'unaligned-stack': (struct.pack('<II', 0x2007fb04, 0x438011)+bytes(24), 'Initial stack pointer'),
                 'non-thumb-reset': (struct.pack('<II', 0x2007fb00, 0x438010)+bytes(24), 'Reset vector'),
                 'reset-outside-image': (struct.pack('<II', 0x2007fb00, 0x440001)+bytes(24), 'Reset vector'),
                 'oversized-main': (good + bytes(0x3c0000), 'raw G2 main image')}
        for name, (data, expected_error) in cases.items():
            path = temporary/(name+'.bin');path.write_bytes(data)
            result = invoke('probe-main', '--board', 'stock24', '--main-image', path, '--preflight')
            if result.returncode != 2 or expected_error.lower() not in result.stderr.lower():
                raise ValueError('Unexpected malformed input result: ' + name)
            results['negative_controls'].append({'case': name, 'rejected': True, 'exit_code': result.returncode, 'expected_error': expected_error})
        badboot = temporary/'badboot.bin';badboot.write_bytes(struct.pack('<II', 0x2007fb00, 0x438011)+bytes(24))
        result = invoke('probe-main', '--main-image', paths['faceclaw38'], '--boot-image', badboot, '--preflight')
        if result.returncode != 2 or 'Boot reset vector' not in result.stderr:
            raise ValueError('Unexpected out-of-range boot reset result')
        results['negative_controls'].append({'case': 'boot-reset-outside-mapping', 'rejected': True, 'exit_code': result.returncode, 'expected_error': 'Boot reset vector'})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('stock', 'faceclaw38', 'faceclaw39', 'glassly', 'boot'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit({name: getattr(args, name) for name in ('stock', 'faceclaw38', 'faceclaw39', 'glassly')}, args.boot), indent=2))


if __name__ == '__main__':
    main()
