import importlib.util
import sys
from pathlib import Path
import unittest
import subprocess
import struct
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
spec = importlib.util.spec_from_file_location('board_anchor_audit', ROOT/'tools/board_anchor_audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class BoardAnchorAuditTests(unittest.TestCase):
    def test_fingerprint_detects_modified_window_and_model_change(self):
        import hashlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            reference, candidate = root/'reference.bin', root/'candidate.bin'
            data = bytearray(0x3c0000)
            data[:8] = struct.pack('<II', 0x2007fb00, 0x438011)
            reference.write_bytes(data)
            with patch.dict(audit.REFERENCE_SHA, {'stock24': hashlib.sha256(data).hexdigest()}):
                fingerprint = audit.create_fingerprint('stock24', reference)
                candidate.write_bytes(data)
                result = audit.compare_fingerprint(fingerprint, candidate)
                self.assertEqual(result['counts']['different'], 0)
                self.assertEqual(result['compatibility'], 'unknown')
                address = int(fingerprint['windows'][0]['address'], 16)
                data[address - 0x438000] ^= 1
                candidate.write_bytes(data)
                hashed = audit.compare_fingerprint(fingerprint, candidate)
                direct = audit.audit('stock24', reference, candidate)
                self.assertEqual(hashed['windows'], direct['windows'])
                self.assertGreater(hashed['counts']['different'], 0)
                incomplete = dict(fingerprint, windows=fingerprint['windows'][:-1])
                with self.assertRaisesRegex(ValueError, 'windows'):
                    audit.compare_fingerprint(incomplete, candidate)
                fingerprint['board_sha256'] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'model'):
                    audit.compare_fingerprint(fingerprint, candidate)

    def test_fingerprint_cli_exposes_create_and_compare(self):
        for command, expected in [('create', '--reference'), ('compare', '--fingerprint')]:
            result = subprocess.run([sys.executable, str(ROOT/'tools/board_anchor_fingerprint.py'), command, '--help'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, result.stdout)

    def test_comparison_rejects_image_changed_after_inspection(self):
        from generic_main_probe import inspect_image
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'candidate.bin'
            image.write_bytes(b'prefix' + struct.pack('<II', 0x2007fb00, 0x438011) + bytes(24))
            info = inspect_image(image, offset=6)
            self.assertEqual(audit.verified_image_bytes(image, info), image.read_bytes()[6:])
            image.write_bytes(b'PREFIX' + image.read_bytes()[6:])
            with self.assertRaisesRegex(ValueError, 'changed during board inspection'):
                audit.verified_image_bytes(image, info)
            image.write_bytes(b'prefix' + image.read_bytes()[6:-1] + b'\x01')
            with self.assertRaisesRegex(ValueError, 'changed during board inspection'):
                audit.verified_image_bytes(image, info)

    def test_cli_exposes_board_reference_and_main_arguments(self):
        result = subprocess.run([sys.executable, str(ROOT/'blackwall'), 'check-board', '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--reference', result.stdout)
        self.assertIn('--main-image', result.stdout)
        self.assertIn('--board', result.stdout)
        self.assertIn('shared-experimental', result.stdout)

    def test_shared_board_reference_reports_changed_anchor(self):
        import hashlib
        from unittest.mock import patch
        from shared_board import assemble
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            reference, candidate = root/'reference.bin', root/'candidate.bin'
            data = bytearray(0x3c0000)
            data[:8] = struct.pack('<II', 0x2007fb00, 0x438011)
            reference.write_bytes(data)
            _, board = assemble((ROOT/'models/stock24/strict.cs').read_bytes(),
                                (ROOT/'models/stock24/board.repl').read_bytes())
            pcs = audit.board_pcs(board.decode(), len(data))
            address = next(address for addresses in pcs.values() for address in addresses)
            data[address - 0x438000] ^= 1
            candidate.write_bytes(data)
            with patch.dict(audit.REFERENCE_SHA, {'shared-experimental': hashlib.sha256(reference.read_bytes()).hexdigest()}):
                result = audit.audit('shared-experimental', reference, candidate)
            self.assertGreater(result['counts']['different'], 0)
            self.assertEqual(result['compatibility'], 'unknown')
            self.assertFalse(result['executed'])
    def test_pc_selection_only_extracts_mapped_pc_properties(self):
        board = '  readPc: 0x438020\n  bootReadPc: 0x42e582\n  userData: 0x438030\n  idlePc: 0x438050\n'
        self.assertEqual(audit.board_pcs(board, 0x100), {'readPc': [0x438020], 'idlePc': [0x438050]})

    def test_modified_window_is_reported_without_compatibility_claim(self):
        source = bytes(range(128)); candidate = bytearray(source); candidate[0x20] ^= 1
        results = audit.compare_windows(source, bytes(candidate), {'readPc': [0x438020]}, 16)
        self.assertEqual(results[0]['status'], 'different')
        self.assertEqual(results[0]['address'], '0x438020')
        self.assertNotIn('bytes', results[0])

    def test_full_image_difference_reports_changed_and_appended_ranges(self):
        result = audit.summarize_image_changes(b'abcdefgh', b'aBcdEfghij')
        self.assertEqual(result['changed_bytes'], 2)
        self.assertEqual(result['added_bytes'], 2)
        self.assertEqual(result['removed_bytes'], 0)
        self.assertEqual(result['ranges'], [
            {'kind': 'changed', 'offset': '0x1', 'address': '0x438001', 'length': 1},
            {'kind': 'changed', 'offset': '0x4', 'address': '0x438004', 'length': 1},
            {'kind': 'added', 'offset': '0x8', 'address': '0x438008', 'length': 2},
        ])
        self.assertFalse(result['ranges_truncated'])

    def test_full_image_difference_reports_removed_ranges_and_bounded_output(self):
        removed = audit.summarize_image_changes(b'abcdef', b'ab')
        self.assertEqual(removed['removed_bytes'], 4)
        self.assertEqual(removed['ranges'][0]['kind'], 'removed')
        many = audit.summarize_image_changes(bytes(260), bytes([i % 2 for i in range(260)]))
        self.assertEqual(many['changed_bytes'], 130)
        self.assertEqual(many['ranges_total'], 130)
        self.assertEqual(len(many['ranges']), 64)
        self.assertTrue(many['ranges_truncated'])
        appended = audit.summarize_image_changes(bytes(260), bytes([i % 2 for i in range(260)]) + b'abc')
        self.assertEqual(appended['ranges_total'], 131)
        self.assertEqual(len(appended['ranges']), 64)
        self.assertTrue(appended['ranges_truncated'])
        self.assertEqual(appended['ranges'][-1],
                         {'kind': 'added', 'offset': '0x104', 'address': '0x438104', 'length': 3})
        shortened = audit.summarize_image_changes(bytes([i % 2 for i in range(260)]) + b'abc', bytes(260))
        self.assertEqual(shortened['ranges'][-1],
                         {'kind': 'removed', 'offset': '0x104', 'address': '0x438104', 'length': 3})

    def test_reference_and_candidate_bounds_are_checked(self):
        with self.assertRaises(ValueError):
            audit.compare_windows(bytes(16), bytes(16), {'readPc': [0x438010]}, 16)
        result = audit.compare_windows(bytes(64), bytes(16), {'readPc': [0x438020]}, 16)
        self.assertEqual(result[0]['status'], 'outside-candidate')


if __name__ == '__main__':
    unittest.main()
