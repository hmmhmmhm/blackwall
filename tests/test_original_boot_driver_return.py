"""Test ordered evidence for original EM9305 driver's return to its caller."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import compare_original_boot_driver_return as driver


class DriverReturnEvidence(unittest.TestCase):
    def test_observer_derives_no_new_board_or_guard_policy(self):
        profile,components=driver.original.inputs()
        self.assertEqual(driver.derive(profile,components,'stock24'),
                         driver.version.derive(profile,components,'stock24'))
        candidate=driver.derive(profile,components,'faceclaw38')
        prior=driver.version.derive(profile,components,'faceclaw38')
        self.assertEqual(candidate['board.repl'],prior['board.repl'])
        self.assertNotIn(b'TryRead',candidate['strict.cs'][len(prior['strict.cs']):])
        self.assertIn(b'BlackwallOriginalBootDriverReturn',candidate['strict.cs'])

    def test_ordered_store_and_driver_decision_require_live_transition_witnesses(self):
        from copy import deepcopy

        def row(pc,number,**updates):
            values=dict.fromkeys(driver.FIELDS,0)
            sp=0x200489f0 if 0x4c96a8<=pc<=driver.END else 0x200489b8
            values.update(pc=pc,instructions=number,ticks=number,vtor=0x438000,retention=6,version=0x01020304,sp=sp)
            values.update(updates)
            return [values[key] for key in driver.FIELDS]
        records=[
            row(0x549f08,10,sp=0x200489b8,caller=0x4c96a9),
            row(0x54ae28,20,r1=0x2007839f,lr=0x549f0f),
            row(0x54ae2a,21),
            row(0x549f0e,30),
            row(0x4c96a8,40,sp=0x200489f0),
            row(0x4c96ae,50),
            row(0x4c96be,60,r0=100),
            row(0x4c96c2,70),
            row(0x4c96ce,80),
            row(0x4c96f2,90),
            row(driver.END,100),
        ]
        native=dict(pc=driver.END,events_dropped=0,instructions=100,virtual_ticks=100,halted=True,cfsr=0,hfsr=0)
        self.assertEqual(driver.verify_observations(dict(rows=records,dropped=0),native)[-1]['pc'],driver.END)
        for i,key,value in ((0,'caller',0x4c96a7),(0,'sp',0),(1,'r1',0x2007839c),
                            (2,'instructions',25),(3,'vtor',0),(4,'r0',1),(9,'reset_status',0x0301ff04)):
            altered=deepcopy(records)
            altered[i][driver.FIELDS.index(key)]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                driver.verify_observations(dict(rows=altered,dropped=0),native)
        for altered in (records[:1]+records[2:],records[:4]+[records[3]]+records[4:]):
            with self.assertRaises(ValueError):
                driver.verify_observations(dict(rows=altered,dropped=0),native)
        with self.assertRaisesRegex(ValueError,'halt'):
            driver.verify_observations(dict(rows=records,dropped=0),dict(native,cfsr=1))

    def test_first_pause_reason_reads_the_derived_candidate_timer_scope(self):
        from types import SimpleNamespace

        profile,components=driver.original.inputs()
        runtime=driver.derive(profile,components,'faceclaw38')['run.py'].decode()
        line=next(row for row in runtime.splitlines() if row.startswith('driver_initial_stop_reason='))
        for expected,values,elapsed in (
            ('halted',{'halted':True},0),('strict-stop',{'aborted':True},0),
            ('virtual-limit',{'fired':True},0),('host-limit',{},300),('machine-paused',{},0),
        ):
            with self.subTest(expected=expected):
                initial=dict(halted=False,aborted=False,fired=False)
                initial.update(values)
                scope=dict(initial_result=initial,
                           initial_wall=SimpleNamespace(Elapsed=SimpleNamespace(TotalSeconds=elapsed)))
                exec(line,scope)
                self.assertEqual(scope['driver_initial_stop_reason'],expected)

    def test_terminal_requires_matching_raw_cpu_and_sram(self):
        terminal=dict(ready_byte=0,reset_status=0,version=0x01020304,force_dfu=0,
                      r0=0,r1=0,r4=0,sp=0x200489f0,lr=0x4c96f3,pc=driver.END,vtor=0x438000)
        regs=[0]*16
        regs[13:]=[terminal['sp'],terminal['lr'],terminal['pc']]
        native=dict(registers=regs,vtor=terminal['vtor'])
        ram=bytearray(0x380000)
        ram[0x774ac:0x774b0]=terminal['version'].to_bytes(4,'little')
        driver.verify_terminal_memory(terminal,native,ram)
        with self.assertRaisesRegex(ValueError,'raw'):
            driver.verify_terminal_memory(dict(terminal,force_dfu=1),native,ram)
        stale=list(regs)
        stale[15]-=2
        with self.assertRaisesRegex(ValueError,'raw'):
            driver.verify_terminal_memory(terminal,dict(native,registers=stale),ram)

    def test_saved_observation_rejects_tampered_state_and_old_halt_claim(self):
        from copy import deepcopy
        import os

        root=os.getenv('BLACKWALL_DRIVER_RETURN_CAPTURE')
        if not root:
            self.skipTest('requires a retained private driver return capture')
        folder=Path(root)/'faceclaw38'
        profile,components=driver.original.inputs()
        self.assertEqual(driver.audit(folder,profile,components)['outcome'],'driver-return-complete')
        read=lambda name,tag: driver.previous.confirm.read_logged(folder,name,tag)
        evidence=read(driver.NAME,driver.RECORD)
        output=folder/'exports'
        native=driver.boot.read_json(output/'boot-reset.json')
        points=driver.verify_observations(evidence,native)
        ram=(output/'main-state-sram.bin').read_bytes()
        for pc,key,other in ((0x54ae28,'r1',0x2007839c),(0x4c96a8,'sp',0x200489b8),
                             (0x4c96f2,'r0',1),(driver.END,'vtor',0x410000)):
            altered=deepcopy(evidence)
            row=next(item for item in altered['rows'] if item[0]==pc)
            row[driver.FIELDS.index(key)]=other
            with self.subTest(pc=pc,key=key), self.assertRaises(ValueError):
                driver.verify_observations(altered,native)
        tampered=ram[:0x78462]+b'\x01'+ram[0x78463:]
        with self.assertRaisesRegex(ValueError,'raw'):
            driver.verify_terminal_memory(points[-1],native,tampered)
        hci=driver.previous.idle.payload.header
        edges=read(hci.NAME,hci.RECORD)['chip_select']
        uart=read('retry-diagnostic.json','BLACKWALL_BOOT_DIAGNOSTIC ')
        response=(output/'hci-version-reply-rx.bin').read_bytes()
        with self.assertRaisesRegex(ValueError,'original log boundary'):
            driver.version.verify_evidence(read(driver.version.NAME,driver.version.RECORD),native,edges,ram,
                                           response,uart,bytes.fromhex('04030201'))
