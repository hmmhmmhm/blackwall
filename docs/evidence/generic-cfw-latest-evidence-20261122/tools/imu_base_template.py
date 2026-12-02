"""Verify an original board or reconstruct a redacted board in memory."""
import hashlib
import re

PLACEHOLDER = b'__BLACKWALL_IMU_FIXTURE_REQUIRED__'
BASE_FIXTURE_SHA256 = '16e4e9a482563c57ff82bec369464e0094d4a92140840edcaee738e201615ba7'


def read_base_fixture(path):
    from generic_main_probe import read_bounded_image
    fixture = read_bounded_image(path, 375, 'IMU base fixture must be exactly 375 bytes')
    if len(fixture) != 375 or hashlib.sha256(fixture).hexdigest() != BASE_FIXTURE_SHA256:
        raise ValueError('The matching 375-byte IMU base fixture is required')
    return fixture


def hydrate_board(board, expected_board_sha256, fixture=None, expected_fixture_sha256=BASE_FIXTURE_SHA256):
    if not isinstance(board, bytes) or not isinstance(expected_board_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_board_sha256):
        raise ValueError('Invalid board or expected board hash')
    if PLACEHOLDER in board:
        field = rb'(?m)^[ \t]*patchFeatureHex: "' + re.escape(PLACEHOLDER) + rb'"$'
        if board.count(PLACEHOLDER) != 1 or len(re.findall(field, board)) != 1:
            raise ValueError('Invalid redacted IMU fixture marker')
        if (not isinstance(fixture, bytes) or len(fixture) != 375
                or hashlib.sha256(fixture).hexdigest() != expected_fixture_sha256):
            raise ValueError('The matching 375-byte IMU base fixture is required')
        board = board.replace(PLACEHOLDER, fixture.hex().encode('ascii'), 1)
    if hashlib.sha256(board).hexdigest() != expected_board_sha256:
        raise ValueError('Board model hash mismatch')
    return board
