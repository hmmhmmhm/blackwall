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

    def test_rejects_non_object_completion_metadata(self):
        valid = {'captures': 1, 'initial_packing_batch_counts': [1],
                 'initial_packing_overflow': False,
                 'FirstPacked': {'index': 1, 'packing_submits_in_batch': 1},
                 'FirstDetailed': {'index': 1, 'packing_submits_in_batch': 1}}
        cases = [None, [], dict(valid, FirstPacked=['invalid']),
                 dict(valid, FirstDetailed=['invalid'])]
        with tempfile.TemporaryDirectory() as folder:
            for value in cases:
                with self.subTest(value=value):
                    try:
                        validate(Path(folder), value)
                    except Exception as error:
                        self.assertIsInstance(error, ValueError)
                    else:
                        self.fail('Invalid completion metadata was accepted')

    def test_sequence_and_same_event_guest_bytes_are_required(self):
        display = {'captures': 2, 'has_detail': False, 'initial_packing_batch_counts': [1, 1], 'initial_packing_overflow': False,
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

    def test_rejects_inconsistent_capture_counts_and_boolean_indices(self):
        display = {'captures': 2, 'has_detail': False, 'initial_packing_batch_counts': [1, 1],
                   'initial_packing_overflow': False,
                   'FirstPacked': {'index': 1, 'packing_submits_in_batch': 1},
                   'FirstDetailed': {'index': 2, 'packing_submits_in_batch': 1}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, frame in [('FirstPacked', bytes(576 * 288)),
                                ('FirstDetailed', bytes([1]) + bytes(576 * 288 - 1))]:
                (root / (name + '-frame.bin')).write_bytes(frame)
                (root / (name + '-guest.bin')).write_bytes(frame)
            self.assertEqual(validate(root, display)['FirstDetailed']['index'], 2)
            for label, field, value in [(None, 'captures', 1), (None, 'captures', True),
                                        ('FirstPacked', 'index', True),
                                        ('FirstDetailed', 'index', True),
                                        ('FirstPacked', 'packing_submits_in_batch', True),
                                        ('FirstDetailed', 'packing_submits_in_batch', True)]:
                with self.subTest(label=label, field=field, value=value):
                    import copy
                    invalid = copy.deepcopy(display)
                    (invalid if label is None else invalid[label])[field] = value
                    with self.assertRaises(ValueError):
                        validate(root, invalid)

    def test_supported_models_receive_first_frame_instrumentation(self):
        root = Path(__file__).resolve().parents[1]
        for model in ('faceclaw38', 'stock24'):
            with self.subTest(model=model):
                source = (root / 'models' / model / 'strict.cs').read_text()
                result = compose(source)
                self.assertEqual(result.count('public byte[] FirstDetailedFrame'), 1)
                self.assertEqual(result.count('FirstDetailedGuest=machine.SystemBus.ReadBytes'), 1)

    def test_unknown_model_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'anchors'):
            compose('unrecognized model')
