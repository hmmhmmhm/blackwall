import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from imu_bootstrap_diagnostic import validate_capture


def expected_model_stop():
    return {
        'stop_reason': 'machine-stopped',
        'lockup': False,
        'cpu_faults': {'cfsr': 0, 'hfsr': 0},
        'memory_policy_violations': 0,
        'system_control': {'violations': 0},
        'display': {'rejections': 0, 'fault': ''},
        'unhandled_accesses': [
            {'name': 'iom4', 'operation': 'peer-write', 'accesses': 1,
             'address': 0x40054120, 'value': 4}
        ],
    }


class BootstrapCaptureTests(unittest.TestCase):
    def test_checkout_assembles_zero_board_from_original_or_redacted_fixture(self):
        import re
        from imu_base_template import PLACEHOLDER
        from shared_board import assemble

        root = Path(__file__).resolve().parents[1]
        board = (root / 'models/stock24/board.repl').read_bytes()
        strict = (root / 'models/stock24/strict.cs').read_bytes()
        redacted = re.sub(rb'(?m)(patchFeatureHex: ")[0-9a-fA-F]{750}("$)',
                          lambda match: match[1] + PLACEHOLDER + match[2], board)
        with self.assertRaisesRegex(ValueError, 'Shared-board base component hash mismatch'):
            assemble(strict, redacted)
        with self.assertRaisesRegex(ValueError, 'bootstrap board hash mismatch'):
            assemble(strict, redacted + b'\n', imu_bootstrap=True)
        _, synthetic = assemble(strict, redacted, imu_bootstrap=True)
        self.assertEqual(hashlib.sha256(synthetic).hexdigest(),
                         '8dff0316413b0240a70694a5b55fff371935a3f32a63532e8c01c9df235764ef')
        self.assertEqual(assemble(strict, board, imu_bootstrap=True)[1], synthetic)

    def test_checkout_rejects_synthetic_placeholder_as_guest_capture(self):
        from faceclaw_main import IMAGE
        from imu_bootstrap_diagnostic import validate_checkout_capture

        report = {'input': {'imu_feature_fixture': {'source': 'diagnostic-zero'},
                            'renode_image': IMAGE, 'renode_image_source': 'pinned-default'},
                  'observation': {'imu_feature_capture': {'guest_address': 0x20000200},
                                  'imu_feature_observation': {'captured': True, 'matches': 1,
                                                              'address': 0x20000200}}}
        with self.assertRaisesRegex(ValueError, 'not the matching base request'):
            validate_checkout_capture(Path('/nonexistent'), report, hashlib.sha256(bytes(375)).hexdigest())

    def test_checkout_rejects_boot_or_fixture_before_reading_firmware(self):
        from generic_main_probe import run

        mode = {'board': 'shared-experimental', 'observe_imu_feature': True,
                'wall_seconds': 120, 'virtual_seconds': 12, 'imu_bootstrap': True}
        for conflict in ({'boot_image': Path('boot.bin')}, {'preflight': True},
                         {'imu_feature_fixture': Path('feature.bin')}, {'imu_base_fixture': Path('base.bin')},
                         {'main_offset': 32}, {'wall_seconds': 119}):
            with self.subTest(conflict=conflict), self.assertRaisesRegex(ValueError, 'direct-main capture only'):
                run(Path('main.bin'), Path('output'), **(mode | conflict))

    def test_single_capture_even_when_run_stopped(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'capture.bin'
            data = bytes(range(250)) + bytes(range(125))
            path.write_bytes(data)
            report = {'observation': {'stop_reason': 'machine-stopped', 'imu_feature_capture': {
                'status': 'captured', 'matches': 1, 'size': 375,
                'sha256': hashlib.sha256(data).hexdigest(), 'guest_address': 0x20000200,
                'provenance': 'guest-request-at-observed-call'}}}
            self.assertEqual(validate_capture(report, path), hashlib.sha256(data).hexdigest())
            for key, value in [('matches', 2), ('status', 'not-observed'), ('size', 374),
                               ('guest_address', 0x20380000), ('sha256', '0' * 64)]:
                bad = {'observation': {'imu_feature_capture': dict(report['observation']['imu_feature_capture'], **{key: value})}}
                with self.assertRaises(ValueError):
                    validate_capture(bad, path)
            path.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                validate_capture(report, path)

    def test_missing_capture_and_symlink_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'capture.bin'
            with self.assertRaises(ValueError):
                validate_capture({'observation': {}}, path)
            path.write_bytes(bytes(375))
            link = Path(d) / 'link.bin'
            link.symlink_to(path)
            cap = {'status': 'captured', 'matches': 1, 'size': 375,
                   'sha256': hashlib.sha256(bytes(375)).hexdigest(), 'guest_address': 0x20000000,
                   'provenance': 'guest-request-at-observed-call'}
            with self.assertRaises(ValueError):
                validate_capture({'observation': {'imu_feature_capture': cap}}, link)

    def test_malformed_report_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'capture.bin'
            path.write_bytes(bytes(375))
            for report in (None, [], {'observation': None}, {'observation': {'imu_feature_capture': []}}):
                with self.subTest(report=report), self.assertRaises(ValueError):
                    validate_capture(report, path)

    def test_invocation_identity_and_failure_reason(self):
        from imu_bootstrap_diagnostic import validate_invocation
        package_hash = '1' * 64
        report = {'input': {'entry': 'main-reset', 'board': 'shared-experimental',
                            'virtual_seconds': 12, 'wall_seconds': 120,
                            'sha256': '2' * 64,
                            'model_sha256': {'strict.cs': '8497294db0e5a780c96daa32ec82f974da5779b578ed2a3fd2657602d79fe93c',
                                             'board.repl': '8dff0316413b0240a70694a5b55fff371935a3f32a63532e8c01c9df235764ef'},
                            'imu_feature_observer': {'scope': 'experimental-read-only', 'observer_sha256': '2dbed320f7ca4de3dbf56978905c00ec4c8cd8ebd0ca3383ba17f5e45b464323'}},
                  'package': {'package_sha256': package_hash, 'raw_sha256': '2' * 64},
                  'observation': expected_model_stop()}
        validate_invocation(report, package_hash, 2)
        validate_invocation(report, package_hash, 0)
        with self.assertRaisesRegex(ValueError, 'terminated unexpectedly'):
            validate_invocation(report, package_hash, 1)

        observation = report['observation']
        access = observation['unhandled_accesses'][0]
        for field, value in (
            ('lockup', True), ('lockup', 0),
            ('cpu_faults', {'cfsr': 65536, 'hfsr': 0}),
            ('cpu_faults', {'cfsr': 0, 'hfsr': 1073741824}),
            ('cpu_faults', {'cfsr': False, 'hfsr': 0}),
            ('cpu_faults', {'cfsr': 0}), ('cpu_faults', []),
            ('memory_policy_violations', 1), ('memory_policy_violations', 0.0),
            ('system_control', {'violations': 1}), ('system_control', {'violations': False}),
            ('system_control', {}),
            ('display', {'rejections': 1, 'fault': ''}),
            ('display', {'rejections': 0, 'fault': 'model-fault'}),
            ('display', {'rejections': 0, 'fault': []}),
            ('display', {'rejections': False, 'fault': ''}),
            ('unhandled_accesses', [access, dict(access, name='iom5')]),
            ('unhandled_accesses', [access, None]),
            ('unhandled_accesses', [dict(access, accesses=2)]),
            ('unhandled_accesses', [dict(access, accesses=True)]),
            ('unhandled_accesses', [dict(access, address=0x40054124)]),
            ('unhandled_accesses', [dict(access, value='4')]),
            ('error', 'runner reported an error'), ('cleanup_error', 'cleanup failed'),
        ):
            bad = dict(report, observation=dict(observation, **{field: value}))
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_invocation(bad, package_hash, 2)
        for field in ('lockup', 'cpu_faults', 'memory_policy_violations', 'system_control', 'display'):
            missing = observation.copy()
            del missing[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                validate_invocation(dict(report, observation=missing), package_hash, 2)

        for change in ('package', 'board', 'observer', 'stop', 'model'):
            bad = copy.deepcopy(report)
            if change == 'package': bad['package']['package_sha256'] = '3' * 64
            if change == 'board': bad['input']['board'] = 'stock24'
            if change == 'observer': bad['input']['imu_feature_observer']['observer_sha256'] = '4' * 64
            if change == 'stop': bad['observation']['unhandled_accesses'] = []
            if change == 'model': bad['input']['model_sha256']['board.repl'] = '5' * 64
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_invocation(bad, package_hash, 2)

    def test_source_manifest_checks_all_files_and_extras(self):
        from imu_bootstrap_diagnostic import verify_source_manifest
        import json
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'source'
            root.mkdir()
            (root / 'runner').write_bytes(b'original')
            manifest = Path(d) / 'manifest.json'
            manifest.write_text(json.dumps({'files': {'runner': hashlib.sha256(b'original').hexdigest()}}))
            verify_source_manifest(root, manifest)
            (root / 'runner').write_bytes(b'changed')
            with self.assertRaises(ValueError): verify_source_manifest(root, manifest)
            (root / 'runner').write_bytes(b'original')
            (root / 'extra').write_bytes(b'extra')
            with self.assertRaises(ValueError): verify_source_manifest(root, manifest)
            (root / 'extra').unlink()
            manifest.write_text(json.dumps({'files': {'../escape': '0' * 64}}))
            with self.assertRaises(ValueError): verify_source_manifest(root, manifest)

    def test_raw_main_invocation_requires_exact_source_and_zero_offset(self):
        from imu_bootstrap_diagnostic import validate_invocation
        h = 'a' * 64
        report = {'input': {'entry': 'main-reset', 'board': 'shared-experimental',
                            'virtual_seconds': 12, 'wall_seconds': 120, 'sha256': h,
                            'source_sha256': h, 'offset': 0,
                            'model_sha256': {'strict.cs': '8497294db0e5a780c96daa32ec82f974da5779b578ed2a3fd2657602d79fe93c',
                                             'board.repl': '8dff0316413b0240a70694a5b55fff371935a3f32a63532e8c01c9df235764ef'},
                            'imu_feature_observer': {'scope': 'experimental-read-only', 'observer_sha256': '2dbed320f7ca4de3dbf56978905c00ec4c8cd8ebd0ca3383ba17f5e45b464323'}},
                  'observation': expected_model_stop()}
        validate_invocation(report, h, 2, input_kind='raw')
        with self.assertRaisesRegex(ValueError, 'Diagnostic invocation identity mismatch'):
            validate_invocation(report, h, 2, input_kind='raw', historical_source=True)
        historical = copy.deepcopy(report)
        historical['input']['model_sha256']['strict.cs'] = '91041a9b07f903113ef4e57ab70fd63e4cb30a73b42d9bedd695ac6451f58a9d'
        validate_invocation(historical, h, 2, input_kind='raw', historical_source=True)
        with self.assertRaisesRegex(ValueError, 'Diagnostic invocation identity mismatch'):
            validate_invocation(historical, h, 2, input_kind='raw')
        for field, value in [('source_sha256', 'b' * 64), ('sha256', 'b' * 64), ('offset', 1)]:
            bad = copy.deepcopy(report); bad['input'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_invocation(bad, h, 2, input_kind='raw')
