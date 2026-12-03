import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_idle as idle
import compare_original_boot_iom6 as iom


class OriginalBootHciIdle(unittest.TestCase):
    def test_preserves_stock_and_retargets_only_candidate_idle_pc(self):
        profile,components=idle.original.inputs()
        for lane,changed in (('stock24',set()),('faceclaw38',{'board.repl','strict.cs','run.py'})):
            prior=idle.payload.derive(profile,components,lane)
            actual=idle.derive(profile,components,lane)
            self.assertEqual({key for key in prior if prior[key]!=actual[key]},changed)
            if lane=='faceclaw38':
                self.assertEqual(prior['board.repl'],actual['board.repl'].replace(
                    b'idlePc: 0x54a408',b'idlePc: 0x501ab0'))

    def test_idle_witness_rejects_wrong_phase_cs_descriptor_and_order(self):
        before=dict(pc=idle.IDLE,r8=idle.ADDRESS,sp=0x20048918,lr=0x54a409,vtor=0x438000,peer='Consumed',
                    cs_known=True,cs_high=True,ready=0,headers=1,payloads=1,payload_bytes=4,frames=1,
                    aborts=0,pending=False,length=4,direction=1,destination=0x2004898c,
                    payload_sha256=idle.payload.RX_SHA,samples=63,instructions=101,ticks=101)
        after=dict(before,pc=idle.IDLE+4,r0=0,samples=64,last_read_pc=idle.IDLE,instructions=102,ticks=102)
        record=dict(before=before,after=after)
        native=dict(instructions=103,virtual_ticks=103,events=[
            dict(label='hci-payload-return',sequence=1),
            dict(label='hci-idle-check',pc=idle.IDLE,sequence=2),
            dict(label='hci-idle-return',pc=idle.IDLE+4,sequence=3),
            dict(label='hci-idle-branch-low',pc=0x54a4d0,sequence=4,r0=0),
        ])
        report=dict(hci_header=dict(chip_select=[[80,1,80,1],[90,2,90,0],[100,1,100,1]]))
        self.assertTrue(idle.verify_idle(record,native,report))
        for key,value in (('peer','Queued'),('cs_high',False),('ready',1),('frames',0),('pending',True),
                          ('payload_sha256','0'*64),('length',3),('direction',0),('lr',0)):
            with self.subTest(key=key):
                changed=copy.deepcopy(record)
                changed['before'][key]=value
                with self.assertRaises(ValueError):
                    idle.verify_idle(changed,native,report)
        reordered=copy.deepcopy(native)
        reordered['events'][-1]['sequence']=1
        with self.assertRaisesRegex(ValueError,'ordered'):
            idle.verify_idle(record,reordered,report)

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        'BLACKWALL_IDLE_MATCHED_CAPTURE','BLACKWALL_IDLE_XIP_CAPTURE','BLACKWALL_IDLE_GPIO27_CAPTURE',
        'BLACKWALL_IDLE_IOM6_CAPTURE','BLACKWALL_IDLE_GPIO117_CAPTURE','BLACKWALL_IDLE_HEADER_CAPTURE',
        'BLACKWALL_IDLE_PAYLOAD_CAPTURE','BLACKWALL_IDLE_TEST_CAPTURE')), 'private captures needed')
    def test_real_capture_and_native_log_tamper(self):
        profile,components=idle.original.inputs()
        reference=idle.audit_reference(*(Path(os.environ[name]) for name in (
            'BLACKWALL_IDLE_MATCHED_CAPTURE','BLACKWALL_IDLE_XIP_CAPTURE','BLACKWALL_IDLE_GPIO27_CAPTURE',
            'BLACKWALL_IDLE_IOM6_CAPTURE','BLACKWALL_IDLE_GPIO117_CAPTURE','BLACKWALL_IDLE_HEADER_CAPTURE',
            'BLACKWALL_IDLE_PAYLOAD_CAPTURE')),profile,components)
        root=Path(os.environ['BLACKWALL_IDLE_TEST_CAPTURE'])
        stock=idle.audit((root/'stock24').resolve(),profile,components,'stock24',reference=reference)
        self.assertEqual(stock['frame_sha256'],reference['frame_sha256'])
        folder=root/'faceclaw38'
        args=(folder,profile,components,'faceclaw38')
        report=idle.audit(*args,reference=reference)
        self.assertEqual('modeled-boundary',report['outcome'])
        self.assertTrue(report['hci_idle']['original_low_branch'])
        self.assertEqual(dict(later_reads=1,distinct_eligible_epoch_inferred=True,second_epoch=None),
                         report['hci_idle']['cleanup_retention'])
        exports=folder/'exports'
        native=idle.boot.read_json(exports/'boot-reset.json')
        peer=idle.boot.read_json(exports/'hci-payload.json')
        record=idle.boot.read_json(exports/'hci-idle.json')
        retention=idle.boot.read_json(exports/'iom6-retention.json')
        ram=(exports/'main-state-sram.bin').read_bytes()
        self.assertEqual(1,idle.cleanup_retention_count(record,native,peer))
        self.assertTrue(iom.verify_retention(retention,native,ram,later_retention=1))
        for label in ('iom6-retention-call','iom6-retention-return'):
            with self.subTest(missing=label):
                changed=copy.deepcopy(native)
                last=max(index for index,event in enumerate(changed['events']) if event['label']==label)
                changed['events'].pop(last)
                with self.assertRaisesRegex(ValueError,'distinct original'):
                    idle.cleanup_retention_count(record,changed,peer)
        duplicate=copy.deepcopy(native)
        duplicate['events'][-1]['sequence']=duplicate['events'][-2]['sequence']
        with self.assertRaisesRegex(ValueError,'distinct original'):
            idle.cleanup_retention_count(record,duplicate,peer)
        for field,value in (('reads',3),('read_hits',1),('store_hits',1),('budget',2),('per_disable',False)):
            with self.subTest(retention_field=field):
                with self.assertRaises(ValueError):
                    iom.verify_retention(dict(retention,**{field:value}),native,ram,later_retention=1)
        same_epoch=copy.deepcopy(retention)
        same_epoch['before']['last_epoch']=same_epoch['before']['epoch']
        with self.assertRaisesRegex(ValueError,'epoch'):
            iom.verify_retention(same_epoch,native,ram,later_retention=1)
        offset=iom.HANDLE+0x884-0x20000000
        with self.assertRaisesRegex(ValueError,'stopped SRAM'):
            iom.verify_retention(retention,native,ram[:offset]+bytes(4)+ram[offset+4:],later_retention=1)
        read=Path.read_text

        def damaged(path,*args,**kwargs):
            text=read(path,*args,**kwargs)
            return text.replace(idle.RECORD,'DAMAGED ') if path==folder/'renode.log' else text

        with patch.object(Path,'read_text',damaged),self.assertRaises(ValueError):
            idle.audit(*args,reference=reference)


if __name__=='__main__':
    unittest.main()
