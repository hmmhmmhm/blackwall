import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_gpio117 as gpio


class OriginalBootGpio117(unittest.TestCase):
    def test_only_candidate_reset_consumers_and_passive_hooks_are_derived(self):
        profile, components = gpio.original.inputs()
        for lane, changed in (('stock24', set()), ('faceclaw38', {'board.repl', 'strict.cs', 'run.py'})):
            base = gpio.iom.derive(profile, components, lane)
            actual = gpio.derive(profile, components, lane)
            self.assertEqual({name for name in base if base[name] != actual[name]}, changed)
            if lane == 'faceclaw38':
                self.assertEqual(base['board.repl'], actual['board.repl'].replace(
                    b'fallPc: 0x54a54a', b'fallPc: 0x501bf2').replace(
                    b'risePc: 0x54a572', b'risePc: 0x501c1a'))
                self.assertTrue(actual['strict.cs'].startswith(base['strict.cs']))

    def test_audits_time_qualified_samples_and_original_order(self):
        asserted = dict(pc=0x54a52c, held=1, released=0, asserted_at=100, writes=1)
        released = dict(asserted, pc=0x54a53a, held=0, released=1, released_at=101, writes=2)
        low = dict(released, pc=gpio.FALL + 2, last_pc=gpio.FALL, last_us=111, r0=0,
                   samples=2, r6=gpio.ADDRESS, vtor=0x438000)
        high = dict(low, pc=gpio.RISE + 2, last_pc=gpio.RISE, last_us=1101, r0=0x00200000, samples=4)
        outcome = dict(profile='nominal-reset-hypothesis', minimum_us=1, busy_us=10, ready_us=1000,
                       asserted=asserted, released=released, fall={'busy-low': low}, fall_reads=2,
                       rise={'ready-high': high}, rise_reads=2, samples=4)
        events = [dict(label='iom6-retention-return', sequence=1)]
        events.extend(dict(label=label, pc=pc, sequence=index, r0=value)
                      for index, ((label, pc), value) in enumerate(zip(gpio.POINTS, (93, 93, 0, 1)), 2))
        self.assertTrue(gpio.verify_reset(outcome, {'events': events}))
        self.assertFalse(gpio.verify_reset(outcome, {'events': events[:-1]}))
        for target, key, value in ((('released',), 'released_at', 100), (('fall', 'busy-low'), 'last_us', 110),
                                   (('rise', 'ready-high'), 'last_us', 1100),
                                   (('rise', 'ready-high'), 'r0', 0), ((), 'samples', 5)):
            with self.subTest(target=target, key=key):
                changed = copy.deepcopy(outcome)
                fields = changed
                for part in target:
                    fields = fields[part]
                fields[key] = value
                with self.assertRaises(ValueError):
                    gpio.verify_reset(changed, {'events': events})

    def test_same_pc_must_keep_the_full_abort_witness_and_one_clock_boundary(self):
        regs = [0] * 15 + [0x54a264]
        immediate = dict(ticks=11650931800, registers=regs, instructions=116509318, vtor=0x438000)
        timer = dict(immediate=immediate, start=0, stop=11651000000, paused=True, fired=False, pc=0x54a264)
        native = dict(virtual_ticks=timer['stop'], pc=timer['pc'], registers=regs[:],
                      instructions=immediate['instructions'], vtor=0x438000)
        gpio.verify_abort_clock(timer, native)
        for key, value in (('instructions', native['instructions'] + 1), ('vtor', 0x410000),
                           ('registers', [1] + regs[1:])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                gpio.verify_abort_clock(timer, dict(native, **{key: value}))
        for invalid in (11650931801, 11651100000, 11650931799):
            with self.subTest(ticks=invalid), self.assertRaises(ValueError):
                gpio.verify_abort_clock(dict(timer, stop=invalid), dict(native, virtual_ticks=invalid))

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        'BLACKWALL_GPIO117_MATCHED_CAPTURE', 'BLACKWALL_GPIO117_XIP_CAPTURE',
        'BLACKWALL_GPIO117_GPIO27_CAPTURE', 'BLACKWALL_GPIO117_IOM6_CAPTURE',
        'BLACKWALL_GPIO117_TEST_CAPTURE')), 'private captures needed')
    def test_audits_prior_boundary_and_current_native_evidence(self):
        profile, components = gpio.original.inputs()
        reference = gpio.audit_reference(Path(os.environ['BLACKWALL_GPIO117_MATCHED_CAPTURE']),
            Path(os.environ['BLACKWALL_GPIO117_XIP_CAPTURE']), Path(os.environ['BLACKWALL_GPIO117_GPIO27_CAPTURE']),
            Path(os.environ['BLACKWALL_GPIO117_IOM6_CAPTURE']), profile, components)
        capture = Path(os.environ['BLACKWALL_GPIO117_TEST_CAPTURE'])
        stock = gpio.audit((capture / 'stock24').resolve(), profile, components, 'stock24', reference=reference)
        self.assertEqual(reference['frame_sha256'], stock['frame_sha256'])
        candidate = capture / 'faceclaw38'
        args = (candidate, profile, components, 'faceclaw38')
        result = gpio.audit(*args, reference=reference)
        self.assertTrue(result['gpio117_reset']['original_handshake_observed'])
        self.assertEqual('modeled-boundary', result['outcome'])
        original_read = Path.read_text

        def damaged_log(path, *args, **kwargs):
            text = original_read(path, *args, **kwargs)
            return text.replace(gpio.RECORD, 'DAMAGED ') if path == candidate / 'renode.log' else text

        with patch.object(Path, 'read_text', damaged_log), self.assertRaises(ValueError):
            gpio.audit(*args, reference=reference)


if __name__ == '__main__':
    unittest.main()
