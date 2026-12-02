from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from boot_anchor_audit import compare_anchor

class BootAnchorAuditTests(unittest.TestCase):
    def test_window_equal_and_modified_are_distinct(self):
        reference=bytes(range(64));candidate=bytearray(reference)
        self.assertEqual(compare_anchor(reference,candidate,0x410010,16)['status'],'same-offset')
        candidate[16]^=1
        self.assertEqual(compare_anchor(reference,candidate,0x410010,16)['status'],'different')

    def test_candidate_truncation_and_bad_reference_are_distinct(self):
        self.assertEqual(compare_anchor(bytes(64),bytes(16),0x410020,16)['status'],'outside-candidate')
        with self.assertRaises(ValueError): compare_anchor(bytes(16),bytes(64),0x410020,16)

    def test_cli_documents_separate_boot_inputs(self):
        p=subprocess.run([sys.executable,str(ROOT/'blackwall'),'check-boot','--help'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn('--reference',p.stdout)
        self.assertIn('--boot-image',p.stdout)

if __name__=='__main__':unittest.main()
