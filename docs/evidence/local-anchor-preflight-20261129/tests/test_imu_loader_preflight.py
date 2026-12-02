import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import imu_loader_preflight as probe


class ImuLoaderPreflightTests(unittest.TestCase):
    def test_missing_unique_ambiguous_and_odd_offsets(self):
        pattern = bytes(range(32))
        digest = hashlib.sha256(pattern).hexdigest()
        self.assertEqual(probe.scan(bytes(100), digest)['status'], 'missing')
        unique = probe.scan(bytes(4) + pattern + bytes(4), digest)
        self.assertEqual(unique['status'], 'unique-aligned-match')
        self.assertEqual(unique['addresses'], ['0x438004'])
        self.assertEqual(probe.scan(bytes(1) + pattern, digest)['status'], 'missing')
        ambiguous = probe.scan(pattern + bytes(2) + pattern, digest)
        self.assertEqual(ambiguous['status'], 'ambiguous')
        self.assertEqual(ambiguous['aligned_count'], 2)

    def test_matches_are_bounded_and_invalid_digest_rejected(self):
        pattern = bytes(range(32))
        result = probe.scan(pattern * 10, hashlib.sha256(pattern).hexdigest())
        self.assertEqual(result['aligned_count'], 10)
        self.assertEqual(len(result['addresses']), 8)
        self.assertTrue(result['addresses_truncated'])
        for digest in ('x' * 64, ' ' * 64, 'short'):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                probe.scan(pattern, digest)

    def test_cli_reports_missing_without_claiming_compatibility(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'main.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            p = subprocess.run([sys.executable, str(ROOT / 'blackwall'), 'check-imu-loader',
                                '--main-image', str(image)], capture_output=True, text=True, check=True)
            result = json.loads(p.stdout)
            self.assertEqual(result['candidate']['status'], 'missing')
            self.assertEqual(result['compatibility'], 'unknown')
            self.assertFalse(result['executed'])


if __name__ == '__main__':
    unittest.main()
