"""Check the provenance and audit of the second original write-ready read."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_version_write_ready as version


class VersionWriteReadyAudit(unittest.TestCase):
    def test_generated_stock_and_first_gate_inputs(self):
        profile,components=version.original.inputs()
        self.assertEqual(version.derive(profile,components,'stock24'),
                         version.reply_idle.derive(profile,components,'stock24'))
        candidate=version.derive(profile,components,'faceclaw38')
        self.assertEqual(candidate['board.repl'],version.reply_idle.derive(profile,components,'faceclaw38')['board.repl'])
        self.assertIn(b'HciWriteReadyComparison.TryRead(address,cfg,out var writeReadyValue)',candidate['strict.cs'])
        self.assertIn(b'HciVersionWriteReadyComparison.TryRead(address,cfg,out var versionReadyValue)',candidate['strict.cs'])

    def test_rejects_wrong_version_witness_and_stack(self):
        command=b'version 2'
        digest=hashlib.sha256(command).hexdigest()
        before=dict(pc=version.PC,r0=version.ready.ADDRESS,r4=0x2007713c,r5=0,length=9,
                    command=version.COMMAND,sp=version.STACK,lr=0x549fb7,vtor=0x438000,caller=0x54a1a9,
                    write_wrapper=0x54a687,version_caller=0x54ab05,header_request=0x42,
                    peer='WriteHeaderReady',cs_known=True,cs_high=False,ready=1,position=15,headers=3,payloads=3,
                    frames=3,payload_bytes=19,commands=1,write_headers=1,command_bytes=0,replies=1,aborts=0,
                    runtime_events=0,pending=False,spi_quiescent=True,version_scenario=True,command_sha256=digest,
                    samples=70,last_read_pc=version.reply_idle.PC,instructions=100,ticks=100)
        after=dict(before,pc=version.AFTER,r0=1<<21,samples=71,last_read_pc=version.PC,instructions=101,ticks=101)
        sequence=(version.ready.POINTS[0],version.ready.POINTS[1],('hci-version-write-ready-high',version.HIGH),version.ready.POINTS[2])
        native=dict(pc=version.ready.CONFIRM,instructions=106,virtual_ticks=106,
                    guards=[dict(name='guard',address=version.ready.ADDRESS,width=4,operation='read',accesses=1)],
                    events=[dict(label='hci-idle-branch-low',sequence=0),dict(label='hci-idle-branch-low',sequence=1)])
        native['events'].extend(dict(label=label,pc=pc,sequence=i,r0=word)
            for i,((label,pc),word) in enumerate(zip(sequence,(version.ready.ADDRESS,1<<21,1,version.ready.ADDRESS)),2))
        previous={'after':dict(instructions=55,ticks=50,samples=70)}
        # The last three writes retain their original H/L sequence, including a shared virtual tick.
        header={'chip_select':[[tick,0x48a81c if level else 0x48a804,i,level]
            for tick,i,level in zip((1,2,3,4,5,6,7,7,60),(1,2,3,4,5,6,7,8,60),(1,0,1,0,0,1,0,1,0))]}
        ram=bytearray(0x48900)
        base=version.STACK-0x20000000
        offset=version.COMMAND-0x20000000
        ram[offset:offset+9]=command
        for where,value in ((4,0x42),(0x44,0x54a1a9),(0x1ac,0x54a687),(0x1cc,0x54ab05)):
            ram[base+where:base+where+4]=value.to_bytes(4,'little')
        with patch.object(version,'COMMAND_SHA',digest):
            self.assertTrue(version.verify_version_sample(dict(before=before,after=after),previous,native,header,ram))
            for key,value in (('peer','Queued'),('cs_high',True),('replies',0),('version_caller',0x54ab07),('samples',70)):
                with self.subTest(key=key),self.assertRaises(ValueError):
                    version.verify_version_sample(dict(before=before,after=dict(after,**{key:value})),previous,native,header,ram)
            ram[base+0x44]^=1
            with self.assertRaisesRegex(ValueError,'saved caller'):
                version.verify_version_sample(dict(before=before,after=after),previous,native,header,ram)

    def test_export_and_native_log_must_agree(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)
            (folder/'exports').mkdir()
            original={'before':{'samples':70},'after':{'samples':71}}
            spoofed={'before':{'samples':70},'after':{'samples':72}}
            (folder/'exports'/version.NAME).write_text(json.dumps(spoofed))
            (folder/'renode.log').write_text(version.RECORD+json.dumps(original)+'\n')
            with self.assertRaisesRegex(ValueError,'differs from the native log'):
                version.confirm.read_logged(folder,version.NAME,version.RECORD)
