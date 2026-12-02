import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from command_list_export import extract, pack_stream


class CommandListExportTests(unittest.TestCase):
    def test_extract_and_encode_record(self):
        data = bytes(16) + struct.pack('<4I', 1, 2, 3, 4) + bytes(8)
        words = extract(data, 0x21000000, 0x21000010, 4)
        self.assertEqual(words, [1, 2, 3, 4])
        self.assertEqual(pack_stream(words), b'NCL0' + struct.pack('<5I', 4, 1, 2, 3, 4))

    def test_rejects_out_of_bounds_unaligned_or_excessive_requests(self):
        for address, count in ((0xfff, 1), (0x1001, 1), (0x100c, 2), (0x1000, 0), (0x1000, 4097)):
            with self.subTest(address=address, count=count), self.assertRaises(ValueError):
                extract(bytes(16), 0x1000, address, count)


if __name__ == '__main__':
    unittest.main()
