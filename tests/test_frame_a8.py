import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from frame_a8 import frame_png


class FrameA8Tests(unittest.TestCase):
    def test_png_preserves_full_8_bit_guest_values(self):
        frame = bytes([0, 15, 16, 127, 255]) + bytes(576 * 288 - 5)
        png = frame_png(frame)
        self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
        pos = 8
        compressed = b''
        while pos < len(png):
            size = struct.unpack_from('>I', png, pos)[0]
            kind = png[pos + 4:pos + 8]
            payload = png[pos + 8:pos + 8 + size]
            if kind == b'IDAT':
                compressed += payload
            pos += size + 12
        rows = zlib.decompress(compressed)
        self.assertEqual(rows[:6], b'\x00\x00\x0f\x10\x7f\xff')
        self.assertEqual(b''.join(rows[y * 577 + 1:y * 577 + 577] for y in range(288)), frame)

    def test_rejects_wrong_frame_length(self):
        with self.assertRaises(ValueError):
            frame_png(bytes(576 * 288 - 1))
