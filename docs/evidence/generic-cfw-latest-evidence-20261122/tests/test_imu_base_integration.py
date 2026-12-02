import hashlib
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generic_main_probe import run
from imu_base_template import PLACEHOLDER


class ImuBaseIntegrationTests(unittest.TestCase):
    def test_redacted_nonshared_boards_match_original_preflight(self):
        original_read = Path.read_bytes
        boards = (ROOT/'models/stock24/board.repl', ROOT/'models/faceclaw38/board.repl')
        redactions = {}
        fixture = None
        for path in boards:
            data = original_read(path)
            match = re.search(rb'(?m)^[ \t]*patchFeatureHex: "([0-9a-f]{750})"$', data)
            self.assertIsNotNone(match)
            current = bytes.fromhex(match.group(1).decode())
            if fixture is not None:
                self.assertEqual(fixture, current)
            fixture = current
            redactions[path] = data[:match.start(1)] + PLACEHOLDER + data[match.end(1):]
        def redacted(path):
            return redactions[path] if path in redactions else original_read(path)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image, base = root/'main.bin', root/'base.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            base.write_bytes(fixture)
            for board in ('stock24', 'stock23', 'faceclaw38'):
                with self.subTest(board=board):
                    normal = run(image, None, board=board, preflight=True)['input']
                    with patch.object(Path, 'read_bytes', redacted):
                        with self.assertRaisesRegex(ValueError, 'base fixture'):
                            run(image, None, board=board, preflight=True)
                        restored = run(image, None, board=board, preflight=True, imu_base_fixture=base)['input']
                    self.assertEqual(restored['model_sha256'], normal['model_sha256'])

    def test_redacted_shared_preflight_requires_base_and_preserves_override(self):
        original_read = Path.read_bytes
        board_path = ROOT / 'models/stock24/board.repl'
        board = original_read(board_path)
        match = re.search(rb'(?m)^[ \t]*patchFeatureHex: "([0-9a-f]{750})"$', board)
        self.assertIsNotNone(match)
        fixture = bytes.fromhex(match.group(1).decode())
        def redacted(path):
            data = original_read(path)
            return data[:match.start(1)] + PLACEHOLDER + data[match.end(1):] if path == board_path else data
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image, base, override = root/'main.bin', root/'base.bin', root/'override.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            base.write_bytes(fixture)
            override.write_bytes(bytes(375))
            normal = run(image, None, board='shared-experimental', preflight=True)['input']
            with patch.object(Path, 'read_bytes', redacted):
                with self.assertRaisesRegex(ValueError, 'base fixture'):
                    run(image, None, board='shared-experimental', preflight=True)
                restored = run(image, None, board='shared-experimental', preflight=True,
                               imu_base_fixture=base)['input']
                changed = run(image, None, board='shared-experimental', preflight=True,
                              imu_base_fixture=base, imu_feature_fixture=override)['input']
                base.write_bytes(bytes(375))
                with self.assertRaisesRegex(ValueError, 'base fixture'):
                    run(image, None, board='shared-experimental', preflight=True, imu_base_fixture=base)
            self.assertEqual(restored['model_sha256'], normal['model_sha256'])
            self.assertEqual(restored['imu_base_fixture']['sha256'], hashlib.sha256(fixture).hexdigest())
            self.assertNotEqual(changed['model_sha256']['board.repl'], normal['model_sha256']['board.repl'])
            self.assertEqual(changed['imu_feature_fixture']['sha256'], hashlib.sha256(bytes(375)).hexdigest())


if __name__ == '__main__':
    unittest.main()
