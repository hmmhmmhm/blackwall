import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('anchors',Path(__file__).parents[1]/'tools/compare_firmware_anchors.py')
anchors=importlib.util.module_from_spec(spec);spec.loader.exec_module(anchors)

class AnchorTests(unittest.TestCase):
    def test_same_moved_and_missing_are_distinct(self):
        source=b'abcdefgh' + b'01234567' + b'ABCDEFGH'
        self.assertEqual(anchors.compare(source,source,8,8)['status'],'same-offset')
        self.assertEqual(anchors.compare(source,b'--'+source,8,8)['status'],'moved-unique')
        self.assertEqual(anchors.compare(source,b'x'*len(source),8,8)['status'],'missing')

    def test_repeated_pattern_is_ambiguous_even_if_original_offset_matches(self):
        source=b'abcdefgh' + b'01234567' + b'ABCDEFGH'
        result=anchors.compare(source,source+b'01234567',8,8)
        self.assertEqual(result['status'],'ambiguous')
        self.assertTrue(result['same_offset'])

    def test_out_of_bounds_reference_is_rejected(self):
        with self.assertRaises(ValueError):anchors.compare(b'short',b'short',4,8)

if __name__=='__main__':unittest.main()
