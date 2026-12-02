import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_gpio27 as gpio


class OriginalBootGpio27(unittest.TestCase):
    def test_only_candidate_model_and_runtime_are_derived(self):
        profile, components = gpio.original.inputs()
        for lane, expected in (('stock24', set()), ('faceclaw38', {'strict.cs', 'run.py'})):
            base = gpio.xip.derive(profile, components, lane)
            actual = gpio.derive(profile, components, lane)
            self.assertEqual(set(base), set(actual))
            self.assertEqual(expected, {name for name in base if base[name] != actual[name]})

    def test_audits_native_startup_context_and_branch(self):
        sp = 0x203696e8
        result = dict(sample=[0x48a7a4, 0x5574d1, 27, 0x40010404, 0, sp, sp,
                              0x438000, 0x52f0c3, 0x53, 0x08000000, 1, 0],
                      touch_reads=1, touch_budget=2, falling_edges=0)
        events = [dict(label='xip-cleared-1', sequence=1)]
        for index in (0, 1, 2, 4):
            label, pc = gpio.POINTS[index]
            events.append(dict(label=label, pc=pc, sequence=len(events) + 1, r0=int(index == 4)))
        native = {'events': events}
        self.assertTrue(gpio.verify_startup(result, native))
        self.assertFalse(gpio.verify_startup(result, {'events': events[:-1]}))
        for index, invalid in ((1, 0), (2, 26), (3, 0), (5, sp + 4), (8, 0), (9, 0), (10, 0), (11, 2)):
            with self.subTest(index=index):
                changed = copy.deepcopy(result)
                changed['sample'][index] = invalid
                with self.assertRaises(ValueError):
                    gpio.verify_startup(changed, native)
        with self.assertRaisesRegex(ValueError, 'original GPIO27 startup branch'):
            gpio.verify_startup(result, {'events': events[:-1] + [
                dict(label='gpio27-low-service', pc=gpio.POINTS[3][1], sequence=5, r0=0)]})

    @unittest.skipUnless(
        all(os.environ.get(name) for name in ('BLACKWALL_GPIO27_MATCHED_CAPTURE',
            'BLACKWALL_GPIO27_XIP_CAPTURE', 'BLACKWALL_GPIO27_TEST_CAPTURE')),
        'private captures needed')
    def test_audits_prior_stop_and_current_frame_and_rejects_missing_native_record(self):
        profile, components = gpio.original.inputs()
        reference = gpio.audit_reference(Path(os.environ['BLACKWALL_GPIO27_MATCHED_CAPTURE']),
            Path(os.environ['BLACKWALL_GPIO27_XIP_CAPTURE']), profile, components)
        capture = Path(os.environ['BLACKWALL_GPIO27_TEST_CAPTURE'])
        stock = gpio.audit(capture / 'stock24', profile, components, 'stock24', reference=reference)
        self.assertEqual(reference['frame_sha256'], stock['frame_sha256'])
        candidate = capture / 'faceclaw38'
        args = (candidate, profile, components, 'faceclaw38')
        report = gpio.audit(*args, reference=reference)
        self.assertTrue(report['gpio27_startup']['original_high_branch'])
        self.assertEqual('modeled-boundary', report['outcome'])
        original_read = Path.read_text

        def damaged(path, *args, **kwargs):
            text = original_read(path, *args, **kwargs)
            return text.replace(gpio.RECORD, 'DAMAGED ') if path == candidate / 'renode.log' else text

        with patch.object(Path, 'read_text', damaged), self.assertRaises(ValueError):
            gpio.audit(*args, reference=reference)


if __name__ == '__main__':
    unittest.main()
