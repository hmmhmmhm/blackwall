import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_payload as payload


class OriginalBootHciPayload(unittest.TestCase):
    def test_preserves_stock_and_retargets_only_candidate_payload_pc(self):
        profile, components = payload.original.inputs()
        for lane, changed in (('stock24', set()), ('faceclaw38', {'board.repl','strict.cs','run.py'})):
            prior=payload.header.derive(profile,components,lane)
            current=payload.derive(profile,components,lane)
            self.assertEqual({key for key in prior if prior[key]!=current[key]},changed)
            if lane=='faceclaw38':
                self.assertEqual(prior['board.repl'],current['board.repl'].replace(
                    b'payloadPc: 0x54a388',b'payloadPc: 0x501a30'))

    def test_exact_state_gate_evidence_and_orders(self):
        before=dict(pc=payload.PAYLOAD,r8=payload.ADDRESS,sp=0x20048918,lr=0x57b35b,r9=4,vtor=0x438000,
                    released=True,peer='PayloadReady',cs_known=True,cs_high=False,ready=1,headers=1,position=2,
                    payloads=0,payload_bytes=0,frames=0,aborts=0,tx='8100',header=0x04c0,
                    spi_word=0x04c0,spi_completed=1,spi_bytes=2,spi_quiescent=True,samples=62,
                    instructions=101,ticks=101)
        after=dict(before,pc=payload.PAYLOAD+4,r0=0x200000,samples=63,last_read_pc=payload.PAYLOAD,
                   reset_phase='hci-PayloadReady',instructions=102,ticks=102)
        record=dict(before=before,after=after)
        native=dict(instructions=102,virtual_ticks=102,events=[
            dict(label='hci-header-accepted-read',sequence=1),
            dict(label='hci-payload-check',pc=payload.PAYLOAD,sequence=2),
            dict(label='hci-payload-return',pc=payload.PAYLOAD+4,sequence=3),
        ])
        report=dict(hci_header=dict(after=dict(samples=62),chip_select=[[90,0x48a804,90,0]]))
        self.assertTrue(payload.verify_payload(record,native,report))
        for key,value in (('peer','Queued'),('cs_high',True),('position',1),('header',0),
                          ('spi_word',0),('payload_bytes',1),('spi_quiescent',False)):
            with self.subTest(key=key):
                changed=copy.deepcopy(record)
                changed['before'][key]=value
                with self.assertRaises(ValueError):
                    payload.verify_payload(changed,native,report)
        with self.assertRaisesRegex(ValueError,'committed LOW'):
            payload.verify_payload(record,native,dict(hci_header=dict(
                after=dict(samples=62),chip_select=[[90,0x48a804,90,1]])))
        reordered=copy.deepcopy(native)
        reordered['events'][-1]['sequence']=1
        with self.assertRaisesRegex(ValueError,'ordered'):
            payload.verify_payload(record,reordered,report)

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        'BLACKWALL_PAYLOAD_MATCHED_CAPTURE','BLACKWALL_PAYLOAD_XIP_CAPTURE',
        'BLACKWALL_PAYLOAD_GPIO27_CAPTURE','BLACKWALL_PAYLOAD_IOM6_CAPTURE',
        'BLACKWALL_PAYLOAD_GPIO117_CAPTURE','BLACKWALL_PAYLOAD_HEADER_CAPTURE',
        'BLACKWALL_PAYLOAD_TEST_CAPTURE')), 'private captures needed')
    def test_real_capture_and_native_log_tamper(self):
        profile,components=payload.original.inputs()
        reference=payload.audit_reference(*(Path(os.environ[name]) for name in (
            'BLACKWALL_PAYLOAD_MATCHED_CAPTURE','BLACKWALL_PAYLOAD_XIP_CAPTURE',
            'BLACKWALL_PAYLOAD_GPIO27_CAPTURE','BLACKWALL_PAYLOAD_IOM6_CAPTURE',
            'BLACKWALL_PAYLOAD_GPIO117_CAPTURE','BLACKWALL_PAYLOAD_HEADER_CAPTURE')),profile,components)
        root=Path(os.environ['BLACKWALL_PAYLOAD_TEST_CAPTURE'])
        stock=payload.audit((root/'stock24').resolve(),profile,components,'stock24',reference=reference)
        self.assertEqual(stock['frame_sha256'],reference['frame_sha256'])
        folder=root/'faceclaw38'
        args=(folder,profile,components,'faceclaw38')
        report=payload.audit(*args,reference=reference)
        self.assertEqual('modeled-boundary',report['outcome'])
        self.assertTrue(report['hci_payload']['payload_ready_observed'])
        self.assertTrue(report['hci_payload']['payload_received'])
        read=Path.read_text

        def damaged(path,*args,**kwargs):
            text=read(path,*args,**kwargs)
            return text.replace(payload.RECORD,'DAMAGED ') if path==folder/'renode.log' else text

        with patch.object(Path,'read_text',damaged),self.assertRaises(ValueError):
            payload.audit(*args,reference=reference)

        read_bytes=Path.read_bytes

        def damaged_raw(path):
            data=read_bytes(path)
            if path==folder/'exports/main-state-sram.bin':
                offset=0x2004898c-0x20000000
                return data[:offset]+bytes(4)+data[offset+4:]
            return data

        with patch.object(Path,'read_bytes',damaged_raw),self.assertRaisesRegex(ValueError,'descriptor'):
            payload.audit(*args,reference=reference)


if __name__=='__main__':
    unittest.main()
