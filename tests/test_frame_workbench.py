import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest
import subprocess
import tempfile
import json
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
spec=importlib.util.spec_from_file_location('frame_workbench',ROOT/'tools/frame_workbench.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)


class FrameWorkbenchTests(unittest.TestCase):
    def test_cli_exposes_capture_and_output(self):
        result=subprocess.run([sys.executable,str(ROOT/'blackwall'),'frame-report','--help'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('--capture',result.stdout)
        self.assertIn('--output',result.stdout)
    def fixture(self):
        frame=bytes([1])+bytes(576*288-1)
        witness={'frame_valid':True,'frame_sha256':hashlib.sha256(frame).hexdigest(),'guest_sram_offsets':[6],
                 'main_unchanged':True,'variant':'faceclaw38','scenario':'stimulus-driven-boot-reset',
                 'entry':{'boot-reset':{'hits':1,'first':1,'context':{'pc':0x432cb2}},'main-reset':{'hits':1,'first':2,'context':{'pc':0x601a3e}}}}
        manifest={'candidate_sha256':'abc','boot_sha256':'def','renode_image':'pinned','model_sha256':{},'experimental_shared_iom':True}
        touch={'ticks':5000,'cfsr':0,'hfsr':0,'memory_violations':0,'guards':[{'accesses':0}],
               'before':{'ticks':1000},'release':{'start':1000},'injected':{'accepted':True},'rows':[[10,0x557590,0,0,0,0,0,0,0,0,2000]],
               'uart_dma':{'transfers':[]}}
        boot={'ticks':5000,'frame':True,'nonzero':1,'instructions':10,'gpu_rejections':0,'gpu_fault':''}
        return witness,manifest,touch,boot,frame,b'prefix'+frame

    def test_timed_events_and_untimed_resets_are_not_conflated(self):
        w,m,t,b,f,ram=self.fixture();model=mod.build_model(w,m,t,b,f,ram)
        self.assertTrue(model['screen'])
        self.assertEqual(model['virtual_us'],5)
        self.assertEqual(model['points'][0]['name'],'boot-reset')
        self.assertNotIn('time_us',model['points'][0])
        self.assertTrue(any(x['time_us']==1 and 'touch' in x['text'].lower() for x in model['timed']))
        self.assertIn('time unavailable',model['limitations'][0].lower())

    def test_unreviewed_container_identity_is_visible(self):
        w,m,t,b,f,ram=self.fixture()
        m['renode_image_source']='explicit-unreviewed'
        m['renode_image_platform']={'os':'linux','architecture':'amd64'}
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertEqual(model['identity']['renode_image_platform']['architecture'],'amd64')
        self.assertTrue(any('unreviewed' in x.lower() for x in model['limitations']))

    def test_unmatched_frame_cannot_be_rendered_as_success(self):
        w,m,t,b,f,ram=self.fixture()
        with self.assertRaisesRegex(ValueError,'SRAM'):mod.build_model(w,m,t,b,f,b'not guest memory')

    def test_failed_witness_cannot_claim_a_frame(self):
        w,m,t,b,f,ram=self.fixture();w.update(frame_valid=False,failure='cpu-fault',stage='input-or-display-request')
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertFalse(model['screen']);self.assertFalse(model['passed'])
        self.assertIn('cpu-fault',model['failure'])

    def test_failure_shows_last_observed_custom_pc_as_observation(self):
        w,m,t,b,f,ram=self.fixture()
        w.update(frame_valid=False,failure='cpu-fault',stage='startup-checkpoint',
                 custom_pc_observations={'start':{'address':0x7df048,'hits':1,'first':3},
                                         'end':{'address':0x601a70,'hits':0,'first':0},'ordered':False})
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertIn('last observed configured PC 0x7df048',model['failure'])
        self.assertFalse(model['passed'])

    def test_runtime_error_is_visible_in_failure(self):
        w,m,t,b,f,ram=self.fixture();w.update(frame_valid=False,failure='runtime-error',stage='runtime-initialization',runtime_error='Expected original main hold')
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertIn('Expected original main hold',model['failure'])

    def test_startup_fault_checkpoint_is_visible(self):
        w,m,t,b,f,ram=self.fixture();w.update(frame_valid=False,failure='runtime-error',stage='runtime-initialization',startup_checkpoint={'pc':0x1234,'cfsr':0x10000,'hfsr':0})
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertIn('PC 0x1234',model['failure'])
        self.assertIn('CFSR 0x10000',model['failure'])

    def test_trace_after_capture_is_rejected(self):
        w,m,t,b,f,ram=self.fixture();t['rows'][0][-1]=6000
        with self.assertRaisesRegex(ValueError,'timestamp'):mod.build_model(w,m,t,b,f,ram)

    def test_input_timestamp_comes_from_injection_checkpoint_without_release_timer(self):
        w,m,t,b,f,ram=self.fixture();t['release']=None
        model=mod.build_model(w,m,t,b,f,ram)
        self.assertTrue(any(x['time_us']==1 and '[INPUT]' in x['text'] for x in model['timed']))

    def test_boot_reset_evidence_must_match_retained_observer(self):
        w,_,_,_,_,_=self.fixture()
        entries=[dict(label=name,**value) for name,value in w['entry'].items()]
        self.assertIsNone(mod.verify_entries(w,entries))
        entries[1]['hits']=0
        with self.assertRaisesRegex(ValueError,'entry'):mod.verify_entries(w,entries)
        with self.assertRaisesRegex(ValueError,'entry'):mod.verify_entries(w,[])

    def test_success_rejects_invalid_entry_counts_and_sequence_numbers(self):
        for name in ('boot-reset', 'main-reset'):
            for field in ('hits', 'first'):
                for value in (-1, 1.5, True, '1'):
                    with self.subTest(name=name, field=field, value=value):
                        witness, _, _, _, _, _ = self.fixture()
                        witness['entry'][name][field] = value
                        records = [dict(label=key, **item) for key, item in witness['entry'].items()]
                        with self.assertRaises(ValueError):
                            mod.verify_entries(witness, records)

    def test_failed_capture_entry_claims_require_matching_observer(self):
        w,_,_,_,_,_=self.fixture();w['frame_valid']=False
        entries=[dict(label=name,**value) for name,value in w['entry'].items()]
        mod.verify_entries(w,entries)
        entries[1]['context']=dict(pc=0xdead)
        with self.assertRaisesRegex(ValueError,'entry'):mod.verify_entries(w,entries)
        with self.assertRaisesRegex(ValueError,'entry'):mod.verify_entries(w,[])

    def test_failed_capture_can_preserve_unreached_main_reset(self):
        w,_,_,_,_,_=self.fixture();w['frame_valid']=False
        w['entry']['main-reset']={'hits':0,'first':0,'context':None}
        entries=[dict(label=name,**value) for name,value in w['entry'].items()]
        mod.verify_entries(w,entries)

    def test_direct_main_entry_must_match_retained_observer(self):
        w,_,_,_,_,_=self.fixture()
        w['scenario']='stimulus-driven-main-reset'
        w['entry']={'main-reset':w['entry']['main-reset']}
        records=[dict(label='main-reset',**w['entry']['main-reset'])]
        self.assertIsNone(mod.verify_entries(w,records))
        records[0]['context']=dict(pc=0xdead)
        with self.assertRaisesRegex(ValueError,'entry'):mod.verify_entries(w,records)

    def test_capture_allows_only_the_reserved_dashboard_child(self):
        with tempfile.TemporaryDirectory() as folder:
            capture=Path(folder)/'capture';capture.mkdir();(capture/'exports').mkdir()
            (capture/'frame-witness.json').write_text(json.dumps({'frame_valid':False,'failure':'host-timeout'}))
            (capture/'experiment-manifest.json').write_text('{}')
            with patch.object(mod,'write_report') as writer:
                result=mod.build(capture,capture/'dashboard')
                self.assertEqual(result,capture.resolve()/'dashboard/index.html')
                writer.assert_called_once()
            with self.assertRaises(ValueError):mod.build(capture,capture/'exports'/'unsafe')

    def test_failure_custom_pc_must_match_original_observer_records(self):
        from frame_comparison import validate_pc_observations
        with tempfile.TemporaryDirectory() as folder:
            capture=Path(folder)/'capture';capture.mkdir();exports=capture/'exports';exports.mkdir()
            expected=[0x7df048,0x601a70]
            records=[{'label':'custom-start','address':expected[0],'hits':1,'first':3},
                     {'label':'custom-end','address':expected[1],'hits':0,'first':0}]
            witness={'frame_valid':False,'failure':'cpu-fault',
                     'custom_pc_observations':validate_pc_observations(expected,records)}
            (capture/'frame-witness.json').write_text(json.dumps(witness))
            (capture/'experiment-manifest.json').write_text(json.dumps({'observation_pcs':expected}))
            path=exports/'custom-pc.json';path.write_text(json.dumps(records))
            with patch.object(mod,'write_report'):
                mod.build(capture,Path(folder)/'valid')
            records[0]['address']=0x7df04a;path.write_text(json.dumps(records))
            with self.assertRaises(ValueError):mod.build(capture,Path(folder)/'altered')
            path.unlink()
            with self.assertRaises((ValueError,OSError)):mod.build(capture,Path(folder)/'missing')


if __name__=='__main__':unittest.main()
