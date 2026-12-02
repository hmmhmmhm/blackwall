"""Run the existing IOM lifecycle suite on a retained stock-boot fixture (no firmware)."""
import argparse
import hashlib
import json
from pathlib import Path

from faceclaw_main import COMPONENTS, IMAGE
from iom_shared_power_model import compose, board_profile
from run_renode_m55_probe import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path, help='Retained unmodified boot fixture with experiment-manifest.json')
    parser.add_argument('output', type=Path, help='New private output directory')
    args = parser.parse_args()
    # Read the test program without importing the older simulator builder and its unrelated dependencies.
    import ast
    tree = ast.parse(Path(__file__).with_name('verify_iom_shared_power.py').read_text())
    driver = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == 'DRIVER' for target in node.targets))
    manifest = json.loads((args.fixture / 'experiment-manifest.json').read_text())
    components = {}
    for name in ('strict.cs', 'board.repl', 'activation.cs'):
        data = (args.fixture / name).read_bytes()
        expected = COMPONENTS[name] if name == 'activation.cs' else manifest['model_sha256'][name]
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Fixture hash mismatch: ' + name)
        components[name] = data.decode()
    args.output.mkdir(mode=0o700, parents=True)
    (args.output / 'strict.cs').write_text(compose(components['strict.cs']))
    (args.output / 'board.repl').write_text(board_profile(components['board.repl']))
    (args.output / 'activation.cs').write_text(components['activation.cs'])
    (args.output / 'test.py').write_text(driver)
    (args.output / 'unit.resc').write_text('include @/work/strict.cs\ninclude @/work/activation.cs\nmach create "iom-shared-unit"\nmachine LoadPlatformDescription @/work/board.repl\ninclude @/work/test.py\nquit\n')
    command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m', '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--mount', f'type=bind,source={args.output.resolve()},target=/work,readonly', IMAGE, '--disable-gui', '--console', '-p', '-e', 'quit', '/work/unit.resc']
    log = execute(command, args.output, 'renode', timeout=90)
    rows = [json.loads(line.split('BLACKWALL_IOM_SHARED_UNIT ', 1)[1]) for line in log.splitlines() if line.startswith('BLACKWALL_IOM_SHARED_UNIT ')]
    if len(rows) != 1 or not rows[0]['passed'] or rows[0]['count'] != 119:
        raise ValueError('IOM suite did not pass; inspect renode.log')
    (args.output / 'unit-report.json').write_text(json.dumps(rows[0], indent=2) + '\n')
    print(json.dumps({'passed': True, 'count': rows[0]['count']}))


if __name__ == '__main__':
    main()
