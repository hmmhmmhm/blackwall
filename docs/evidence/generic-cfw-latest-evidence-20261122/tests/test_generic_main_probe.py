import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import generic_main_probe


class GenericMainInputTests(unittest.TestCase):
    def image(self, sp=0x2007fb00, pc=0x438011):
        return struct.pack('<II', sp, pc) + b'\x00' * 24

    def test_imu_observer_requires_one_exact_candidate(self):
        from unittest.mock import patch
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            main.write_bytes(self.image())
            sha = hashlib.sha256(main.read_bytes()).hexdigest()
            candidate = {'main_sha256': sha, 'source_sha256': sha, 'signature_sha256': '1' * 64,
                         'candidate': {'status': 'unique-aligned-match', 'aligned_count': 1,
                                       'addresses': ['0x438010']}}
            with patch('imu_loader_preflight.inspect', return_value=candidate):
                info = generic_main_probe.run(main, None, board='shared-experimental', preflight=True,
                                              observe_imu_feature=True)['input']
                self.assertEqual(info['imu_feature_observer']['candidate_pc'], 0x438010)
                self.assertEqual(info['imu_feature_observer']['compatibility'], 'unknown')
                self.assertGreater(info['imu_feature_observer']['observer_size'], 0)
            candidate['candidate']['status'] = 'ambiguous'
            with patch('imu_loader_preflight.inspect', return_value=candidate):
                with self.assertRaises(ValueError):
                    generic_main_probe.run(main, None, board='shared-experimental', preflight=True,
                                           observe_imu_feature=True)
            with self.assertRaises(ValueError):
                generic_main_probe.run(main, None, board='stock24', preflight=True, observe_imu_feature=True)

    def test_imu_capture_report_requires_verified_bytes_for_a_capture_claim(self):
        from unittest.mock import patch
        cases = (
            ('valid', True, 1, 'captured'),
            ('valid', True, 2, 'invalid-capture'),
            ('missing', True, 1, 'invalid-capture'),
            ('short', True, 1, 'invalid-capture'),
            ('symlink', True, 1, 'invalid-capture'),
            ('missing', False, 0, 'not-observed'),
            ('missing', None, 0, 'not-observed'),
        )
        for export, claimed, count, expected in cases:
            with self.subTest(export=export, claimed=claimed, count=count), tempfile.TemporaryDirectory() as folder:
                output = Path(folder)
                exports = output / 'exports'
                exports.mkdir()
                data = exports / 'imu-feature-observed.bin'
                if export == 'symlink':
                    target = output / 'target.bin'
                    target.write_bytes(bytes(375))
                    data.symlink_to(target)
                elif export != 'missing':
                    data.write_bytes(bytes(374 if export == 'short' else 375))
                frame = bytes(576 * 288)
                (exports / 'screen.bin').write_bytes(frame)
                (exports / 'screen-sram.bin').write_bytes(frame)
                observation = {'instructions': 1, 'display': {'has_detail': True,
                               'guest_address': 0x20000000, 'guest_snapshot': True}}
                if claimed is not None:
                    observation['imu_feature_observation'] = {'matches': count, 'address': 0x20000000,
                                                              'captured': claimed, 'error': ''}
                with patch.object(generic_main_probe, 'render_report', return_value='report'):
                    if expected == 'invalid-capture':
                        with self.assertRaisesRegex(RuntimeError, 'ended with invalid-imu-capture'):
                            generic_main_probe.finish_observation({'imu_feature_observer': True}, output,
                                                                  observation, 'main.bin')
                    else:
                        generic_main_probe.finish_observation({'imu_feature_observer': True}, output,
                                                              observation, 'main.bin')
                capture = observation['imu_feature_capture']
                self.assertEqual(capture['status'], expected)
                if expected == 'invalid-capture':
                    self.assertIn(data.name, capture['validation_error'])
                    self.assertNotIn('sha256', capture)
                self.assertEqual(observation['frame_capture']['validation'], 'guest-sram-match')

    def test_optional_imu_feature_fixture_preflight_and_fallback(self):
        import hashlib
        import re
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            main, fixture = root / 'main.bin', root / 'feature.bin'
            main.write_bytes(self.image())
            fallback = generic_main_probe.run(main, None, board='shared-experimental', preflight=True)['input']
            self.assertEqual(fallback['imu_feature_fixture']['source'], 'board-default')
            board = (Path(__file__).resolve().parents[1] / 'models/stock24/board.repl').read_text()
            match = re.search(r'^\s*patchFeatureHex: "([0-9a-f]{750})"', board, re.MULTILINE)
            fixture.write_bytes(bytes.fromhex(match.group(1)))
            identical = generic_main_probe.run(main, None, board='shared-experimental', preflight=True,
                                              imu_feature_fixture=fixture)['input']
            self.assertEqual(identical['model_sha256']['board.repl'], fallback['model_sha256']['board.repl'])
            fixture.write_bytes(bytes(range(250)) + bytes(range(125)))
            supplied = generic_main_probe.run(main, None, board='shared-experimental', preflight=True,
                                              imu_feature_fixture=fixture)['input']
            self.assertEqual(supplied['imu_feature_fixture']['source'], 'user-supplied')
            self.assertEqual(supplied['imu_feature_fixture']['sha256'], hashlib.sha256(fixture.read_bytes()).hexdigest())
            self.assertEqual(supplied['imu_feature_fixture']['compatibility'], 'unknown')
            self.assertNotEqual(supplied['model_sha256']['board.repl'], fallback['model_sha256']['board.repl'])
            for length in (0, 374, 376):
                fixture.write_bytes(bytes(length))
                with self.subTest(length=length), self.assertRaisesRegex(ValueError, 'exactly 375'):
                    generic_main_probe.run(main, None, board='shared-experimental', preflight=True,
                                           imu_feature_fixture=fixture)

    def test_auto_board_uses_only_exact_reviewed_main_hash(self):
        from unittest.mock import patch
        self.assertEqual(generic_main_probe.REVIEWED_BOARD_IMAGES.get(
            '33576ba6fabeeec616d2283611873f4e33b81c7fcefa7ac9de2c5ad1049f50fe'), 'faceclaw38')
        for digest, expected in generic_main_probe.REVIEWED_BOARD_IMAGES.items():
            with self.subTest(digest=digest), patch.object(generic_main_probe, 'inspect_image', return_value={'sha256': digest}):
                result = generic_main_probe.run('unused', None, board='auto', preflight=True)
                self.assertEqual(result['input']['board'], expected)
                self.assertEqual(result['input']['board_selection'], 'exact-main-sha256')
                implicit = generic_main_probe.run('unused', None, preflight=True)
                self.assertEqual(implicit['input']['board'], expected)
                self.assertEqual(implicit['input']['board_selection'], 'default-exact-main-sha256')
                self.assertEqual(result['compatibility'], 'unknown')
        with patch.object(generic_main_probe, 'inspect_image', return_value={'sha256': '0' * 64}):
            with self.assertRaisesRegex(ValueError, 'select --board explicitly'):
                generic_main_probe.run('unused', None, board='auto', preflight=True)
        stock = next(digest for digest, board in generic_main_probe.REVIEWED_BOARD_IMAGES.items() if board == 'stock24')
        with patch.object(generic_main_probe, 'inspect_image', return_value={'sha256': stock}):
            with self.assertRaisesRegex(ValueError, 'already part of stock24'):
                generic_main_probe.run('unused', None, board='auto', controller_profile='startup-version', preflight=True)

    def test_auto_board_cli_rejects_unrecognized_valid_image(self):
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            main.write_bytes(self.image())
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(main),
                                     '--board', 'auto', '--preflight'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('select --board explicitly', result.stderr)

    def test_reference_board_comparison_is_recorded_without_compatibility_claim(self):
        from unittest.mock import patch
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            main.write_bytes(self.image())
            digest = hashlib.sha256(main.read_bytes()).hexdigest()
            audit = {'board': 'stock24', 'candidate_sha256': digest, 'source_sha256': digest,
                     'counts': {'same-offset': 21, 'different': 1, 'outside-candidate': 0},
                     'compatibility': 'unknown'}
            with patch('board_anchor_audit.audit', return_value=audit):
                result = generic_main_probe.run(main, None, board='stock24', preflight=True,
                                                reference_main=Path(folder) / 'reference.bin')
            self.assertEqual(result['input']['board_anchor_audit'], audit)
            self.assertEqual(result['compatibility'], 'unknown')
            with patch('board_anchor_audit.audit', return_value=dict(audit, candidate_sha256='0' * 64)):
                with self.assertRaisesRegex(ValueError, 'changed'):
                    generic_main_probe.run(main, None, board='stock24', preflight=True,
                                           reference_main=Path(folder) / 'reference.bin')

    def test_fingerprint_preflight_requires_matching_board_and_input(self):
        import hashlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            main.write_bytes(self.image())
            fp = Path(folder) / 'fingerprint.json'
            fp.write_text('{}')
            digest = hashlib.sha256(main.read_bytes()).hexdigest()
            comparison = {'board': 'stock24', 'candidate_sha256': digest, 'source_sha256': digest,
                          'offset': 0, 'counts': {'same-offset': 1, 'different': 0, 'outside-candidate': 0},
                          'compatibility': 'unknown'}
            with patch('board_anchor_audit.compare_fingerprint', return_value=comparison):
                result = generic_main_probe.run(main, None, board='stock24', preflight=True, reference_fingerprint=fp)
            self.assertEqual(result['input']['board_fingerprint_audit']['counts'], comparison['counts'])
            self.assertEqual(result['compatibility'], 'unknown')
            with patch('board_anchor_audit.compare_fingerprint', return_value=dict(comparison, board='shared-experimental')):
                with self.assertRaisesRegex(ValueError, 'board'):
                    generic_main_probe.run(main, None, board='stock24', preflight=True, reference_fingerprint=fp)
            with patch('board_anchor_audit.compare_fingerprint', return_value=dict(comparison, source_sha256='0' * 64)):
                with self.assertRaisesRegex(ValueError, 'changed'):
                    generic_main_probe.run(main, None, board='stock24', preflight=True, reference_fingerprint=fp)
            with self.assertRaisesRegex(ValueError, 'reference'):
                generic_main_probe.run(main, None, board='stock24', preflight=True, reference_fingerprint=fp, reference_main=main)

    def test_docker_bind_mount_preserves_special_path_characters(self):
        import csv
        for source in ('/tmp/ordinary path', '/tmp/with,comma', '/tmp/with"quote,and,comma'):
            mount = generic_main_probe.docker_bind_mount(source, '/work', readonly=True)
            fields = next(csv.reader([mount], strict=True))
            self.assertEqual(fields, ['type=bind', 'source=' + source, 'target=/work', 'readonly'])

    def test_precise_input_requires_touch_and_virtual_time(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            main.write_bytes(self.image())
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            base = [sys.executable, str(cli), 'probe-main', '--main-image', str(main),
                    '--board', 'faceclaw38', '--preflight', '--precise-input-start']
            for extra in ([], ['--virtual-seconds', '2'], ['--device-touch-screen']):
                result = subprocess.run(base + extra, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
            result = subprocess.run(base + ['--virtual-seconds', '2', '--device-touch-screen'],
                                    capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)['input']
            self.assertTrue(info['precise_input_start'])
            self.assertEqual(len(info['precise_timer_sha256']), 64)
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(main),
                                     '--board', 'faceclaw38', '--preflight', '--virtual-seconds', '2', '--device-touch-screen'],
                                    capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)['input']
            self.assertIs(info['precise_input_start'], False)
            self.assertNotIn('precise_timer_sha256', info)

    def test_precise_timer_requires_target_and_actual_touch_time(self):
        good = {'precise_input_timer': {'fired': True, 'ready': True, 'fired_ticks': 2000000000,
                                        'target_ticks': 2000000000},
                'device_touch_scenario': {'accepted': True, 'start_ticks': 2000000000}}
        self.assertTrue(generic_main_probe.precise_input_verified(good, 2))
        for field, value in [('fired', False), ('ready', False), ('fired_ticks', 2000000001),
                             ('target_ticks', 1000000000)]:
            changed = {'precise_input_timer': dict(good['precise_input_timer'], **{field: value}),
                       'device_touch_scenario': dict(good['device_touch_scenario'])}
            self.assertFalse(generic_main_probe.precise_input_verified(changed, 2))
        changed = {'precise_input_timer': dict(good['precise_input_timer']),
                   'device_touch_scenario': dict(good['device_touch_scenario'], start_ticks=2000000001)}
        self.assertFalse(generic_main_probe.precise_input_verified(changed, 2))

    def test_host_limit_precedes_unstarted_touch_scenario(self):
        observation = {'instructions': 100, 'stop_reason': 'host-limit',
                       'virtual_limit_requested': True,
                       'device_touch_scenario': {'attempted': False,
                                                 'error': 'Startup did not reach the requested virtual limit'}}
        self.assertEqual(generic_main_probe.interpret_observation(observation), 'virtual-limit-not-reached')

    def test_firmware_input_rejects_nonregular_files(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'regular file'):
                generic_main_probe.inspect_image(folder)
            if hasattr(os, 'mkfifo'):
                fifo = Path(folder) / 'firmware.fifo'
                os.mkfifo(fifo)
                with self.assertRaisesRegex(ValueError, 'regular file'):
                    generic_main_probe.inspect_boot(fifo)

    def test_bounded_reader_rejects_data_beyond_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'image.bin'
            image.write_bytes(b'abcde')
            self.assertEqual(generic_main_probe.read_bounded_image(image, 5, 'too large'), b'abcde')
            with self.assertRaisesRegex(ValueError, 'too large'):
                generic_main_probe.read_bounded_image(image, 4, 'too large')

    def test_shared_iom_is_explicit_and_changes_recorded_model(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            boot = Path(folder) / 'boot.bin'
            main.write_bytes(self.image())
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            common = [sys.executable, str(cli), 'probe-main', '--main-image', str(main),
                      '--boot-image', str(boot), '--board', 'faceclaw38', '--preflight']
            default = subprocess.run(common, capture_output=True, text=True, check=True)
            enabled = subprocess.run(common + ['--shared-iom'], capture_output=True, text=True, check=True)
            a, b = json.loads(default.stdout)['input'], json.loads(enabled.stdout)['input']
            for result in (a, b):
                self.assertEqual(result['mspi1_retention_model']['scope'], 'all-generic-main-profiles')
                self.assertTrue(result['mspi1_retention_model']['configured'])
                self.assertFalse(result['mspi1_retention_model']['hardware_verified'])
            self.assertFalse(a['experimental_shared_iom'])
            self.assertTrue(b['experimental_shared_iom'])
            self.assertNotEqual(a['model_sha256'], b['model_sha256'])
            self.assertEqual(a['sha256'], b['sha256'])

    def test_retention_assumption_is_reported_for_each_explicit_board_and_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            boot = Path(folder) / 'boot.bin'
            main.write_bytes(self.image())
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            for board in ('stock24', 'stock23', 'faceclaw38', 'shared-experimental'):
                for boot_image in (None, boot):
                    with self.subTest(board=board, boot=boot_image is not None):
                        info = generic_main_probe.run(main, None, board=board, boot_image=boot_image, preflight=True)['input']
                        self.assertTrue(info['mspi1_retention_model']['configured'])
                        self.assertFalse(info['mspi1_retention_model']['hardware_verified'])

    def test_cold_boot_model_requires_boot_and_is_recorded(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            main, boot = Path(folder) / 'main.bin', Path(folder) / 'boot.bin'
            main.write_bytes(self.image())
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            common = [sys.executable, str(cli), 'probe-main', '--main-image', str(main), '--board', 'faceclaw38', '--preflight', '--stock24-cold-boot']
            no_boot = subprocess.run(common, capture_output=True, text=True)
            self.assertNotEqual(no_boot.returncode, 0)
            self.assertIn('requires', no_boot.stderr)
            result = subprocess.run(common + ['--boot-image', str(boot), '--shared-iom'], capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)['input']
            self.assertTrue(info['experimental_stock24_cold_boot'])
            self.assertTrue(info['experimental_shared_iom'])

    def test_cold_boot_allows_explicit_rtc_write_profile(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            main, boot = Path(folder) / 'main.bin', Path(folder) / 'boot.bin'
            main.write_bytes(self.image())
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            common = [sys.executable, str(Path(__file__).resolve().parents[1] / 'blackwall'),
                      'probe-main', '--main-image', str(main), '--boot-image', str(boot),
                      '--board', 'faceclaw38', '--preflight', '--stock24-cold-boot', '--shared-iom']
            default = json.loads(subprocess.run(common, capture_output=True, text=True, check=True).stdout)['input']
            enabled = json.loads(subprocess.run(common + ['--rtc-profile', 'independent-weekday'],
                                                 capture_output=True, text=True, check=True).stdout)['input']
            self.assertEqual(default['rtc_effective'], 'counter-writes-disabled')
            self.assertEqual(enabled['rtc_effective'], 'independent-weekday')
            self.assertNotEqual(default['model_sha256']['board.repl'], enabled['model_sha256']['board.repl'])
            self.assertTrue(enabled['experimental_stock24_cold_boot'])

    def test_cold_boot_allows_explicit_version_controller_profile(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            main, boot = Path(folder) / 'main.bin', Path(folder) / 'boot.bin'
            main.write_bytes(self.image())
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            cmd = [sys.executable, str(Path(__file__).resolve().parents[1] / 'blackwall'),
                   'probe-main', '--main-image', str(main), '--boot-image', str(boot),
                   '--board', 'faceclaw38', '--preflight', '--stock24-cold-boot', '--shared-iom',
                   '--rtc-profile', 'independent-weekday', '--controller-profile', 'startup-version',
                   '--controller-version-limit', '2']
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)['input']
            self.assertEqual(info['controller_profile'], 'startup-version')
            self.assertEqual(info['controller_version_limit'], 2)
            self.assertEqual(info['rtc_effective'], 'independent-weekday')
            self.assertTrue(info['experimental_stock24_cold_boot'])

    def test_multiple_valid_vectors_are_accepted_without_hash_allowlist(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'main.bin'
            for sp, pc in [(0x2007fb00, 0x438011), (0x20380000, 0x438019)]:
                path.write_bytes(self.image(sp, pc))
                result = generic_main_probe.inspect_image(path)
                self.assertEqual(result['reset'], pc)
                self.assertEqual(result['stack'], sp)

    def test_invalid_or_out_of_range_vectors_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'main.bin'
            for contents in [b'', self.image(0x10000000), self.image(0x2007fb04),
                             self.image(pc=0x438001), self.image(pc=0x438010), self.image(pc=0x440001)]:
                path.write_bytes(contents)
                with self.assertRaises(ValueError):
                    generic_main_probe.inspect_image(path)

    def test_preflight_records_explicit_immutable_image_without_running_docker(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'main.bin'
            image.write_bytes(self.image())
            image_id = 'sha256:' + 'a' * 64
            report = generic_main_probe.run(image, None, board='faceclaw38', preflight=True, renode_image=image_id)
            self.assertEqual(report['input']['renode_image'], image_id)
            self.assertEqual(report['input']['renode_image_source'], 'explicit-unreviewed')
            self.assertFalse(report['executed'])
            with self.assertRaises(ValueError):
                generic_main_probe.run(image, None, preflight=True, renode_image='untrusted:latest')

    def test_explicit_image_inspection_rejects_wrong_id_and_platform(self):
        import json
        from unittest.mock import patch
        image_id='sha256:'+'a'*64
        def result(data): return subprocess.CompletedProcess([],0,json.dumps(data),'')
        for data in ({'Id':'sha256:'+'b'*64,'Os':'linux','Architecture':'amd64'},
                     {'Id':image_id,'Os':'windows','Architecture':'amd64'},
                     {'Id':image_id,'Os':'linux','Architecture':'other'}):
            with self.subTest(data=data), patch.object(generic_main_probe.subprocess,'run',return_value=result(data)):
                with self.assertRaises(ValueError):generic_main_probe.inspect_renode_image(image_id)
        with patch.object(generic_main_probe.subprocess,'run',return_value=result({'Id':image_id,'Os':'linux','Architecture':'amd64'})):
            self.assertEqual(generic_main_probe.inspect_renode_image(image_id),{'os':'linux','architecture':'amd64'})

    def test_compare_files_renders_retained_reports(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            info={'sha256':'a','entry':'main-reset','board':'stock24'}
            report={'input':info,'observation':{'instructions':1}}
            left=root/'left.json';right=root/'right.json'
            left.write_text(json.dumps(report));right.write_text(json.dumps(report))
            result=generic_main_probe.compare_files(left,right,root/'comparison')
            self.assertTrue(result.is_file())

    def test_oversized_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'main.bin'
            path.write_bytes(self.image() + bytes(0x3c0000))
            with self.assertRaises(ValueError):
                generic_main_probe.inspect_image(path)

    def test_cli_rejects_invalid_input_with_failure_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = root / 'invalid.bin'
            image.write_bytes(b'not a main image')
            output = root / 'output'
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(image),
                                     '--output', str(output)], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertTrue((output / 'dashboard/index.html').is_file())
            self.assertFalse((output / 'main.bin').exists())

    def test_explicit_offset_extracts_raw_payload_without_guessing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.bin'
            raw = self.image()
            path.write_bytes(bytes(160) + raw)
            with self.assertRaises(ValueError):
                generic_main_probe.inspect_image(path)
            info = generic_main_probe.inspect_image(path, offset=160)
            self.assertEqual(info['size'], len(raw))
            self.assertEqual(info['reset'], 0x438011)
            self.assertEqual(info['offset'], 160)
            self.assertNotEqual(info['source_sha256'], info['sha256'])
            self.assertEqual(info['source_size'], 160 + len(raw))
            with self.assertRaises(ValueError):
                generic_main_probe.inspect_image(path, offset=161)

    def test_boot_vector_must_be_inside_boot_mapping(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'boot.bin'
            path.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
            self.assertEqual(generic_main_probe.inspect_boot(path)['reset'], 0x410011)
            path.write_bytes(struct.pack('<II', 0x2007fb00, 0x438011) + bytes(24))
            with self.assertRaises(ValueError):
                generic_main_probe.inspect_boot(path)

    def test_reset_first_halfword_must_fit_in_image(self):
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.bin'
            boot = Path(folder) / 'boot.bin'
            main.write_bytes(struct.pack('<II', 0x2007fb00, 0x438009) + b'\x00')
            boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x41000b) + b'\x00' * 3)
            with self.assertRaisesRegex(ValueError, 'Reset vector'):
                generic_main_probe.inspect_image(main)
            with self.assertRaisesRegex(ValueError, 'Boot reset'):
                generic_main_probe.inspect_boot(boot)
            main.write_bytes(main.read_bytes() + b'\x00')
            boot.write_bytes(boot.read_bytes() + b'\x00')
            self.assertEqual(generic_main_probe.inspect_image(main)['reset'], 0x438009)
            self.assertEqual(generic_main_probe.inspect_boot(boot)['reset'], 0x41000b)

    def test_preflight_checks_unknown_image_without_starting_emulator(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'candidate.bin'
            image.write_bytes(self.image())
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(image), '--board', 'stock24', '--preflight'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data['compatibility'], 'unknown')
            self.assertFalse(data['executed'])
            self.assertEqual(data['input']['sha256'], __import__('hashlib').sha256(image.read_bytes()).hexdigest())
            self.assertIn('strict.cs', data['input']['model_sha256'])
            self.assertEqual(list(Path(folder).iterdir()), [image])

    def test_preflight_rejects_unreviewed_model_hash(self):
        from unittest.mock import patch
        import faceclaw_main
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'candidate.bin'
            image.write_bytes(self.image())
            with patch.dict(faceclaw_main.COMPONENTS, {'strict.cs': '0' * 64}):
                with self.assertRaisesRegex(ValueError, 'component hash mismatch'):
                    generic_main_probe.run(image, None, board='faceclaw38', preflight=True)
            self.assertEqual(list(Path(folder).iterdir()), [image])

    def test_preflight_rejects_bad_vector_without_output(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'bad.bin'
            image.write_bytes(b'invalid')
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            result = subprocess.run([sys.executable, str(cli), 'probe-main', '--main-image', str(image), '--preflight'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(list(Path(folder).iterdir()), [image])

    def test_bootloader_requires_compatible_board_before_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, 'board'):
                generic_main_probe.run(Path(folder) / 'missing-main.bin', output,
                                       board='unknown', boot_image=Path(folder) / 'missing-boot.bin')
            self.assertFalse(output.exists())

    def test_boot_fixture_keeps_family_specific_addresses(self):
        from faceclaw_main import ROOT
        strict = (ROOT / 'models/faceclaw38/strict.cs').read_text()
        board = (ROOT / 'models/faceclaw38/board.repl').read_text()
        stock = (ROOT / 'models/stock24/strict.cs').read_text()
        changed_strict, changed_board = generic_main_probe.apply_boot_fixture(strict, board, stock)
        self.assertIn('BindBootImage(', changed_strict)
        self.assertIn('bootReadPc: 0x42e582', changed_board)
        self.assertIn('readPc: 0x48a7a4', changed_board)
        self.assertIn('boot: Memory.MappedMemory @ sysbus 0x410000', changed_board)


class GenericMainReportTests(unittest.TestCase):
    def test_interpretation_never_calls_execution_boot_success(self):
        result = generic_main_probe.interpret_observation({'instructions': 123, 'pc': 0x438020, 'paused': False})
        self.assertEqual(result, 'execution-observed')
        self.assertNotIn('success', result)
        self.assertEqual(generic_main_probe.interpret_observation({'instructions': 0, 'pc': 0, 'paused': True}), 'machine-stopped')

    def test_report_escapes_image_name_and_marks_profile_experimental(self):
        page = generic_main_probe.render_report({'sha256': 'abc', 'reset': 0x438011, 'size': 32},
                                                {'instructions': 2, 'pc': 0x438020, 'paused': False}, '<test>')
        self.assertIn('&lt;test&gt;', page)
        self.assertIn('experimental', page.lower())
        self.assertIn('not evidence of a successful boot', page.lower())

    def test_guest_pause_is_not_reported_as_observation_limit(self):
        self.assertEqual(generic_main_probe.interpret_observation(
            {'instructions': 100, 'paused': True, 'halted': False}), 'machine-stopped')

    def test_faults_are_not_reported_as_normal_observation(self):
        self.assertEqual(generic_main_probe.interpret_observation(
            {'instructions': 100, 'paused': False, 'memory_policy_violations': 1}), 'model-fault')
        self.assertEqual(generic_main_probe.interpret_observation(
            {'instructions': 100, 'paused': False, 'display': {'rejections': 1}}), 'model-fault')
        self.assertEqual(generic_main_probe.interpret_observation(
            {'instructions': 100, 'paused': False, 'system_control': {'violations': 1}}), 'model-fault')
        self.assertEqual(generic_main_probe.interpret_observation(
            {'instructions': 100, 'paused': False, 'cpu_faults': {'cfsr': 1, 'hfsr': 0}}), 'cpu-fault')

    def test_invalid_observation_duration_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, 'duration'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, wall_seconds=0)
            self.assertFalse(output.exists())

    def test_report_only_links_display_when_frame_was_captured(self):
        info = {'sha256': 'abc', 'reset': 0x438011, 'size': 32}
        observed = {'instructions': 2, 'pc': 0x438020, 'paused': False}
        self.assertNotIn('screen.png', generic_main_probe.render_report(info, observed, 'test'))
        self.assertIn('screen.png', generic_main_probe.render_report(info, observed, 'test', has_frame=True))

    def test_unknown_board_is_rejected_before_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, 'board'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, board='unknown')
            self.assertFalse(output.exists())

    def test_rtc_profile_is_explicit_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, 'RTC'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, rtc_profile='unknown')
            self.assertFalse(output.exists())

    def test_rtc_profile_uses_independent_weekday_model(self):
        from faceclaw_main import ROOT
        strict = (ROOT / 'models/faceclaw38/strict.cs').read_text()
        board = (ROOT / 'models/faceclaw38/board.repl').read_text()
        stock = (ROOT / 'models/stock24/strict.cs').read_text()
        changed_strict, changed_board = generic_main_probe.apply_rtc_profile(strict, board, stock)
        self.assertIn('bool independentWeekday=false', changed_strict)
        self.assertIn('halLowUpperWrites: true\n    independentWeekday: true', changed_board)
        self.assertNotEqual(strict, changed_strict)

    def test_controller_profile_is_explicit_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, 'controller'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, controller_profile='unknown')
            self.assertFalse(output.exists())
            with self.assertRaisesRegex(ValueError, 'requires'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, controller_version_limit=2)
            self.assertFalse(output.exists())

    def test_controller_profile_enables_one_local_version_response(self):
        from faceclaw_main import ROOT
        strict = (ROOT / 'models/faceclaw38/strict.cs').read_text()
        board = (ROOT / 'models/faceclaw38/board.repl').read_text()
        stock = (ROOT / 'models/stock24/strict.cs').read_text()
        changed_strict, changed_board = generic_main_probe.apply_controller_profile(strict, board, stock)
        self.assertIn('runtimeLocalVersionLimit=0', changed_strict)
        self.assertIn('runtimeLocalVersionLimit: 1', changed_board)
        self.assertIn('runtimeLocalVersionHex: "0d34120d5a007856"', changed_board)
        _, twice = generic_main_probe.apply_controller_profile(strict, board, stock, limit=2)
        self.assertIn('runtimeLocalVersionLimit: 2', twice)
        with self.assertRaisesRegex(ValueError, 'limit'):
            generic_main_probe.apply_controller_profile(strict, board, stock, limit=33)

    def test_comparison_identifies_different_models_and_observations(self):
        base = {'input': {'sha256': 'a', 'board': 'stock24', 'model_sha256': {'board.repl': 'x'}},
                'observation': {'instructions': 100, 'virtual_ticks': 42, 'display': {'has_detail': False}}}
        other = {'input': {'sha256': 'b', 'board': 'faceclaw38', 'model_sha256': {'board.repl': 'y'}},
                 'observation': {'instructions': 200, 'virtual_ticks': 43, 'display': {'has_detail': True}}}
        result = generic_main_probe.compare_reports(base, other)
        self.assertFalse(result['same_model'])
        self.assertEqual(result['left']['instructions'], 100)
        self.assertIsNone(result['right']['frame_observed'])
        self.assertTrue(result['right']['display_detail_reported'])
        self.assertEqual(result['left']['source_sha256'], 'a')
        self.assertIn('different model', generic_main_probe.render_comparison(result).lower())
        self.assertIn('not exact', generic_main_probe.render_comparison(result).lower())

    def test_comparison_rejects_different_imu_observer_configuration(self):
        info = {'sha256': 'a', 'board': 'stock24', 'model_sha256': {'board.repl': 'x'},
                'runtime_sha256': 'b', 'probe_sha256': 'c', 'renode_image': 'd', 'wall_seconds': 20,
                'rtc_effective': 'independent-weekday', 'controller_profile': 'fixture-default',
                'entry': 'main-reset', 'entry_observer': True}
        def report(observer=None):
            data = dict(info)
            if observer is not None:
                data['imu_feature_observer'] = observer
            return {'input': data, 'observation': {'instructions': 1}}
        first = {'candidate_pc': 0x556586, 'observer_sha256': '1' * 64}
        second = {'candidate_pc': 0x52272e, 'observer_sha256': '1' * 64}
        self.assertTrue(generic_main_probe.compare_reports(report(first), report(first))['same_model'])
        self.assertFalse(generic_main_probe.compare_reports(report(first), report(second))['same_model'])
        self.assertFalse(generic_main_probe.compare_reports(report(), report(first))['same_model'])
        self.assertFalse(generic_main_probe.compare_reports(report({'candidate_pc': True}), report({'candidate_pc': True}))['same_model'])

    def test_comparison_never_confuses_display_flag_with_validated_capture(self):
        def report(observation):
            return {'input': {'sha256': 'x'}, 'observation': observation}
        invalid = {'display': {'has_detail': True}, 'frame_validation_error': 'capture missing'}
        captured = {'display': {'has_detail': True}, 'frame_capture': {'status': 'captured', 'sha256': 'a' * 64}}
        result = generic_main_probe.compare_reports(report(invalid), report(captured))
        self.assertFalse(result['left']['frame_observed'])
        self.assertTrue(result['right']['frame_observed'])

    def test_different_boot_inputs_are_not_reported_as_same_conditions(self):
        info = {'sha256': 'main', 'board': 'stock24', 'model_sha256': {'strict.cs': 'a'},
                'runtime_sha256': 'b', 'probe_sha256': 'c', 'renode_image': 'd', 'wall_seconds': 20,
                'rtc_effective': 'independent-weekday', 'controller_profile': 'fixture-default',
                'entry': 'boot-reset'}
        first = {'input': dict(info, boot={'sha256': 'boot-a'}), 'observation': {'instructions': 1}}
        second = {'input': dict(info, boot={'sha256': 'boot-b'}), 'observation': {'instructions': 1}}
        self.assertFalse(generic_main_probe.compare_reports(first, second)['same_model'])

    def test_invalid_comparison_data_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'report'):
            generic_main_probe.compare_reports({}, {})

    def test_report_includes_observation_samples(self):
        page = generic_main_probe.render_report({'sha256': 'x'},
            {'instructions': 5, 'samples': [{'elapsed_seconds': 1, 'instructions': 5}]}, 'test')
        self.assertIn('Observation samples', page)
        self.assertIn('elapsed_seconds', page)

    def test_report_identifies_boot_reset_entry(self):
        page = generic_main_probe.render_report({'sha256': 'x', 'entry': 'boot-reset'},
                                                 {'instructions': 1}, 'test')
        self.assertIn('bootloader reset', page.lower())
        self.assertNotIn('starts at main reset', page.lower())

    def test_main_handoff_is_distinct_from_instruction_execution(self):
        info = {'entry': 'boot-reset', 'entry_observer': True, 'reset': 0x601a3f}
        observed = {'instructions': 1, 'entry_observation': {'main_reset_hits': 1, 'dropped_events': 0,
                     'context': {'pc': 0x601a3e}}}
        self.assertEqual(generic_main_probe.main_entry_status(info, observed), 'observed')
        self.assertEqual(generic_main_probe.main_entry_status(info, {'instructions': 100,
                         'entry_observation': {'main_reset_hits': 0, 'dropped_events': 0}}), 'not-observed')
        self.assertEqual(generic_main_probe.main_entry_status(info, {'instructions': 100}), 'unavailable')
        self.assertEqual(generic_main_probe.main_entry_status(dict(info, entry_observer=False), observed), 'observer-disabled')
        self.assertEqual(generic_main_probe.main_entry_status(dict(info, entry='main-reset'), observed), 'not-instrumented')
        direct = dict(info, entry='main-reset', entry_observer_scope='main-reset')
        self.assertEqual(generic_main_probe.main_entry_status(direct, observed), 'observed')
        self.assertEqual(generic_main_probe.main_entry_status(dict(direct, entry_observer=False), observed), 'observer-disabled')
        bad = {'entry_observation': {'main_reset_hits': 1, 'dropped_events': 0, 'context': {'pc': 0x601a40}}}
        self.assertEqual(generic_main_probe.main_entry_status(info, bad), 'context-mismatch')
        self.assertIn('Main reset entry: observed', generic_main_probe.render_report(info, observed, 'test'))

    def test_comparison_and_report_expose_reset_context_mismatch(self):
        info = {'sha256': 'a' * 64, 'entry': 'boot-reset', 'entry_observer': True,
                'reset': 0x601a3f, 'stack': 0x2007fb00, 'load_address': 0x438000}
        observation = {'instructions': 1, 'entry_observation': {'main_reset_hits': 1,
                       'context': {'pc': 0x601a3e, 'sp': 0x2007fb04, 'vector_table': 0x438000}}}
        report = {'input': info, 'observation': observation}
        result = generic_main_probe.compare_reports(report, report)
        self.assertEqual(result['left']['main_entry'], 'observed')
        self.assertEqual(result['left']['reset_context'], 'mismatch')
        self.assertIn('Reset context: mismatch', generic_main_probe.render_report(info, observation, 'test'))
        del observation['entry_observation']['context']['sp']
        self.assertEqual(generic_main_probe.compare_reports(report, report)['left']['reset_context'], 'unavailable')

    def test_stock23_board_uses_recorded_vendor_variant(self):
        from faceclaw_main import ROOT
        board = (ROOT / 'models/faceclaw38/board.repl').read_text()
        converted = generic_main_probe.apply_stock23_variant(board)
        self.assertIn('f2ff08ff7c010f', converted)
        self.assertNotIn('f2ff08ff7d010f', converted)
        with self.assertRaisesRegex(ValueError, 'stock23'):
            generic_main_probe.apply_stock23_variant(converted)

    def test_invalid_virtual_observation_limit_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'output'
            with self.assertRaisesRegex(ValueError, '[Vv]irtual'):
                generic_main_probe.run(Path(folder) / 'missing.bin', output, virtual_seconds=0)
            self.assertFalse(output.exists())

    def test_virtual_limit_not_reached_is_not_normal_completion(self):
        result = generic_main_probe.interpret_observation({'instructions': 100, 'paused': False,
            'stop_reason': 'host-limit', 'virtual_limit_requested': True})
        self.assertEqual(result, 'virtual-limit-not-reached')


if __name__ == '__main__':
    unittest.main()

class BoardSelectionProvenanceTests(unittest.TestCase):
    def test_cli_default_rejects_unknown_and_explicit_still_explores(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = root / 'unknown.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            cli = Path(__file__).resolve().parents[1] / 'blackwall'
            base = [sys.executable, str(cli), 'probe-main', '--main-image', str(image)]
            default = subprocess.run(base + ['--preflight'], capture_output=True, text=True)
            self.assertNotEqual(default.returncode, 0)
            self.assertIn('select --board explicitly', default.stderr)
            output = root / 'output'
            run = subprocess.run(base + ['--output', str(output)], capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['observation']['stop_reason'], 'pre-start-failure')
            self.assertIn('select --board explicitly', report['observation']['error'])
            self.assertFalse((output / 'main.bin').exists())
            explicit = subprocess.run(base + ['--board', 'faceclaw38', '--preflight'], capture_output=True, text=True, check=True)
            result = json.loads(explicit.stdout)
            self.assertEqual(result['input']['board_selection'], 'explicit')
            self.assertEqual(result['compatibility'], 'unknown')
