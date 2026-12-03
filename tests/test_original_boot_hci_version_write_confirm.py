"""Verify the version confirmation's shared points and separate model path."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_version_write_confirm as confirm


class VersionWriteConfirmAudit(unittest.TestCase):
    def test_stock_byte_identical_and_candidate_reuses_shared_observer(self):
        profile,components=confirm.original.inputs()
        self.assertEqual(confirm.derive(profile,components,'stock24'),
                         confirm.version.derive(profile,components,'stock24'))
        candidate=confirm.derive(profile,components,'faceclaw38')
        prior=confirm.version.derive(profile,components,'faceclaw38')
        self.assertEqual(candidate['board.repl'],prior['board.repl'])
        self.assertEqual(candidate['run.py'].count(b"hci-write-confirm-return"),1)
        self.assertIn(b'HciWriteConfirmComparison.TryRead(address,cfg,out var confirmValue)',candidate['strict.cs'])
        self.assertIn(b'HciVersionWriteConfirmComparison.TryRead(address,cfg,out var versionConfirmValue)',candidate['strict.cs'])

    def test_exact_five_retention_calls_ordered_around_original_boundaries(self):
        events=[]
        def add(label,pc=0,r0=0):
            events.append(dict(label=label,pc=pc,r0=r0,sequence=len(events)))
        def retain():
            for (label,pc),r0 in zip(confirm.idle.IOM_POINTS,(confirm.idle.IOM_HANDLE,0)):
                add(label,pc,r0)
        add('hci-write-ready-check')
        add('hci-reply-ready-check')
        retain()
        add('hci-idle-branch-low')
        retain()
        add('hci-write-confirm-high')
        retain()
        add('hci-idle-branch-low')
        retain()
        add('hci-write-ready-check')
        add('hci-write-confirm-high')
        retain()
        add('hci-reply-ready-check')
        idle={'after':{'r0':0}}
        self.assertEqual(confirm.verify_fifth_retention(idle,{'events':events},{'retention_reads':5}),4)
        with self.assertRaisesRegex(ValueError,'five original'):
            confirm.verify_fifth_retention(idle,{'events':events[:-2]+events[-1:]},{'retention_reads':5})
        with self.assertRaisesRegex(ValueError,'five original'):
            confirm.verify_fifth_retention(idle,{'events':events},{'retention_reads':4})
        calls=[event for event in events if event['label']=='iom6-retention-call']
        calls[-1]['sequence']=0
        with self.assertRaisesRegex(ValueError,'fifth retention'):
            confirm.verify_fifth_retention(idle,{'events':events},{'retention_reads':5})
