"""Losslessly represent a 576 x 288 guest A8 buffer as an 8-bit grayscale PNG."""
import struct
import zlib


def frame_png(frame):
    if not isinstance(frame, bytes) or len(frame) != 576 * 288:
        raise ValueError('Invalid 576 x 288 A8 frame')

    def chunk(kind, data):
        return (struct.pack('>I', len(data)) + kind + data
                + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff))

    raw = b''.join(b'\x00' + frame[y:y + 576] for y in range(0, len(frame), 576))
    header = struct.pack('>IIBBBBB', 576, 288, 8, 0, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
