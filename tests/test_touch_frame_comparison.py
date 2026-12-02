import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from touch_frame_comparison import compare_raw_frames, select_pre_post


class TouchFrameComparisonTests(unittest.TestCase):
    def test_one_pixel_and_zero_pixel_differences(self):
        a = bytearray(576 * 288)
        b = bytearray(a)
        self.assertEqual(compare_raw_frames(a, b), 0)
        b[1234] = 1
        self.assertEqual(compare_raw_frames(a, b), 1)

    def test_equal_tick_is_excluded_and_sequence_breaks_ties(self):
        frames = [
            {'ticks': 10, 'sequence': 2}, {'ticks': 9, 'sequence': 4},
            {'ticks': 10, 'sequence': 1}, {'ticks': 11, 'sequence': 7},
            {'ticks': 11, 'sequence': 3},
        ]
        before, after = select_pre_post(frames, 10)
        self.assertEqual((before['ticks'], before['sequence']), (9, 4))
        self.assertEqual((after['ticks'], after['sequence']), (11, 3))

    def test_missing_temporal_side_is_returned_as_missing(self):
        self.assertEqual(select_pre_post([{'ticks': 5, 'sequence': 0}], 5), (None, None))
        self.assertEqual(select_pre_post([{'ticks': 4, 'sequence': 0}], 5)[1], None)
        self.assertEqual(select_pre_post([{'ticks': 6, 'sequence': 0}], 5)[0], None)

    def test_frames_must_have_expected_dimensions(self):
        with self.assertRaisesRegex(ValueError, '576×288'):
            compare_raw_frames(bytes(10), bytes(10))
        self.assertIsNone(compare_raw_frames(None, bytes(576 * 288)))

    def test_invalid_tick_and_sequence_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Touch tick'):
            select_pre_post([], True)
        with self.assertRaisesRegex(ValueError, 'frame tick'):
            select_pre_post([{'ticks': 1, 'sequence': -1}], 2)


if __name__ == '__main__':
    unittest.main()
