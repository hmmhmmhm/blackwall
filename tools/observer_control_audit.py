"""Compare observer-on/off runs without equating a main-region sample with reset."""
import argparse
import json
from pathlib import Path


def analyze(on, off):
    a, b = on.get('input', {}), off.get('input', {})
    keys = ('sha256', 'boot', 'board', 'model_sha256', 'runtime_sha256', 'probe_sha256',
            'renode_image', 'wall_seconds', 'virtual_seconds', 'rtc_effective',
            'controller_profile', 'controller_version_limit', 'entry', 'load_address', 'size')
    required = tuple(key for key in keys if key != 'controller_version_limit')
    comparable = (a.get('entry_observer') is True and b.get('entry_observer') is False
                  and all(a.get(k) is not None and b.get(k) is not None for k in required)
                  and all(a.get(k) == b.get(k) for k in keys)
                  and a.get('entry') == 'boot-reset')
    start, size = b.get('load_address'), b.get('size')
    samples = off.get('observation', {}).get('samples', [])
    if type(start) is int and type(size) is int and size > 0 and isinstance(samples, list):
        main_samples = [s for s in samples if isinstance(s, dict) and type(s.get('pc')) is int
                        and start <= s['pc'] < start + size]
    else:
        main_samples = []
    entry = on.get('observation', {}).get('entry_observation') or {}
    return {'conditions_match': comparable,
            'observer_saw_main_reset': bool(entry.get('main_reset_hits', 0)),
            'observer_off_main_pc_samples': main_samples,
            'exact_reset_witnessed_without_observer': False,
            'interpretation': 'Samples are asynchronous; a main-region PC is not an exact reset hit or proof of instruction-identical paths.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--on', type=Path, required=True)
    parser.add_argument('--off', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(json.loads(args.on.read_text()), json.loads(args.off.read_text())), indent=2))


if __name__ == '__main__':
    main()
