import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from test_package import bundle

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'blackwall'


def main_payload():
    payload = bytearray(64)
    struct.pack_into('<I', payload, 0, len(payload))
    struct.pack_into('<I', payload, 20, 0x438000)
    struct.pack_into('<II', payload, 32, 0x20010000, 0x438009)
    struct.pack_into('<I', payload, 4, zlib.crc32(payload[8:]))
    return bytes(payload)


class ExtractMainTests(unittest.TestCase):
    def invoke(self, package, output):
        return subprocess.run([sys.executable, str(CLI), 'extract-main', '--package', str(package),
                               '--output', str(output)], capture_output=True, text=True)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'requires POSIX FIFO')
    def test_nonregular_package_is_rejected_without_waiting(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/'package.fifo'; output = Path(directory)/'main.bin'
            os.mkfifo(source)
            result = subprocess.run([sys.executable, str(CLI), 'extract-main', '--package', str(source),
                                     '--output', str(output)], capture_output=True, text=True, timeout=3)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('regular file', result.stderr)
            self.assertFalse(output.exists())

    def test_oversized_package_is_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/'large.bin'; output = Path(directory)/'main.bin'
            with source.open('wb') as f:
                f.truncate(32 * 1024 * 1024 + 1)
            result = self.invoke(source, output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('exceeds 32 MiB', result.stderr)
            self.assertFalse(output.exists())

    def test_extracts_only_raw_main_and_reports_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); payload = main_payload(); source = root/'input.bin'; out = root/'main.bin'
            source.write_bytes(bundle(payload, 'ota/s200_firmware_ota.bin', 0))
            result = self.invoke(source, out)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(out.read_bytes(), payload[32:])
            self.assertEqual(json.loads(result.stdout)['raw_bytes'], len(payload)-32)

    def test_corrupt_package_and_missing_main_do_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'input.bin';out=root/'main.bin'
            damaged=bytearray(bundle(main_payload(), 'ota/s200_firmware_ota.bin', 0));damaged[-1]^=1
            for data in (damaged,bundle()):
                source.write_bytes(data);result=self.invoke(source,out)
                self.assertNotEqual(result.returncode,0)
                self.assertFalse(out.exists())

    def test_stack_outside_emulated_sram_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'input.bin';out=root/'main.bin'
            payload=bytearray(main_payload())
            struct.pack_into('<I',payload,32,0x20380008)
            struct.pack_into('<I',payload,4,zlib.crc32(payload[8:]))
            source.write_bytes(bundle(payload,'ota/s200_firmware_ota.bin',0))
            result=self.invoke(source,out)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('emulated memory map',result.stderr)
            self.assertFalse(out.exists())

    def test_extract_boot_validates_vectors_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'input.bin';out=root/'boot.bin'
            raw=struct.pack('<II',0x20010000,0x410009)+bytes(16)
            source.write_bytes(bundle(raw))
            args=[sys.executable,str(CLI),'extract-boot','--package',str(source),'--output',str(out)]
            result=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(out.read_bytes(),raw)
            self.assertEqual(json.loads(result.stdout)['load_address'],0x410000)
            result=subprocess.run(args,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(out.read_bytes(),raw)

    def test_extract_boot_rejects_bad_vectors_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'input.bin';out=root/'boot.bin'
            source.write_bytes(bundle(struct.pack('<II',0x20010000,0x438009)+bytes(16)))
            result=subprocess.run([sys.executable,str(CLI),'extract-boot','--package',str(source),
                                   '--output',str(out)],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse(out.exists())

    def test_probe_accepts_package_directly_without_firmware_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'input.bin'
            source.write_bytes(bundle(main_payload(),'ota/s200_firmware_ota.bin',0))
            result=subprocess.run([sys.executable,str(CLI),'probe-main','--package',str(source),
                                   '--board','stock24','--preflight'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads(result.stdout)
            self.assertFalse(report['executed'])
            self.assertEqual(report['package']['package_sha256'],__import__('hashlib').sha256(source.read_bytes()).hexdigest())
            self.assertEqual(report['input']['size'],len(main_payload())-32)
            self.assertEqual(list(Path(directory).iterdir()),[source])

    def test_package_boot_conflicts_with_explicit_boot(self):
        result=subprocess.run([sys.executable,str(CLI),'probe-main','--package','missing.bin',
                               '--package-boot','--boot-image','boot.bin','--preflight'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('cannot combine',result.stderr.lower())

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'input.bin';out=root/'main.bin'
            source.write_bytes(bundle(main_payload(), 'ota/s200_firmware_ota.bin', 0));out.write_bytes(b'preserve')
            self.assertNotEqual(self.invoke(source,out).returncode,0)
            self.assertEqual(out.read_bytes(),b'preserve')

if __name__ == '__main__': unittest.main()
