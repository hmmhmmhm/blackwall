"""Verify reply-ready observer provenance and ordered GPIO commits."""

import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_reply_ready as reply


class ReplyReadyAudit(unittest.TestCase):
    def test_preflight_and_stock_inputs(self):
        bytes_ = b''.join(bytes.fromhex(opcode) for opcode in reply.STEPS)
        reply.verify_thumb_hooks(bytes_)
        altered = tuple((label,pc+2 if i==1 else pc) for i,(label,pc) in enumerate(reply.POINTS))
        with self.assertRaisesRegex(ValueError,'instruction boundaries'):
            reply.verify_thumb_hooks(bytes_,altered)
        with self.assertRaisesRegex(ValueError,'opcode'):
            reply.verify_thumb_hooks(bytes_[:-1]+b'\x00' if bytes_[-1] else bytes_[:-1]+b'\xff')
        profile,components = reply.original.inputs()
        self.assertEqual(reply.derive(profile,components,'stock24'),
                         reply.confirm.derive(profile,components,'stock24'))
        self.assertIn(b'writePc: 0x549fce\n    writeConfirmPc: 0x549fdc\n    replyWaitPc: 0x54a6a0',
                      reply.derive(profile,components,'faceclaw38')['board.repl'])

    def test_six_strictly_ordered_commits_include_the_second_low(self):
        valid = [[i,0x48a81c if level else 0x48a804,i,level] for i,level in enumerate((1,0,1,0,0,1),1)]
        self.assertTrue(reply.verify_commits(valid))
        simultaneous = copy.deepcopy(valid)
        simultaneous[4][0] = simultaneous[3][0]
        inverted = copy.deepcopy(valid)
        inverted[4][2] = inverted[3][2]-1
        wrong_pc = copy.deepcopy(valid)
        wrong_pc[4][1] = 0x48a81c
        for rows in (valid[:4]+valid[5:],valid+[valid[5]],simultaneous,inverted,wrong_pc):
            self.assertFalse(reply.verify_commits(rows))
