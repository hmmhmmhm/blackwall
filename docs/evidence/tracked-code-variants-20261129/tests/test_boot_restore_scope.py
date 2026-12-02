"""Explicit offline boot-write scopes must not expand existing default/main rights."""
import sys
import tempfile
import types
from unittest.mock import patch
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from run_recovery_m55_writer import validate_write_scope, prepare_capture

class BootRestoreScopeTests(unittest.TestCase):
    def test_changed_boot_snapshot_requires_explicit_stock_boot(self):
        class Cpu:
            def mem_read(self, _address, size): return bytes(size)
        class Worker:
            def __init__(self, _candidate): self.cpu = Cpu()
        fake_unicorn = types.ModuleType('unicorn')
        fake_registers = types.ModuleType('unicorn.arm_const')
        fake_unicorn.arm_const = fake_registers
        fake_worker = types.ModuleType('emulate_recovery_worker')
        fake_worker.RecoveryWorker = Worker
        fake_worker.RamInvocationBoundary = type('RamInvocationBoundary', (Exception,), {})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); before = root/'before.bin'; output = root/'capture'
            data = bytearray(0x400000); data[0x10000] = 1; before.write_bytes(data)
            with patch.dict(sys.modules, {'unicorn': fake_unicorn, 'unicorn.arm_const': fake_registers,
                                          'emulate_recovery_worker': fake_worker}):
                with self.assertRaisesRegex(ValueError, 'Explicit pinned stock boot'):
                    prepare_capture(root/'candidate', output, bytes(149776), destination=0x410000,
                                    boot_restore=True, mram_before=before)
            self.assertFalse(output.exists())
    def test_boot_scope_requires_its_explicit_option(self):
        for dest,length in ((0x410000,149776),(0x434910,9968),(0x410000,159744)):
            validate_write_scope(dest,length,False,boot_restore=True)
            with self.assertRaises(ValueError):validate_write_scope(dest,length,False)
            with self.assertRaises(ValueError):validate_write_scope(dest,length,True)
    def test_no_option_mixing_or_arbitrary_ranges(self):
        for dest,length in ((0x438000,16),(0x438010,512),(0x7fe000,16),(0x410000,159760),(0x434910,9984),(0x410000,0)):
            with self.assertRaises(ValueError):validate_write_scope(dest,length,False,boot_restore=True)
        with self.assertRaises(ValueError):validate_write_scope(0x410000,159744,True,boot_restore=True)
        with self.assertRaises(ValueError):validate_write_scope(0x410000,159744,False,boot_restore=1)
if __name__=='__main__':unittest.main()
