import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import probe_post_screen_touch as probe
from run_original_boot_screen import EXPORTS


class PostScreenTouchTest(unittest.TestCase):
    def test_derived_runtime_preserves_boot_and_passes_the_guest_write_check(self):
        boot = (ROOT / 'tools/renode-original-boot-runtime.py').read_text()
        runtime = probe.derive_runtime(boot)
        self.assertTrue(runtime.startswith(boot.rstrip()))
        compile(runtime, 'run.py', 'exec')
        self.assertIn("post_spec['input_frame']", runtime)
        self.assertIn('post-screen-touch.json', runtime)

    def test_frozen_model_contains_exactly_one_reviewed_iom5_splice(self):
        source = probe.FROZEN.read_text()
        revised = probe.derive_touch_component(source)
        self.assertEqual(revised.count('public bool TryLoadEventFrame'), 1)
        self.assertIn(probe.IOM_COMPONENT.read_text(), revised)

    def test_existing_private_capture_can_reach_the_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory) / 'Blackwall'
            private.mkdir()
            with patch.object(probe, 'PRIVATE', private), \
                 patch.object(sys, 'argv', ['probe', '--output', str(private), '--audit-existing']), \
                patch.object(probe, 'audit_pair', return_value={'passed': True}) as audit:
                self.assertEqual(probe.main(), 0)
            audit.assert_called_once_with(private.resolve(), None)

    def test_explicit_workspace_does_not_depend_on_legacy_private_root(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / 'workspace'
            output = workspace / 'pair'
            output.mkdir(parents=True)
            profile = workspace / 'profile.json'
            profile.write_text('{}')
            with patch.object(probe, 'PRIVATE', Path(directory) / 'missing-private-root'), \
                    patch.object(probe, 'make_variant') as make_variant, \
                    patch('run_original_boot_screen.run', return_value=True):
                probe.execute_pair(output, profile, workspace)
            self.assertEqual([call.args[2] for call in make_variant.call_args_list], ['control', 'touch'])
            self.assertTrue(all(call.args[3] == workspace.resolve() for call in make_variant.call_args_list))

    def test_observation_window_rejects_matching_endpoints_with_bad_interior_timing(self):
        start = 1_400_000_000
        settled = {'ticks': start}
        record = dict(stabilization_ms=400, observation_ms=200, pulse_microseconds=250,
            settle_before={'ticks': 1_000_000_000}, settled=settled, observation_start=settled,
            samples=[{'ticks': start + i * 5_000_000} for i in range(1, 41)],
            after={'state': {'ticks': start + 200_000_000}})
        self.assertTrue(probe.full_observation_window(record, 'touch'))
        self.assertFalse(probe.full_observation_window(record, 'control'))
        self.assertFalse(probe.full_observation_window({**record, 'observation_ms': 199}, 'touch'))
        self.assertFalse(probe.full_observation_window(
            {**record, 'settle_before': {'ticks': 1_000_000_001}}, 'touch'))
        record['samples'][20]['ticks'] += 1
        self.assertFalse(probe.full_observation_window(record, 'touch'))

    def test_variant_rejects_rehashed_component_and_rehashed_input_profile(self):
        expected = {'run.py': probe.sha_bytes(b'approved')}
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            component = run / 'run.py'
            component.write_bytes(b'approved')
            profile = run / probe.INPUT_PROFILE_NAME
            probe.write_json(profile, probe.input_profile('touch'))
            manifest = dict(scenario='normal', components=expected.copy(),
                host_sources={profile.name: probe.sha(profile)})
            self.assertTrue(probe.variant_pins_match(run, manifest, expected, 'touch'))

            component.write_bytes(b'changed')
            self.assertFalse(probe.variant_pins_match(run, manifest, expected, 'touch'))
            manifest['components']['run.py'] = probe.sha(component)
            self.assertFalse(probe.variant_pins_match(run, manifest, expected, 'touch'))
            component.write_bytes(b'approved')
            manifest['components'] = expected.copy()

            probe.write_json(profile, {**probe.input_profile('touch'), 'input_frame': '00' * 16})
            manifest['host_sources'][profile.name] = probe.sha(profile)
            self.assertFalse(probe.variant_pins_match(run, manifest, expected, 'touch'))

    def test_baseline_requires_audited_pins_for_the_original_evidence(self):
        base = json.loads(probe.BASE.read_text())
        components = {name: spec['sha256'] for name, spec in base['components'].items()}
        with tempfile.TemporaryDirectory() as directory, patch('run_original_boot_screen.audit') as audit:
            baseline = Path(directory)
            audit_output = baseline / 'audit'
            probe.write_json(baseline / 'manifest.json', dict(scenario='normal', components=components))
            self.assertFalse(probe.audit_untouched_baseline(baseline, audit_output, base))
            audit.assert_not_called()
            pins = {name: 'digest' for name in (
                'renode.log', 'execution.json', 'cleanup.json', 'exports/artifact-witnesses.json',
                'exports/complete-screen.bin', 'exports/main-state-sram.bin',
                *('exports/' + filename for filename in EXPORTS.values()))}
            pins_path = baseline / 'artifacts.json'
            probe.write_json(pins_path, {name: value for name, value in pins.items() if name != 'renode.log'})
            self.assertFalse(probe.audit_untouched_baseline(baseline, audit_output, base))
            audit.assert_not_called()
            probe.write_json(pins_path, pins)
            audit.return_value = dict(passed=True, facts={})
            self.assertFalse(probe.audit_untouched_baseline(baseline, audit_output, base))
            audit.return_value = dict(passed=True, facts={'retained_artifact_pins': True})
            self.assertTrue(probe.audit_untouched_baseline(baseline, audit_output, base))

    def test_temporary_pair_audits_are_removed_after_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = probe.audit_pair(root)
            self.assertFalse(result.get('passed', False))
            self.assertEqual(list(root.glob('pair-audit-*')), [])


if __name__ == '__main__':
    unittest.main()
