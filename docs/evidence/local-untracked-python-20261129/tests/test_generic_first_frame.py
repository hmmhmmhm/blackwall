import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from generic_first_frame import compose, validate


class FirstFrameTests(unittest.TestCase):
    def test_no_completion_does_not_validate_as_a_frame(self):
        display = {'initial_packing_batch_counts': [], 'initial_packing_overflow': False,
                   'FirstPacked': {}, 'FirstDetailed': {}}
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'unavailable or ambiguous'):
                validate(Path(folder), display)

    def test_completion_counters_reject_booleans_and_non_objects(self):
        valid = {'initial_packing_batch_counts': [1], 'initial_packing_overflow': False,
                 'FirstPacked': {'index': 1, 'packing_submits_in_batch': 1},
                 'FirstDetailed': {'index': 1, 'packing_submits_in_batch': 1}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            frame = bytes([1]) + bytes(576 * 288 - 1)
            for name in ('FirstPacked', 'FirstDetailed'):
                (root / (name + '-frame.bin')).write_bytes(frame)
                (root / (name + '-guest.bin')).write_bytes(frame)
            self.assertEqual(validate(root, valid)['FirstDetailed']['index'], 1)
            for name, field in [('FirstPacked', 'index'), ('FirstPacked', 'packing_submits_in_batch'),
                                ('FirstDetailed', 'packing_submits_in_batch')]:
                value = dict(valid, **{name: dict(valid[name], **{field: True})})
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    validate(root, value)
            with self.assertRaises(ValueError):
                validate(root, dict(valid, FirstPacked=['not-an-object']))
    def test_sequence_and_same_event_guest_bytes_are_required(self):
        display = {'initial_packing_batch_counts': [1, 1], 'initial_packing_overflow': False,
                   'FirstPacked': {'index': 1, 'packing_submits_in_batch': 1},
                   'FirstDetailed': {'index': 2, 'packing_submits_in_batch': 1}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, frame in [('FirstPacked', bytes(576 * 288)),
                                ('FirstDetailed', bytes([1]) + bytes(576 * 288 - 1))]:
                (root / (name + '-frame.bin')).write_bytes(frame)
                (root / (name + '-guest.bin')).write_bytes(frame)
            self.assertEqual(validate(root, display)['FirstDetailed']['index'], 2)
            display['initial_packing_batch_counts'] = [2, 1]
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                validate(root, display)
            display['initial_packing_batch_counts'] = [1, 1]
            (root / 'FirstDetailed-guest.bin').write_bytes(bytes(576 * 288))
            with self.assertRaisesRegex(ValueError, 'guest read'):
                validate(root, display)

    def test_unknown_model_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'anchors'):
            compose('unrecognized model')
