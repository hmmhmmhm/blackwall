import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_header as hci


class OriginalBootHciHeader(unittest.TestCase):
    def test_candidate_only_header_retarget_and_passive_observer(self):
        profile, components = hci.original.inputs()
        for lane, changed in (('stock24', set()), ('faceclaw38', {'board.repl', 'strict.cs', 'run.py'})):
            prior = hci.reset.derive(profile, components, lane)
            current = hci.derive(profile, components, lane)
            self.assertEqual({name for name in prior if prior[name] != current[name]}, changed)
            if lane == 'faceclaw38':
                self.assertEqual(prior['board.repl'], current['board.repl'].replace(
                    b'headerPc: 0x54a264', b'headerPc: 0x50190c'))
                self.assertTrue(current['strict.cs'].startswith(prior['strict.cs']))

    def test_unknown_chip_select_needs_same_strict_stop_and_no_read_return(self):
        before = dict(pc=hci.HEADER, vtor=0x438000, r8=hci.ADDRESS, pad117=0x93, released=True,
                      held=False, lr=0x54a59f, sp=0x20048918, chip_select_writes=0,
                      ticks=100, instructions=100, cs_known=False, cs_high=True, ready=-1,
                      samples=2, released_at=10, asserted_at=1, peer='Queued', reset_phase='ready-high')
        record = dict(before=before, after=None, read_hits=1, return_hits=0, cs_count=0, chip_select=[])
        native = dict(instructions=100, virtual_ticks=100, events=[
            dict(label='gpio117-exit-high-wait', sequence=1),
            dict(label='hci-header-check', pc=hci.HEADER, sequence=2),
        ])
        outcome = dict(outcome='modeled-boundary', stop_pc=hci.HEADER,
            boundary=[dict(name='guard',address=hci.ADDRESS,width=4,operation='read')],
            gpio117_reset=dict(fall_reads=1,rise_reads=1,released={'released_at':10},asserted={'asserted_at':1}))
        self.assertEqual('peer-readiness-unknown', hci.verify_header(record,native,outcome))
        for field, value in (('ready', 1), ('r8', 0), ('pad117', 0x2093), ('cs_known', True), ('samples', 3)):
            with self.subTest(field=field):
                changed=copy.deepcopy(record)
                changed['before'][field]=value
                with self.assertRaises(ValueError):
                    hci.verify_header(changed,native,outcome)
        with self.assertRaises(ValueError):
            hci.verify_header(record,native,dict(outcome,stop_pc=hci.HEADER + 4))

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        'BLACKWALL_HCI_MATCHED_CAPTURE','BLACKWALL_HCI_XIP_CAPTURE','BLACKWALL_HCI_GPIO27_CAPTURE',
        'BLACKWALL_HCI_IOM6_CAPTURE','BLACKWALL_HCI_GPIO117_CAPTURE','BLACKWALL_HCI_TEST_CAPTURE')),
        'private captures needed')
    def test_real_capture_and_native_record_tamper(self):
        profile, components = hci.original.inputs()
        reference = hci.audit_reference(*(Path(os.environ[name]) for name in (
            'BLACKWALL_HCI_MATCHED_CAPTURE','BLACKWALL_HCI_XIP_CAPTURE','BLACKWALL_HCI_GPIO27_CAPTURE',
            'BLACKWALL_HCI_IOM6_CAPTURE','BLACKWALL_HCI_GPIO117_CAPTURE')), profile, components)
        path = Path(os.environ['BLACKWALL_HCI_TEST_CAPTURE'])
        stock = hci.audit((path/'stock24').resolve(), profile, components, 'stock24', reference=reference)
        self.assertEqual(stock['frame_sha256'],reference['frame_sha256'])
        folder = path/'faceclaw38'
        args = (folder,profile,components,'faceclaw38')
        report = hci.audit(*args,reference=reference)
        self.assertEqual('modeled-boundary',report['outcome'])
        native = hci.boot.read_json(folder/'exports/boot-reset.json')
        original = report['hci_header']
        for fields, key, value in (
            ('before','peer','Fault'), ('before','reset_phase','busy-low'),
            ('before','cs_high',False), ('after','reset_phase','hci-Fault'),
            ('after','position',1),
        ):
            with self.subTest(fields=fields,key=key):
                changed=copy.deepcopy(original)
                changed[fields][key]=value
                with self.assertRaises(ValueError):
                    hci.verify_header(changed,native,report)
        changed=copy.deepcopy(original)
        changed['chip_select'].reverse()
        with self.assertRaisesRegex(ValueError,'unordered'):
            hci.verify_header(changed,native,report)
        read = Path.read_text

        def damaged(path,*args,**kwargs):
            text=read(path,*args,**kwargs)
            return text.replace(hci.RECORD,'DAMAGED ') if path==folder/'renode.log' else text

        with patch.object(Path,'read_text',damaged),self.assertRaises(ValueError):
            hci.audit(*args,reference=reference)


if __name__ == '__main__':
    unittest.main()
