"""Cover the bounded original BLE initialization observation."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import compare_original_boot_ble_init as init


class BleInitEvidence(unittest.TestCase):
    def test_opt_in_derivation_leaves_stock_and_board_unchanged(self):
        profile,components=init.original.inputs()
        self.assertEqual(init.derive(profile,components,'stock24'),
                         init.driver.derive(profile,components,'stock24'))
        files=init.derive(profile,components,'faceclaw38')
        prior=init.driver.derive(profile,components,'faceclaw38')
        self.assertEqual(files['board.repl'],prior['board.repl'])
        self.assertIn(b'BlackwallOriginalBootBleInit',files['strict.cs'])

    def test_null_open_records_only_the_original_return_and_never_authorizes_upgrade(self):
        def row(pc,time,**fields):
            values=dict.fromkeys(init.FIELDS,0)
            values.update(pc=pc,instructions=time,ticks=time,vtor=0x438000,sp=0x200489f0)
            values.update(fields)
            return [values[key] for key in init.FIELDS]
        rows=[row(init.START,1,caller=0x4cc679),row(0x4c970a,2),
              row(0x54bd9e,3,r0=0x7b2578),row(0x54bda2,4),row(0x4c9714,5)]
        native=dict(pc=0,instructions=7,virtual_ticks=7,vtor=0x438000,events_dropped=0,
                    halted=True,cfsr=0,hfsr=0)
        checkpoint=dict(zip(init.FIELDS,rows[0],strict=True))
        evidence=init.verify_trace(dict(rows=rows,dropped=0),native,checkpoint)
        self.assertEqual((evidence['file_open'],evidence['file_check_status'],evidence['outcome']),(0,0,None))
        with self.assertRaisesRegex(ValueError,'Update halt'):
            init.verify_trace(dict(rows=rows+[row(0x4c9722,6,r0=1),row(init.UPDATE,7)],dropped=0),
                              dict(native,pc=init.UPDATE),checkpoint)
        with self.assertRaisesRegex(ValueError,'caller'):
            init.verify_trace(dict(rows=rows,dropped=0),native,dict(checkpoint,sp=0))
        with self.assertRaisesRegex(ValueError,'dropped'):
            init.verify_trace(dict(rows=rows,dropped=1),native,checkpoint)
        with self.assertRaisesRegex(ValueError,'ordered'):
            init.verify_trace(dict(rows=rows[:3]+[rows[2]]+rows[3:],dropped=0),native,checkpoint)

    def test_retained_candidate_rejects_corrupted_ring_irq_and_callback(self):
        from copy import deepcopy
        import os

        root=os.getenv('BLACKWALL_BLE_INIT_CAPTURE')
        if not root:
            self.skipTest('requires a retained private BLE initialization capture')
        folder=Path(root)/'faceclaw38'
        profile,components=init.original.inputs()
        report=init.audit(folder,profile,components)
        self.assertEqual(report['outcome'],'ble-init-return')
        self.assertEqual(report['ble_init']['file_open'],0)
        observed=init.driver.previous.confirm.read_logged(folder,init.NAME,init.RECORD)
        output=folder/'exports'
        native=init.boot.read_json(output/'boot-reset.json')
        checkpoint=report['driver_checkpoint']
        for pc,key,value in ((0x4c9774,'ring_stride',0),(0x4c97bc,'r2',0),
                             (0x4c97c0,'gpio_enable',0),(0x4c93c8,'r2',0)):
            corrupted=deepcopy(observed)
            row=next(row for row in corrupted['rows'] if row[0]==pc)
            row[init.FIELDS.index(key)]=value
            with self.subTest(pc=pc,key=key), self.assertRaisesRegex(ValueError,'ring, IRQ'):
                init.verify_trace(corrupted,native,checkpoint)
        raw=bytearray((output/'main-state-sram.bin').read_bytes())
        raw[0x6a15c:0x6a160]=b'\0'*4
        with self.assertRaisesRegex(ValueError,'raw SRAM'):
            init.verify_callback(raw,report['ble_init']['callback'])
        with self.assertRaisesRegex(ValueError,'clean native halt'):
            init.verify_trace(observed,dict(native,cfsr=1),checkpoint)
