"""Verify reply idle provenance and separation from the first idle read."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_reply_idle as idle


class ReplyIdleAudit(unittest.TestCase):
    def test_pin_and_separate_generated_owner(self):
        branch = b'pinned branch bytes'
        word = bytes.fromhex('d8f80000 c0f34050 0028 5dd0')
        with patch.object(idle.hashlib,'sha256') as sha:
            sha.return_value.hexdigest.return_value = '99c0c85a47332099bab709514fc79145886a6aeb66a758e2750aa6724dd48d1f'
            idle.verify_hooks(word,branch)
            with self.assertRaisesRegex(ValueError,'original branch path'):
                idle.verify_hooks(word,branch,after_pc=idle.AFTER+2)
            with self.assertRaisesRegex(ValueError,'opcode or width'):
                idle.verify_hooks(b'\x00'+word[1:],branch)
        profile,components = idle.original.inputs()
        self.assertEqual(idle.derive(profile,components,'stock24'),
                         idle.payload.derive(profile,components,'stock24'))
        candidate = idle.derive(profile,components,'faceclaw38')
        self.assertEqual(candidate['board.repl'],idle.payload.derive(profile,components,'faceclaw38')['board.repl'])
        self.assertIn(b'if(HciIdleComparison.TryRead(address,cfg,out var idleValue))return idleValue;',
                      candidate['strict.cs'])
        self.assertIn(b'HciReplyIdleComparison.TryRead(address,cfg,out var replyIdleValue)',
                      candidate['strict.cs'])
        self.assertEqual(candidate['run.py'].count(b"observer.AddPoint('hci-idle-return'"),1)
