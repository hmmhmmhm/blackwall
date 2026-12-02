"""Create or compare a trusted hash-only board reference; never runs firmware."""
import argparse
import json
from pathlib import Path

from board_anchor_audit import REFERENCE_SHA, compare_fingerprint, create_fingerprint
from imu_base_template import read_base_fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create', help='Create a fingerprint from a pinned reference image')
    create.add_argument('--board', choices=tuple(REFERENCE_SHA), required=True)
    create.add_argument('--reference', type=Path, required=True)
    compare = commands.add_parser('compare', help='Compare against a trusted fingerprint')
    compare.add_argument('--fingerprint', type=Path, required=True)
    compare.add_argument('--main-image', type=Path, required=True)
    compare.add_argument('--main-offset', type=lambda value: int(value, 0), default=0)
    for command in (create, compare):
        command.add_argument('--imu-base-fixture', type=Path)
    args = parser.parse_args()
    fixture = read_base_fixture(args.imu_base_fixture) if args.imu_base_fixture else None
    if args.command == 'create':
        result = create_fingerprint(args.board, args.reference, fixture)
    else:
        fingerprint = json.loads(args.fingerprint.read_text(encoding='utf-8'))
        result = compare_fingerprint(fingerprint, args.main_image, args.main_offset, fixture)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
