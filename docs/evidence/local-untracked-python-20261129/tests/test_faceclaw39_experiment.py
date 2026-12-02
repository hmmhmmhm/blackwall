import copy
import importlib.util
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
spec=importlib.util.spec_from_file_location('experiment',Path(__file__).parents[1]/'tools/faceclaw39_frame_experiment.py')
experiment=importlib.util.module_from_spec(spec);spec.loader.exec_module(experiment)

class ExperimentTests(unittest.TestCase):
    def test_frame_reset_context_requires_both_vectors_and_order(self):
        import struct
        boot = struct.pack('<II', 0x2007fb00, 0x432cb3)
        main = struct.pack('<II', 0x2007fa00, 0x601a3f)
        points = [
            {'label': 'boot-reset', 'hits': 1, 'first': 1,
             'context': {'pc': 0x432cb2, 'sp': 0x2007fb00, 'vtor': 0x410000}},
            {'label': 'main-reset', 'hits': 1, 'first': 2,
             'context': {'pc': 0x601a3e, 'sp': 0x2007fa00, 'vtor': 0x438000}},
        ]
        self.assertTrue(experiment.valid_entry_context(points, main, boot))
        self.assertTrue(experiment.valid_entry_context(points[1:], main))
        for index, field, value in [(0, 'sp', 0), (0, 'pc', 0), (0, 'vtor', 0),
                                    (1, 'sp', 0), (1, 'pc', 0), (1, 'vtor', 0)]:
            changed = copy.deepcopy(points)
            changed[index]['context'][field] = value
            self.assertFalse(experiment.valid_entry_context(changed, main, boot))
        for sequence in (0, 2, 3):
            changed = copy.deepcopy(points)
            changed[0]['first'] = sequence
            self.assertFalse(experiment.valid_entry_context(changed, main, boot))
        self.assertFalse(experiment.valid_entry_context(points + [points[0]], main, boot))
        self.assertFalse(experiment.valid_entry_context(points, b'', boot))

    def test_reference_family_accepts_bounded_appended_code(self):
        size = experiment.PARSER - experiment.BASE + 64
        reference = bytes(size)
        experiment.validate_reference_candidate(reference, reference + b'\x00\xbf' * 8)
        with self.assertRaises(ValueError):
            experiment.validate_reference_candidate(reference, reference + bytes(0x3c0001 - size))

    def test_reference_family_candidate_rejects_vector_and_parser_changes(self):
        import struct
        size = experiment.PARSER - experiment.BASE + 64
        reference = bytearray(size)
        struct.pack_into('<II', reference, 0, 0x2007fb00, 0x601a3f)
        reference[experiment.PARSER - experiment.BASE:experiment.PARSER - experiment.BASE + 32] = bytes(range(32))
        candidate = bytearray(reference)
        candidate[-1] = 1
        experiment.validate_reference_candidate(bytes(reference), bytes(candidate))
        for offset in (0, experiment.PARSER - experiment.BASE):
            changed = bytearray(candidate)
            changed[offset] ^= 1
            with self.assertRaises(ValueError):
                experiment.validate_reference_candidate(bytes(reference), bytes(changed))
        with self.assertRaises(ValueError):
            experiment.validate_reference_candidate(bytes(reference), bytes(candidate[:-1]))

    def test_optional_pc_observers_capture_two_points_without_guest_writes(self):
        source = "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n\nboot_points=[]\n"
        result = experiment.with_pc_observers(source,0x601a6c,0x601a70,3829832)
        self.assertIn("observer.AddPoint('custom-start',0x601a6c)",result)
        self.assertIn("observer.AddPoint('custom-end',0x601a70)",result)
        self.assertIn('/work-output/custom-pc.json',result)
        self.assertNotIn('SetRegister',result)
        reverse = experiment.with_pc_observers(source,0x601a70,0x601a6c,3829832)
        self.assertIn("observer.AddPoint('custom-start',0x601a70)", reverse)
        self.assertIn("observer.AddPoint('custom-end',0x601a6c)", reverse)
        for pair in ((0x601a6d,0x601a70),(0x601a70,0x601a70),(0x410000,0x601a70),(0x601a6c,0x438000+3829832-1)):
            with self.assertRaises(ValueError): experiment.with_pc_observers(source,*pair,3829832)
        with self.assertRaises(ValueError): experiment.with_pc_observers(source+source,0x601a6c,0x601a70,3829832)

    def test_custom_pc_observations_refresh_after_touch_scenario(self):
        source=("    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n\nboot_points=[]\n"
                "    File.WriteAllText('/work-output/touch.json',json.dumps(result));Console.WriteLine('BLACKWALL_TOUCH_RUNTIME '+json.dumps(result))\n")
        updated=experiment.with_pc_observers(source,0x4c494e,0x7df048,0x3c0000)
        self.assertEqual(updated.count("with open('/work-output/custom-pc.json','w')"),2)
        self.assertGreater(updated.rindex("with open('/work-output/custom-pc.json','w')"),updated.index('boot_points=[]'))

    def test_direct_main_runtime_records_reset_context(self):
        source = "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n\n\ntry:\n    import clr,time,json"
        changed = experiment.derive_main_runtime(source, 0x601a3e)
        self.assertIn("observer.AddPoint('main-reset',0x601a3e)", changed)
        self.assertIn("observer.CaptureCpuContext('main-reset')", changed)
        self.assertIn("/work-output/boot-main-entry.json", changed)
        with self.assertRaises(ValueError):
            experiment.derive_main_runtime(source + source, 0x601a3e)

    def test_startup_checkpoint_instrumentation_is_bounded(self):
        source = "    while not m.IsPaused and not activation_hold.Held and live_seconds<120:\n    blackwall_paused_before_host=bool(m.IsPaused)\n    e.PauseAll()\n"
        changed = experiment.with_startup_checkpoint(source, 5)
        self.assertIn('live_seconds<5:', changed)
        self.assertIn("not m['sysbus.nvic'].Lockup.IsSet", changed)
        self.assertIn("lockup=bool(m['sysbus.nvic'].Lockup.IsSet)", changed)
        self.assertIn("'/work-output/startup-checkpoint.json'", changed)
        self.assertIn('0xe000ed28', changed)
        self.assertNotIn('SetRegister', changed)
        self.assertIn('live_seconds<240:', experiment.with_startup_checkpoint(source, 240))
        with self.assertRaises(ValueError): experiment.with_startup_checkpoint(source, 0)
        with self.assertRaises(ValueError): experiment.with_startup_checkpoint(source, 601)
        with self.assertRaises(ValueError): experiment.with_startup_checkpoint(source + source, 5)

    def test_partial_failure_preserves_startup_cpu_checkpoint(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);exports=root/'exports';exports.mkdir()
            (exports/'startup-checkpoint.json').write_text(json.dumps({'pc':123,'cfsr':65536,'hfsr':0,'instructions':42,'held':False,'paused_before_host':False}))
            (root/'renode.log').write_text('BLACKWALL_TOUCH_RUNTIME_ERROR Expected original main hold\n')
            witness=experiment.partial_failure(exports,'stimulus-driven-main-reset','frame missing')
            self.assertEqual(witness['startup_checkpoint']['pc'],123)
            self.assertEqual(witness['startup_checkpoint']['cfsr'],65536)
            self.assertEqual(witness['failure'],'cpu-fault')
            self.assertEqual(witness['stage'],'startup-checkpoint')
            self.assertEqual(witness['runtime_error'],'Expected original main hold')

    def test_partial_failure_preserves_validated_custom_pc_observations(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); exports=root/'exports'; exports.mkdir()
            (root/'experiment-manifest.json').write_text(json.dumps({'observation_pcs':[0x7df048,0x601a70]}))
            records=[{'label':'custom-start','address':0x7df048,'hits':1,'first':3},
                     {'label':'custom-end','address':0x601a70,'hits':0,'first':0}]
            (exports/'custom-pc.json').write_text(json.dumps(records))
            witness=experiment.partial_failure(exports,'stimulus-driven-boot-reset','frame missing')
            self.assertEqual(witness['custom_pc_observations']['start']['address'],0x7df048)
            self.assertFalse(witness['custom_pc_observations']['ordered'])
            records[0]['address']=0x1234
            (exports/'custom-pc.json').write_text(json.dumps(records))
            witness=experiment.partial_failure(exports,'stimulus-driven-boot-reset','frame missing')
            self.assertNotIn('custom_pc_observations',witness)

    def test_clear_or_invalid_startup_fault_status_is_not_cpu_fault(self):
        import json, tempfile
        for cfsr, hfsr in ((0, 0), ('bad', 1), (True, 0), (None, 1)):
            with self.subTest(cfsr=cfsr,hfsr=hfsr), tempfile.TemporaryDirectory() as folder:
                root=Path(folder);exports=root/'exports';exports.mkdir()
                (exports/'startup-checkpoint.json').write_text(json.dumps({'cfsr':cfsr,'hfsr':hfsr}))
                (root/'renode.log').write_text('BLACKWALL_TOUCH_RUNTIME_ERROR Expected original main hold\n')
                witness=experiment.partial_failure(exports,'stimulus-driven-main-reset','frame missing')
                self.assertEqual(witness['failure'],'runtime-error')

    def test_explicit_lockup_reports_fault_without_fault_register_bits(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); exports=root/'exports'; exports.mkdir()
            (exports/'startup-checkpoint.json').write_text(json.dumps({'lockup':True,'cfsr':0,'hfsr':0}))
            witness=experiment.partial_failure(exports,'stimulus-driven-main-reset','frame missing')
            self.assertEqual(witness['failure'],'cpu-lockup')
            self.assertEqual(witness['stage'],'startup-checkpoint')

    def test_missing_frame_preserves_runtime_error_from_log(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); exports = root / 'exports'; exports.mkdir()
            (exports / 'boot-main-entry.json').write_text(json.dumps([{'label':'main-reset','hits':1}]))
            (root / 'renode.log').write_text('BLACKWALL_TOUCH_RUNTIME_ERROR Expected original main hold\n')
            witness = experiment.partial_failure(exports, 'stimulus-driven-main-reset', 'frame missing')
            self.assertEqual(witness['failure'], 'runtime-error')
            self.assertEqual(witness['stage'], 'runtime-initialization')
            self.assertEqual(witness['runtime_error'], 'Expected original main hold')
            self.assertEqual(witness['entry']['main-reset']['hits'], 1)
            self.assertIn('Expected original main hold', witness['error'])

    def test_missing_frame_creates_failure_html_with_stage(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder); exports=output/'exports'; exports.mkdir()
            (exports/'touch.json').write_text(json.dumps({'pc':64,'guards':[], 'display_reply':{'accepted':True,'ui_dispatch_stopped':False}}))
            witness=experiment.partial_failure(exports, 'stimulus-driven-boot-reset', '<missing frame>')
            experiment.write_failure_report(output,witness,'Glassly')
            page=(output/'index.html').read_text()
            self.assertEqual(witness['stage'],'waiting-for-ui-dispatch')
            self.assertIn('frame-unavailable',page)
            self.assertIn('waiting-for-ui-dispatch',page)
            self.assertIn('&lt;missing frame&gt;',page)
            self.assertNotIn('<img',page)
            self.assertFalse(json.loads((output/'frame-witness.json').read_text())['frame_valid'])

    def test_runner_timeout_creates_failure_report(self):
        import json, subprocess, sys, tempfile
        from unittest.mock import patch
        import run_renode_m55_probe
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder);(output/'exports').mkdir()
            argv=['frame-test','--reference','unused','--candidate','unused','--output',str(output)]
            with patch.object(sys,'argv',argv), patch.object(experiment,'prepare',return_value=output), \
                 patch.object(run_renode_m55_probe,'execute',side_effect=subprocess.TimeoutExpired('renode',420)):
                with self.assertRaises(SystemExit) as raised:experiment.main()
            self.assertEqual(raised.exception.code,1)
            witness=json.loads((output/'frame-witness.json').read_text())
            self.assertEqual(witness['failure'],'host-timeout')
            self.assertIn('host-timeout',(output/'index.html').read_text())

    def test_runner_timeout_scales_with_requested_startup_wait(self):
        import subprocess, sys, tempfile
        from unittest.mock import patch
        import run_renode_m55_probe
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder);(output/'exports').mkdir()
            argv=['frame-test','--reference','unused','--candidate','unused','--output',str(output),'--startup-wait-seconds','240']
            with patch.object(sys,'argv',argv), patch.object(experiment,'prepare',return_value=output), \
                 patch.object(run_renode_m55_probe,'execute',side_effect=subprocess.TimeoutExpired('renode',540)) as runner:
                with self.assertRaises(SystemExit): experiment.main()
            self.assertEqual(runner.call_args.kwargs['timeout'],540)

    def test_invalid_frame_has_failure_report_without_screen(self):
        import json, sys, tempfile
        from unittest.mock import patch
        import run_renode_m55_probe
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder);exports=output/'exports';exports.mkdir()
            (exports/'family-boot.json').write_text('{}')
            (exports/'touch.json').write_text('{}')
            (exports/'family-screen.bin').write_bytes(b'frame')
            (exports/'touch-sram.bin').write_bytes(b'frame')
            import struct
            (output/'main.bin').write_bytes(struct.pack('<II',0x2007fb00,0x601a3f))
            (exports/'boot-main-entry.json').write_text(json.dumps([{'label':'main-reset','hits':1,'first':1,
                'context':{'pc':0x601a3e,'sp':0x2007fb00,'vtor':0x438000}}]))
            argv=['frame-test','--reference','unused','--candidate','unused','--output',str(output)]
            with patch.object(sys,'argv',argv), patch.object(experiment,'prepare',return_value=output), \
                 patch.object(run_renode_m55_probe,'execute',return_value=''):
                with self.assertRaises(SystemExit) as raised:experiment.main()
            self.assertEqual(raised.exception.code,1)
            witness=json.loads((output/'frame-witness.json').read_text())
            self.assertFalse(witness['frame_valid'])
            self.assertEqual(witness['failure'],'frame-validation-failed')
            self.assertFalse((output/'screen.png').exists())
            self.assertIn('frame-validation-failed',(output/'index.html').read_text())
    def test_reference_candidate_accepts_no_patch_manifest(self):
        self.assertIsNone(experiment.validate_patch('faceclaw38', b'', None, None))
        with self.assertRaises(ValueError):
            experiment.validate_patch('faceclaw39', b'', None, 'declared')

    def test_faceclaw39_rejects_forged_manifest_with_matching_fields(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'patch.json';p.write_text(json.dumps({'output_sha256':experiment.PATCH_OUTPUT_SHA,
                'patches':[{'offset':experiment.PARSER-0x379bf5,'new':'11223344'}]}))
            candidate=bytearray(experiment.PARSER-experiment.BASE+4)
            candidate[experiment.PARSER-experiment.BASE:]=bytes.fromhex('11223344')
            with self.assertRaisesRegex(ValueError,'manifest'):
                experiment.validate_patch('faceclaw39-candidate',bytes(candidate),p,experiment.PATCH_OUTPUT_SHA)
    def test_display_wait_only_changes_reply_observation_window(self):
        source=('while not end.Stopped and not m.IsPaused and time.time()<deadline and '
                'int(m.ElapsedVirtualTime.TimeElapsed.Ticks)-started<100*int(TimeInterval.TicksPerMillisecond):time.sleep(0.01)\n'
                'other_limit=100*int(TimeInterval.TicksPerMillisecond)')
        changed=experiment.with_display_wait(source,500)
        self.assertIn('-started<500*int(TimeInterval.TicksPerMillisecond)',changed)
        self.assertIn('other_limit=100*int(TimeInterval.TicksPerMillisecond)',changed)
        with self.assertRaises(ValueError):experiment.with_display_wait(source,99)
        with self.assertRaises(ValueError):experiment.with_display_wait(source+source,500)
    def test_candidate_specific_wake_offsets_are_explicit(self):
        source='size=3829832; hooks=[0x7d3c00,0x7d3c14,0x7d3c74,0x7d3c7e,0x7d3c8e]'
        mapping={0:0,0x14:0x14,0x74:0x62,0x7e:0x6c,0x8e:0x7c}
        result=experiment.derive_runtime(source,3892608,0x7d557c,mapping)
        self.assertIn('0x7d55de',result)
        self.assertIn('0x7d55e8',result)
        self.assertIn('0x7d55f8',result)
        with self.assertRaises(ValueError):experiment.derive_runtime(source,3892608,0x7d557c,{0:0})
    def test_runtime_rewrites_only_known_markers(self):
        source='size=3829832; hooks=[0x7d3c00,0x7d3c14,0x7d3c74,0x7d3c7e,0x7d3c8e]'
        result=experiment.derive_runtime(source,3831792,0x7d15ac)
        self.assertIn('size=3831792',result)
        self.assertIn('0x7d15ac',result)
        self.assertIn('0x7d163a',result)
        self.assertEqual(source.count('3829832'),1)

    def test_unexpected_or_duplicated_source_marker_fails_closed(self):
        with self.assertRaises(ValueError):experiment.derive_runtime('size=3829832',3831792,0x7d15ac)
        source='3829832 3829832 0x7d3c00 0x7d3c14 0x7d3c74 0x7d3c7e 0x7d3c8e'
        with self.assertRaises(ValueError):experiment.derive_runtime(source,3831792,0x7d15ac)

    def test_boot_runtime_binds_image_and_observes_both_reset_vectors(self):
        source = "    memory_policy.Attach()\n    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n\n\ntry:\n    import clr,time,json\n"
        result = experiment.derive_boot_runtime(source, 0x601a3e)
        self.assertIn("memory_policy.BindBootImage(m['sysbus.boot'],149773)", result)
        self.assertIn("observer.AddPoint('boot-reset',0x432cb2)", result)
        self.assertIn("observer.AddPoint('main-reset',0x601a3e)", result)
        self.assertIn('boot-main-entry.json', result)
        self.assertNotIn('cpu.PC =', result)

    def test_boot_runtime_refuses_missing_expected_hook(self):
        with self.assertRaises(ValueError):
            experiment.derive_boot_runtime('unexpected', 0x601a3e)

    def test_missing_frame_keeps_boot_entry_and_model_fault(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'boot-main-entry.json').write_text(json.dumps([{'label':'boot-reset','hits':1},{'label':'main-reset','hits':1}]))
            (root/'touch.json').write_text(json.dumps({'guards':[{'name':'guard','accesses':1,'address':0x40021004}]}))
            result=experiment.partial_failure(root, 'stimulus-driven-boot-reset', 'frame missing')
        self.assertEqual(result['scenario'], 'stimulus-driven-boot-reset')
        self.assertEqual(result['failure'], 'model-fault')
        self.assertEqual(result['entry']['main-reset']['hits'], 1)
        self.assertEqual(result['guards'][0]['address'], 0x40021004)

    def test_power_change_identifies_changed_device_without_guessing(self):
        devices=[{'name':'adc','mask':0x2000,'request':0}, {'name':'uart1','mask':0x400,'request':0x400}, {'name':'iom2','mask':0x8,'request':0}]
        change=experiment.classify_power_change(devices,0x2400)
        self.assertEqual(change['previous'],0x400)
        self.assertEqual(change['changed'],0x2000)
        self.assertEqual(change['owners'],['adc'])
        self.assertEqual(change['unmodeled_bits'],0)
        self.assertEqual(experiment.classify_power_change(devices,0x2402)['unmodeled_bits'],2)

    def test_power_change_rejects_overlapping_masks(self):
        with self.assertRaises(ValueError):
            experiment.classify_power_change([{'name':'a','mask':8,'request':0},{'name':'b','mask':8,'request':0}],8)

    def test_guest_frame_witness_requires_exact_memory_bytes(self):
        frame = bytes(range(16))
        self.assertEqual(experiment.frame_offsets(frame, b'prefix'+frame+b'end'), [6])
        self.assertEqual(experiment.frame_offsets(frame, b'prefix'+b'X'*16+b'end'), [])
        self.assertEqual(experiment.frame_offsets(b'', b'anything'), [])

    def test_frame_report_marks_input_and_entry_assumptions(self):
        page=experiment.render_html({'frame_valid': True, 'frame_sha256': 'abc'}, {'frame': True}, {'cfsr': 0})
        self.assertIn('screen.png', page)
        self.assertIn('virtual touch', page.lower())
        self.assertIn('main reset', page.lower())
        self.assertIn('abc', page)

    def test_profile_adaptation_does_not_mutate_reference(self):
        profile={'main_sha256':'old','ram_sha256':'old','wake':{'raw_sha256':'old','scheduler_call_target':0x7d3c00,'hook_fallback':0x7d3c7e},'flow':{'forward':0x7d5824}}
        before=copy.deepcopy(profile)
        out=experiment.derive_profile(profile,'new',0x7d15ac,0x7d4554)
        self.assertEqual(profile,before)
        self.assertEqual(out['wake']['hook_fallback'],0x7d162a)
        self.assertEqual(out['flow']['forward'],0x7d4554)
        self.assertIsNone(out['ram_sha256'])

    def test_glassly_profile_uses_its_source_checked_fallback_offset(self):
        profile={'main_sha256':'old','ram_sha256':'old','wake':{'raw_sha256':'old','scheduler_call_target':0x7d3c00,'hook_fallback':0x7d3c7e},'flow':{'forward':0x7d5824}}
        out=experiment.derive_profile(profile,'glassly',0x7d557c,0x7dbc58,0x6c)
        self.assertEqual(out['wake']['hook_fallback'],0x7d55e8)
        self.assertEqual(out['flow']['forward'],0x7dbc58)
        self.assertEqual(out['main_sha256'],'glassly')

if __name__=='__main__':unittest.main()
