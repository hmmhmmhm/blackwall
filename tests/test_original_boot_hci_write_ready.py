"""Regression tests for the scoped write-ready audit."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_write_ready as ready


class WriteReadyAudit(unittest.TestCase):
    def setUp(self):
        self.command = b'verify me'
        self.digest = hashlib.sha256(self.command).hexdigest()
        self.patch = patch.object(ready, 'COMMAND_SHA', self.digest)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.idle = {'after': {'samples': 64, 'instructions': 50, 'ticks': 50}}
        before = dict(pc=ready.PC, r0=ready.ADDRESS, r5=0, length=9, command=ready.COMMAND,
                      sp=0x20048790, lr=0x549FB7, vtor=0x438000, peer='WriteHeaderReady',
                      cs_known=True, cs_high=False, ready=1, position=4, headers=1, payloads=1,
                      payload_bytes=4, frames=1, aborts=0, write_headers=0, command_bytes=0,
                      replies=0, pending=False, command_sha256=self.digest, samples=64,
                      instructions=60, ticks=60, last_read_pc=ready.idle.IDLE)
        after = dict(before, pc=ready.PC+2, r0=1 << 21, samples=65,
                     instructions=61, last_read_pc=ready.PC)
        self.result = dict(before=before, after=after)
        self.header = {'chip_select': [[10,0,10,1], [20,0,20,0], [40,0,40,1], [55,0x48A804,55,0]]}
        self.native = dict(pc=ready.CONFIRM, instructions=66, virtual_ticks=65,
                           guards=[dict(name='guard', address=ready.ADDRESS, width=4, operation='read', accesses=1)])
        self.native['events'] = [
            dict(label='hci-write-ready-'+label, pc=pc, sequence=seq, r0=r0)
            for seq,(label,pc,r0) in enumerate((('check',ready.PC,ready.ADDRESS),
                                                ('return',ready.PC+2,1<<21),
                                                ('confirm',ready.CONFIRM,ready.ADDRESS)))]
        self.ram = bytes(ready.COMMAND-0x20000000)+self.command

    def verify(self):
        return ready.verify_sample(self.result, self.native, self.header, self.ram, self.idle)

    def test_exact_word_and_strict_following_guard(self):
        self.assertTrue(self.verify())

    def test_raw_and_phase_tampering(self):
        original = copy.deepcopy(self.result)
        for key,value in (('peer','Queued'), ('cs_known',False), ('cs_high',True),
                          ('position',0), ('pending',True), ('write_headers',1), ('length',8),
                          ('lr',0x549fbb), ('command_sha256','00')):
            with self.subTest(key=key):
                self.result['before'][key] = value
                with self.assertRaises(ValueError):
                    self.verify()
                self.result = copy.deepcopy(original)
        self.ram = self.ram[:-1]+b'?'
        with self.assertRaises(ValueError):
            self.verify()

    def test_reordered_cs_or_guest_witness_rejected(self):
        self.header['chip_select'][-1][0] = 49
        with self.assertRaises(ValueError):
            self.verify()
        self.header['chip_select'][-1][0] = 55
        self.native['events'][-1]['sequence'] = 0
        with self.assertRaises(ValueError):
            self.verify()

    def test_stock_generated_inputs_and_confirm_pc_unchanged(self):
        profile, components = ready.original.inputs()
        self.assertEqual(ready.derive(profile, components, 'stock24'),
                         ready.idle.derive(profile, components, 'stock24'))
        candidate = ready.derive(profile, components, 'faceclaw38')
        self.assertIn(b'writePc: 0x549fce\n    writeConfirmPc: 0x501684', candidate['board.repl'])

    def test_hook_preflight_rejects_middle_of_thumb2_and_wrong_opcode(self):
        window = b''.join(opcode for _,opcode in ready.THUMB_STEPS)
        ready.verify_thumb_hooks(window)
        misplaced = (ready.POINTS[0], (ready.POINTS[1][0], ready.PC+4), ready.POINTS[2])
        with self.assertRaisesRegex(ValueError, 'Thumb instruction boundaries'):
            ready.verify_thumb_hooks(window, misplaced)
        with self.assertRaisesRegex(ValueError, 'observer opcode'):
            ready.verify_thumb_hooks(window[:-1]+b'\xff')

    def test_single_edited_export_fails_native_log_comparison(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            exports = folder/'exports'
            exports.mkdir()
            original = json.dumps(self.result)
            self.result['before']['cs_high'] = True
            (exports/ready.NAME).write_text(json.dumps(self.result))
            (folder/'renode.log').write_text(ready.RECORD+original+'\n')
            with self.assertRaisesRegex(ValueError, 'differs from its native log'):
                ready.audit(folder, None, None, 'faceclaw38', reference=None)

    def test_strict_stop_requires_one_guard_and_never_implies_high(self):
        self.result = dict(before=None, after=None)
        self.native['pc'] = ready.PC
        self.native['events'] = self.native['events'][:1]
        self.assertFalse(self.verify())
        self.native['guards'][0]['accesses'] = 2
        with self.assertRaises(ValueError):
            self.verify()
