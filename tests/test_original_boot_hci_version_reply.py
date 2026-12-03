"""Preserve the pinned profiles while admitting only the scoped version reply."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_original_boot_hci_version_reply import derive, previous, original


class VersionReplyContract(unittest.TestCase):
    def test_stock_and_candidate_boards_remain_byte_identical(self):
        profile,components = original.inputs()
        self.assertEqual(derive(profile,components,'stock24'),previous.derive(profile,components,'stock24'))
        candidate = derive(profile,components,'faceclaw38')
        self.assertEqual(candidate['board.repl'],previous.derive(profile,components,'faceclaw38')['board.repl'])
        self.assertIn(b'HciVersionReplyComparison',candidate['strict.cs'])
        self.assertIn(b'HciReplyPayloadComparison.TryRead',candidate['strict.cs'])

    def test_version_completion_requires_consistent_guest_reply_copy_and_commits(self):
        import copy
        import hashlib
        from compare_original_boot_hci_version_reply import AFTER, EDGE_LEVELS, POINTS, TERMINAL, verify_evidence

        record={}
        times=(20,30,40,60)
        for step,(pc,after,time,phase) in enumerate(zip(
                POINTS,AFTER,times,('ReplyQueued','ReplyQueued','ReplyPayloadReady','Consumed')),1):
            before=dict(pc=pc,instructions=time,samples=71+step,ticks=time,peer=phase,
                        cs_known=True,cs_high=step!=3,ready=int(step!=4),header=0x0bc0,spi_word=0x0bc0,
                        vtor=0x438000,spi_completed=int(step>=3),spi_bytes=2*int(step>=3))
            record[f'before{step}']=before
            record[f'after{step}']=dict(before,pc=after,instructions=time+1,samples=72+step,
                                        r0=0 if step==4 else 1<<21,last_read_pc=pc)
        version=b'\x04\x03\x02\x01'
        response=bytes.fromhex('040e080101fd00')+version
        value=int.from_bytes(version,'little')
        record['received']=dict(pc=0x54a3ee,instructions=50,peer='AwaitReplyRelease',r0=0,length=11,
                                direction=1,rx_buffer=0x20048790,spi_completed=2,spi_bytes=13,reply_sha256=hashlib.sha256(response).hexdigest())
        record['copied']=dict(pc=0x549edc,instructions=70,r0=0,version=value)
        record['log_call']=dict(pc=0x549f04,instructions=75,version=value)
        record['terminal']=dict(pc=TERMINAL,instructions=80,ticks=80,version=value,headers=5,
                                payloads=5,frames=5,payload_bytes=30,commands=2,replies=2,aborts=0)
        native=dict(pc=TERMINAL,vtor=0x438000,instructions=80,virtual_ticks=80,events_dropped=0,halted=True,cfsr=0,hfsr=0)
        edges=[[0,0x48a81c if level else 0x48a804,time,level]
               for time,level in zip([*range(11),35,55],EDGE_LEVELS)]
        ram=bytearray(0x774b0)
        ram[0x774ac:]=version
        uart={'uarts':[{'tx':list(b'BLE FW Ver: 1.2.3.4')}]}
        self.assertEqual(value,verify_evidence(record,native,edges,ram,response,uart,version)['version_word'])
        for name,field,other in (('before3','peer','PayloadReady'),('after4','samples',73),
                                 ('received','reply_sha256','0'*64),('copied','version',0),
                                 ('terminal','replies',1)):
            altered=copy.deepcopy(record)
            altered[name][field]=other
            with self.subTest(name=name,field=field), self.assertRaises(ValueError):
                verify_evidence(altered,native,edges,ram,response,uart,version)
        for corrupted in (list(reversed(edges)),edges[:-1],edges[:12]+[edges[11]]):
            with self.assertRaises(ValueError):
                verify_evidence(record,native,corrupted,ram,response,uart,version)
        with self.assertRaises(ValueError):
            verify_evidence(record,native,edges,ram,b'\0'*11,uart,version)

    def test_saved_capture_rejects_changed_raw_reply_and_sixth_retention(self):
        import copy
        import json
        import os
        import tempfile
        from compare_original_boot_hci_version_reply import (
            NAME, RECORD, audit, boot, verify_evidence, verify_native_branches, verify_retention,
        )

        root=os.getenv('BLACKWALL_HCI_VERSION_REPLY_CAPTURE')
        if not root:
            self.skipTest('requires a retained private version reply capture')
        folder=Path(root)/'faceclaw38'
        profile,components=original.inputs()
        self.assertEqual(audit(folder,profile,components,'faceclaw38')['outcome'],'version-reply-complete')
        read=lambda name,marker: previous.confirm.read_logged(folder,name,marker)
        exports=folder/'exports'
        native=boot.read_json(exports/'boot-reset.json')
        ram=(exports/'main-state-sram.bin').read_bytes()
        response=(exports/'hci-version-reply-rx.bin').read_bytes()
        body=read(NAME,RECORD)
        with tempfile.TemporaryDirectory() as scratch:
            isolated=Path(scratch)
            (isolated/'exports').mkdir()
            (isolated/'renode.log').write_text(RECORD+json.dumps(body)+'\n')
            altered=copy.deepcopy(body)
            altered['before3']['peer']='Queued'
            boot.write_json(isolated/'exports'/NAME,altered)
            with self.assertRaisesRegex(ValueError,'differs'):
                previous.confirm.read_logged(isolated,NAME,RECORD)
        header=previous.idle.payload.header
        edges=read(header.NAME,header.RECORD)['chip_select']
        uart=read('retry-diagnostic.json','BLACKWALL_BOOT_DIAGNOSTIC ')
        with self.assertRaisesRegex(ValueError,'response'):
            verify_evidence(body,native,edges,ram,response[:-1]+bytes([response[-1]^1]),uart,response[-4:])
        with self.assertRaisesRegex(ValueError,'commits'):
            verify_evidence(body,native,edges[:11]+[edges[11],edges[11]],ram,response,uart,response[-4:])

        tampered=copy.deepcopy(native)
        highs=[e for e in tampered['events'] if e['label']=='hci-reply-payload-high']
        highs[-1]['r0']=0
        with self.assertRaisesRegex(ValueError,'branches'):
            verify_native_branches(tampered)

        iom=header.reset.iom
        retention=read(iom.NAME,iom.RECORD)
        peer=read(previous.idle.payload.NAME,previous.idle.payload.RECORD)
        first_idle=read(previous.reply_idle.NAME,previous.reply_idle.RECORD)
        verify_retention(native,peer,retention,first_idle,ram)
        for field in ('read_hits','store_hits','reads','budget'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'retention'):
                verify_retention(native,peer,dict(retention,**{field:2}),first_idle,ram)
        for field in ('sequence','pc','r0'):
            altered=copy.deepcopy(native)
            altered['events'][-1][field]=altered['events'][-2][field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'retention'):
                verify_retention(altered,peer,retention,first_idle,ram)
        saved=previous.idle.IOM_HANDLE+0x884-0x20000000
        invalid=ram[:saved]+b'\0'*4+ram[saved+4:]
        with self.assertRaisesRegex(ValueError,'retention'):
            verify_retention(native,peer,retention,first_idle,invalid)
