import hashlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from imu_base_template import hydrate_board, PLACEHOLDER


class ImuBaseTemplateTests(unittest.TestCase):
    def test_redacted_board_requires_matching_fixture_and_original_board_hash(self):
        fixture = bytes(range(250)) + bytes(range(125))
        full = b'patchFeatureHex: "' + fixture.hex().encode() + b'"\n'
        redacted = b'patchFeatureHex: "' + PLACEHOLDER + b'"\n'
        fixture_sha = hashlib.sha256(fixture).hexdigest()
        board_sha = hashlib.sha256(full).hexdigest()
        self.assertEqual(hydrate_board(redacted, board_sha, fixture, fixture_sha), full)
        for bad in (None, b'', bytes(375), fixture[:-1]):
            with self.subTest(length=None if bad is None else len(bad)), self.assertRaises(ValueError):
                hydrate_board(redacted, board_sha, bad, fixture_sha)
        with self.assertRaises(ValueError):
            hydrate_board(redacted + redacted, board_sha, fixture, fixture_sha)
        with self.assertRaises(ValueError):
            hydrate_board(redacted, '0' * 64, fixture, fixture_sha)

    def test_original_board_remains_unchanged_and_tampering_is_rejected(self):
        full = b'ordinary board text\n'
        sha = hashlib.sha256(full).hexdigest()
        self.assertEqual(hydrate_board(full, sha), full)
        with self.assertRaises(ValueError):
            hydrate_board(full + b'changed', sha)


if __name__ == '__main__':
    unittest.main()
