"""Confirm boot provenance and reject altered observer or retention evidence."""

import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_write_confirm as confirm


class ConfirmAudit(unittest.TestCase):
    def test_instruction_boundaries_and_generated_board(self):
        data = bytes.fromhex('0068 c0f34050 0028 01d1 0020 56e0 0025')
        confirm.verify_thumb_hooks(data)
        points = list(confirm.POINTS)
        points[0] = (points[0][0],confirm.AFTER+2)
        with self.assertRaisesRegex(ValueError,'Thumb instruction boundary'):
            confirm.verify_thumb_hooks(data,tuple(points))
        with self.assertRaisesRegex(ValueError,'opcode'):
            confirm.verify_thumb_hooks(data[:-1]+b'\xff')
        profile,components = confirm.original.inputs()
        self.assertEqual(confirm.derive(profile,components,'stock24'),
                         confirm.ready.derive(profile,components,'stock24'))
        self.assertIn(b'writePc: 0x549fce\n    writeConfirmPc: 0x549fdc\n    replyWaitPc: 0x501d48',
                      confirm.derive(profile,components,'faceclaw38')['board.repl'])

    def test_three_ordered_retention_pairs_are_required(self):
        record = {'after':{'r0':0}}
        peer = {'retention_reads':3}
        events = []
        for i in range(3):
            if i:
                events.append(dict(label=('hci-idle-branch-low' if i==1 else confirm.POINTS[-1][0]),
                                   sequence=len(events)))
            for (label,pc),r0 in zip(confirm.idle.IOM_POINTS,(confirm.idle.IOM_HANDLE,0)):
                events.append(dict(label=label,pc=pc,r0=r0,sequence=len(events)))
        self.assertEqual(confirm.verify_cleanup_retention(record,{'events':events},peer),2)
        for altered in (events[:-1],events+[events[-1]],events[:6]+[dict(events[6],sequence=1)]+events[7:]):
            with self.assertRaises(ValueError):
                confirm.verify_cleanup_retention(record,{'events':altered},peer)
        with self.assertRaises(ValueError):
            confirm.verify_cleanup_retention(record,{'events':events},{'retention_reads':2})

    def test_confirm_requires_raw_high_and_advances_one_sample(self):
        source = dict(pc=confirm.ready.AFTER_LOAD,r0=1<<21,last_read_pc=confirm.ready.PC,samples=65,
                      instructions=100,ticks=100,r5=0,length=9,command=confirm.ready.COMMAND,
                      sp=0x20048790,lr=0x549fb7,vtor=0x438000,peer='WriteHeaderReady',cs_known=True,
                      cs_high=False,ready=1,position=4,headers=1,payloads=1,payload_bytes=4,frames=1,
                      aborts=0,write_headers=0,command_bytes=0,replies=0,pending=False,
                      command_sha256=confirm.ready.COMMAND_SHA)
        before = dict(source,pc=confirm.CONFIRM,r0=confirm.ready.ADDRESS,instructions=104,ticks=104)
        after = dict(before,pc=confirm.AFTER,r0=1<<21,last_read_pc=confirm.CONFIRM,samples=66,
                     instructions=105,ticks=105)
        native = dict(pc=0x54a6a0,instructions=110,virtual_ticks=110,guards=[],events=[
            dict(label='hci-write-ready-confirm',sequence=0),
            *[dict(label=label,pc=pc,sequence=i,r0=r0)
              for i,((label,pc),r0) in enumerate(zip(confirm.POINTS,(1<<21,1,1)),1)]])
        header = {'chip_select':[[1,0,1,1],[2,0,2,0],[3,0,3,1],[4,0x48a804,4,0]]}
        self.assertTrue(confirm.verify_confirm(dict(before=before,after=after),dict(after=source),native,header))
        for key,value in (('r0',0),('samples',65),('cs_high',True),('command_bytes',1),('write_headers',1)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                confirm.verify_confirm(dict(before=before,after=dict(after,**{key:value})),dict(after=source),native,header)
        copy_native = copy.deepcopy(native)
        copy_native['events'][-1]['sequence'] = 1
        with self.assertRaises(ValueError):
            confirm.verify_confirm(dict(before=before,after=after),dict(after=source),copy_native,header)
