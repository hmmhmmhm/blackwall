import copy
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_iom6 as iom


class OriginalBootIom6(unittest.TestCase):
    def test_only_candidate_retention_pc_and_passive_observers_are_derived(self):
        profile, components = iom.original.inputs()
        for lane, changed in (('stock24', set()), ('faceclaw38', {'board.repl', 'strict.cs', 'run.py'})):
            base = iom.gpio27.derive(profile, components, lane)
            actual = iom.derive(profile, components, lane)
            self.assertEqual({name for name in base if base[name] != actual[name]}, changed)
            if lane == 'faceclaw38':
                self.assertEqual(base['board.repl'], actual['board.repl'].replace(
                    b'cqStartupRetentionPc: 0x57ab2a', b'cqStartupRetentionPc: 0x581e82'))
                self.assertTrue(actual['strict.cs'].startswith(base['strict.cs']))

    def test_retention_requires_original_store_and_single_epoch_consumption(self):
        before = dict(sequence=2, instructions=10, pc=iom.PC, lr=iom.CALL + 5, sp=0x200489a0, vtor=0x438000, r1=0x40056000,
                      handle=iom.HANDLE, module=6, saved=0, reads=0, epoch=1, last_epoch=-1, flags=0,
                      global_input=-1, power_on=1, clock=0x1201, spi=0, dma_trigger=2, submodule=0x20,
                      config=2, software=64, pause_enable=0, irq_mask=0, current=0, end=0, spi_quiescent=1)
        after = dict(before, instructions=12, pc=iom.STORE_AFTER, r1=iom.REPRESENTATIVE, saved=iom.REPRESENTATIVE,
                     reads=1, last_epoch=1, flags=iom.REPRESENTATIVE)
        result = dict(read_hits=1, store_hits=1, before=before, after=after, reads=1, global_input=-1, per_disable=True, budget=1)
        events = [dict(label='gpio27-startup-bypass', sequence=1)]
        events.extend(dict(label=label, pc=pc, sequence=index) for index, (label, pc) in enumerate(iom.POINTS, 2))
        native = {'events': events}
        offset = iom.HANDLE + 0x884 - 0x20000000
        raw = bytes(offset) + struct.pack('<I', iom.REPRESENTATIVE)
        self.assertTrue(iom.verify_retention(result, native, raw))
        self.assertFalse(iom.verify_retention(result, {'events': events[:-1]}, raw))
        for snapshot, key, value in (
            ('before', 'lr', 0), ('before', 'clock', 0), ('before', 'last_epoch', 1),
            ('after', 'reads', 2), ('after', 'saved', 0), ('after', 'last_epoch', -1),
        ):
            with self.subTest(snapshot=snapshot, key=key):
                changed = copy.deepcopy(result)
                changed[snapshot][key] = value
                with self.assertRaises(ValueError):
                    iom.verify_retention(changed, native, raw)
        with self.assertRaisesRegex(ValueError, 'stopped SRAM export'):
            iom.verify_retention(result, native, bytes(len(raw)))

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        'BLACKWALL_IOM6_MATCHED_CAPTURE', 'BLACKWALL_IOM6_XIP_CAPTURE',
        'BLACKWALL_IOM6_GPIO27_CAPTURE', 'BLACKWALL_IOM6_TEST_CAPTURE')), 'private captures needed')
    def test_native_capture_requires_raw_store_and_native_record(self):
        profile, components = iom.original.inputs()
        reference = iom.audit_reference(Path(os.environ['BLACKWALL_IOM6_MATCHED_CAPTURE']),
            Path(os.environ['BLACKWALL_IOM6_XIP_CAPTURE']), Path(os.environ['BLACKWALL_IOM6_GPIO27_CAPTURE']),
            profile, components)
        capture = Path(os.environ['BLACKWALL_IOM6_TEST_CAPTURE'])
        stock = iom.audit((capture / 'stock24').resolve(), profile, components, 'stock24', reference=reference)
        self.assertEqual(reference['frame_sha256'], stock['frame_sha256'])
        candidate = capture / 'faceclaw38'
        args = (candidate, profile, components, 'faceclaw38')
        report = iom.audit(*args, reference=reference)
        self.assertTrue(report['iom6_retention']['original_return_observed'])
        self.assertEqual('modeled-boundary', report['outcome'])

        original_read = Path.read_text

        def damaged_log(path, *args, **kwargs):
            text = original_read(path, *args, **kwargs)
            return text.replace(iom.RECORD, 'DAMAGED ') if path == candidate / 'renode.log' else text

        with patch.object(Path, 'read_text', damaged_log), self.assertRaises(ValueError):
            iom.audit(*args, reference=reference)

        original_bytes = Path.read_bytes

        def damaged_sram(path):
            data = original_bytes(path)
            if path == candidate / 'exports/main-state-sram.bin':
                offset = iom.HANDLE + 0x884 - 0x20000000
                return data[:offset] + bytes(4) + data[offset + 4:]
            return data

        with patch.object(Path, 'read_bytes', damaged_sram), self.assertRaisesRegex(ValueError, 'stopped SRAM'):
            iom.audit(*args, reference=reference)


if __name__ == '__main__':
    unittest.main()
