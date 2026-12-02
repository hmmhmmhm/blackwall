import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from frame_comparison import compare, compare_conditions, compare_pixels, validate_pc_observations, evaluate_expectation, difference_mask

class FrameComparisonTests(unittest.TestCase):
    def fixture(self):
        return {'scenario':'stimulus-driven-boot-reset','renode_image':'image','runtime_sha256':'runtime',
                'model_sha256':{'strict.cs':'a','board.repl':'b','probe.resc':'c'},'boot_sha256':'boot',
                'experimental_shared_iom':True,'display_wait_ms':500,'startup_wait_seconds':120,
                'profile':{'main_sha256':'a','wake':{'raw_sha256':'a','hook':123}}}

    def test_candidate_identity_is_not_a_scenario_difference(self):
        a=self.fixture();b=copy.deepcopy(a);b['profile']['main_sha256']='b';b['profile']['wake']['raw_sha256']='b'
        self.assertEqual(compare_conditions(a,b),[])

    def test_changed_profile_or_runtime_is_incomparable(self):
        a=self.fixture();b=copy.deepcopy(a);b['profile']['wake']['hook']=124;b['runtime_sha256']='other'
        self.assertEqual(set(compare_conditions(a,b)),{'profile','runtime_sha256'})

    def test_absent_required_conditions_are_not_treated_as_equal(self):
        a=self.fixture();b=copy.deepcopy(a);del a['runtime_sha256'];del b['runtime_sha256']
        self.assertIn('runtime_sha256',compare_conditions(a,b))

    def test_optional_instruction_observations_require_matching_addresses_and_order(self):
        points=[{'label':'custom-start','address':0x601a6c,'hits':1,'first':3},
                {'label':'custom-end','address':0x601a70,'hits':1,'first':4}]
        result=validate_pc_observations([0x601a6c,0x601a70],points)
        self.assertTrue(result['ordered'])
        points[1]['first']=2
        self.assertFalse(validate_pc_observations([0x601a6c,0x601a70],points)['ordered'])
        points[1]['address']=0x601a72
        with self.assertRaises(ValueError):validate_pc_observations([0x601a6c,0x601a70],points)

    def test_pixel_difference_and_missing_frame(self):
        a=bytes([0,1,2]);b=bytes([0,2,2])
        self.assertEqual(compare_pixels(a,b)['different_pixels'],1)
        self.assertIsNone(compare_pixels(a,None))
        with self.assertRaises(ValueError):compare_pixels(a,b'xx')

    def test_difference_mask_marks_only_changed_pixels(self):
        self.assertEqual(difference_mask(bytes([0,1,2]),bytes([0,2,2])),bytes([0,15,0]))
        self.assertIsNone(difference_mask(bytes([0]),None))
        with self.assertRaises(ValueError):difference_mask(bytes([0]),bytes([0,1]))

    def test_report_includes_mobile_viewport_and_bounded_content(self):
        frame=bytes(576*288);condition=self.fixture();summary={'frame_valid':True}
        with tempfile.TemporaryDirectory() as folder, patch('frame_comparison.load_capture',return_value=(condition,summary,frame)):
            report=compare('left','right',Path(folder)/'report')
            html=report.read_text()
        self.assertIn('name="viewport"',html)
        self.assertIn('max-width:100%',html)
        self.assertIn('overflow-wrap:anywhere',html)

    def test_expected_pixel_outcome_requires_comparable_captures(self):
        self.assertEqual(evaluate_expectation('different',True,{'different_pixels':1})['status'],'passed')
        self.assertEqual(evaluate_expectation('equal',True,{'different_pixels':1})['status'],'failed')
        self.assertEqual(evaluate_expectation('equal',True,{'different_pixels':0})['status'],'passed')
        self.assertEqual(evaluate_expectation('different',False,{'different_pixels':1})['status'],'incomparable')
        self.assertEqual(evaluate_expectation('different',True,None)['status'],'frame-unavailable')

if __name__=='__main__':unittest.main()
