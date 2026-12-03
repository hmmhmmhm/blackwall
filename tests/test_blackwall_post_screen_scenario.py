import importlib.util
from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_loader('blackwall_cli', SourceFileLoader('blackwall_cli', str(ROOT / 'blackwall')))
blackwall = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blackwall)


class BlackwallPostScreenScenarioTests(unittest.TestCase):
    def profile(self):
        return json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text())

    def test_new_scenario_is_available_in_the_cli(self):
        self.assertIn('post-screen-touch', blackwall.SCENARIOS)
        with tempfile.TemporaryDirectory() as directory:
            profile_file = Path(directory) / 'profile.json'
            profile = self.profile()
            profile_file.write_text(json.dumps(profile, separators=(',', ':')))
            with patch.object(sys, 'argv', ['blackwall', 'report', '--scenario', 'post-screen-touch', '--serve']), \
                    patch.object(blackwall, 'extract_volume', return_value=profile_file), \
                    patch.object(blackwall, 'apply_images'), patch.object(blackwall, 'pinned_inputs'), \
                    patch.object(blackwall, 'validate_post_screen_source'), \
                    patch.object(blackwall, 'run_post_screen_report', return_value=0) as run:
                self.assertEqual(blackwall.main(), 0)
            self.assertTrue(run.call_args.args[0].serve)
            canonical = (json.dumps(profile, ensure_ascii=False, indent=2) + '\n').encode()
            self.assertEqual(profile_file.read_bytes(), canonical)
            self.assertEqual(hashlib.sha256(profile_file.read_bytes()).hexdigest(), hashlib.sha256(canonical).hexdigest())

    def test_rejects_noncanonical_component_pin_before_asset_access(self):
        profile = self.profile()
        profile['components']['run.py']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'canonical stock24 profile'):
            blackwall.validate_post_screen_source(profile, Path('/tmp'))

    def test_stale_profile_error_explains_new_volume_recovery(self):
        profile = self.profile()
        profile['components']['run.py']['sha256'] = '0' * 64
        with self.assertRaises(ValueError) as raised:
            blackwall.validate_post_screen_source(profile, Path('/tmp'))
        message = str(raised.exception)
        self.assertIn('canonical stock24 profile', message)
        self.assertIn('new volume', message)
        self.assertIn('docs/architecture/docker-volume-workflow.md', message)

    def test_rejects_noncanonical_provenance_and_scope_notes_before_asset_access(self):
        for key in ('provenance', 'scope_notes'):
            with self.subTest(field=key):
                profile = self.profile()
                profile.pop(key)
                with self.assertRaisesRegex(ValueError, 'canonical stock24 profile'):
                    blackwall.validate_post_screen_source(profile, Path('/tmp'))

    def test_rejects_wrong_hardcoded_runner_asset_basenames(self):
        for key, basename in (('main', 'main.bin'), ('sram', 'sram-fill.bin'), ('itcm', 'itcm-fill.bin')):
            with self.subTest(asset=key):
                profile = self.profile()
                profile['assets'][key]['path'] = 'volume/renamed.bin'
                with self.assertRaisesRegex(ValueError, basename):
                    blackwall.validate_post_screen_source(profile, Path('/tmp'))

    def test_wrong_asset_hash_or_size_is_rejected_before_emulator_launch(self):
        for key in ('boot', 'main', 'sram', 'itcm'):
            with self.subTest(asset=key):
                for field in ('sha256', 'bytes'):
                    profile = self.profile()
                    profile['assets'][key][field] = ('0' * 64 if field == 'sha256' else profile['assets'][key][field] + 1)
                    with self.assertRaises(ValueError):
                        blackwall.validate_post_screen_source(profile, Path('/tmp'))

    def test_source_gate_does_not_mutate_the_canonical_profile(self):
        path = ROOT / 'docs/data/original-boot-stock24-profile.json'
        original = path.read_bytes()
        profile = json.loads(original)
        before = json.loads(json.dumps(profile))
        with patch('run_original_boot_screen.checked_asset', side_effect=ValueError('test fixture')):
            with self.assertRaisesRegex(ValueError, 'test fixture'):
                blackwall.validate_post_screen_source(profile, Path('/tmp'))
        self.assertEqual(profile, before)
        self.assertEqual(path.read_bytes(), original)

    def test_false_pair_audit_preserves_capture_and_blocks_report(self):
        import run_original_boot_screen as boot
        import probe_post_screen_touch as probe
        import post_screen_report

        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / 'owner-private'
            workspace.mkdir(mode=0o700)
            profile = workspace / 'profile.json'
            profile.write_text('{}')
            with patch.object(boot, 'derive'), patch.object(boot, 'run', return_value=True), \
                    patch.object(probe, 'execute_pair') as execute_pair, \
                    patch.object(probe, 'audit_pair', return_value={'passed': False}) as audit_pair, \
                    patch.object(post_screen_report, 'render_post_screen_report') as render:
                with self.assertRaisesRegex(ValueError, 'paired audit failed'):
                    blackwall.run_post_screen_report(type('Args', (), {'serve': False})(), workspace, profile)
            pair = workspace / 'run/pair'
            self.assertTrue(pair.is_dir())
            execute_pair.assert_called_once()
            audit_pair.assert_called_once()
            render.assert_not_called()

    def test_invalid_volume_profile_is_cleaned_up_on_preflight_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'new-private-output'
            args = type('Args', (), dict(scenario='post-screen-touch', capture=None,
                scenario_file=None, boot_image=None, main_image=None, port=8765,
                output=output, volume='fixture', serve=False))()
            def extract(_volume, destination):
                profile_file = destination / 'profile.json'
                profile_file.write_text('{}')
                return profile_file
            with patch.object(blackwall, 'extract_volume', side_effect=extract), \
                    patch.object(blackwall, 'apply_images'), patch.object(blackwall, 'pinned_inputs'):
                with self.assertRaises(KeyError):
                    blackwall.report(args)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
