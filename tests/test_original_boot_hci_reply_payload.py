"""Verify the shared payload hook and bounded continuation audit."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_reply_payload as payload


class ReplyPayloadAudit(unittest.TestCase):
    def test_preflight_uses_thumb_widths_and_reuses_shared_runtime_hook(self):
        fixture = b''.join(bytes.fromhex('00f000f8') if width==4 else bytes.fromhex('00bf')
                           for width in payload.WIDTHS)
        payload.verify_thumb_hooks(fixture)
        misplaced = tuple((label,pc+2 if i==0 else pc) for i,(label,pc) in enumerate(payload.POINTS))
        with self.assertRaisesRegex(ValueError,'instruction boundary'):
            payload.verify_thumb_hooks(fixture,misplaced)
        with self.assertRaisesRegex(ValueError,'instruction width'):
            payload.verify_thumb_hooks(b'\x00\xbf'+fixture[2:])
        profile,components = payload.original.inputs()
        stock = payload.derive(profile,components,'stock24')
        self.assertEqual(stock,payload.reply.derive(profile,components,'stock24'))
        generated = payload.derive(profile,components,'faceclaw38')
        self.assertEqual(generated['board.repl'],payload.reply.derive(profile,components,'faceclaw38')['board.repl'])
        self.assertEqual(generated['run.py'].count(b'hci-payload-return'),1)
