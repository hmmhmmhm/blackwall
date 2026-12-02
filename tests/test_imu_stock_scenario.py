import importlib.util
from importlib.machinery import SourceFileLoader
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_loader('blackwall_imu_cli', SourceFileLoader('blackwall_imu_cli', str(ROOT / 'blackwall')))
blackwall = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blackwall)
sys.path.insert(0, str(ROOT / 'tools'))
import imu_stock_scenario


class ImuStockScenarioTests(unittest.TestCase):
    def test_scenario_is_available_and_uses_fresh_volume(self):
        self.assertIn('imu-stock', blackwall.SCENARIOS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = json.loads((ROOT / 'docs/data/original-boot-stock24-profile.json').read_text())
            profile_file = root / 'profile.json'
            profile_file.write_text(json.dumps(profile))
            output = root / 'fresh-output'
            args = type('Args', (), dict(scenario='imu-stock', capture=None, scenario_file=None,
                boot_image=None, main_image=None, port=8765, output=output, volume='test-stock', serve=False))()
            with patch.object(blackwall, 'extract_volume', return_value=profile_file), \
                    patch.object(blackwall, 'apply_images'), patch.object(blackwall, 'pinned_inputs'), \
                    patch.object(blackwall, 'validate_post_screen_source'), \
                    patch.object(blackwall, 'run_imu_stock_report', return_value=0) as run:
                self.assertEqual(blackwall.report(args), 0)
            run.assert_called_once()
            self.assertTrue(output.is_dir())

    def test_default_output_runs_native_derivation_and_pair_audit_under_temp_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            args = type('Args', (), dict(scenario='imu-stock', capture=None, scenario_file=None,
                boot_image=None, main_image=None, port=8765, output=None, volume='test-stock', serve=False))()

            def extract(volume, workspace):
                profile = workspace/'profile.json'
                profile.write_text('{}')
                return profile

            def stock_derive(profile_file, workspace, capture, scenario):
                self.assertEqual(workspace.parent, root)
                self.assertEqual(workspace.stat().st_mode & 0o777, 0o700)
                capture.mkdir(parents=True)
                (capture/'exports').mkdir()
                profile = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())
                for name, component in profile['components'].items():
                    shutil.copyfile(ROOT/component['path'], capture/name)
                (capture/'manifest.json').write_text(json.dumps(dict(profile=profile, components={})))

            def audit(capture, *outputs):
                mode = json.loads((capture/'imu-stock-profile.json').read_text())['mode']
                before = dict(gate=1, ring=[0,0,0], frame_bytes=32, watermark=10, consumed=0, ready=True, gpio_edges=0)
                after = dict(ticks=100_000_000, consumed=10 if mode == 'input' else 0, gpu_rejections=0, packets=0, gpio_edges=1 if mode == 'input' else 0)
                evidence = dict(before=before, injected=dict(ticks=0), after=after, samples=[{}]*20)
                (capture/'exports/imu-input.json').write_text(json.dumps(evidence))
                return dict(passed=True, execution_passed=True, checks={'original_boot': True}, evidence=evidence)

            with patch.object(blackwall.tempfile, 'gettempdir', return_value=tmp), \
                    patch.object(blackwall, 'extract_volume', side_effect=extract), \
                    patch.object(blackwall, 'pinned_inputs'), patch.object(blackwall, 'validate_post_screen_source'), \
                    patch('run_original_boot_screen.derive', side_effect=stock_derive) as derive, \
                    patch('run_original_boot_screen.run', return_value=True), \
                    patch('imu_stock_scenario.audit', side_effect=audit):
                self.assertEqual(blackwall.report(args), 0)
            self.assertEqual(derive.call_count, 2)
            workspace, = root.glob('blackwall-report-*')
            self.assertTrue((workspace/'run/report/index.html').is_file())
            self.assertTrue((workspace/'run/pair/independent-audit/imu-paired-audit.json').is_file())

    def test_derive_rejects_output_outside_owner_private_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root/'private'
            workspace.mkdir(mode=0o700)
            profile_file = workspace/'profile.json'
            profile_file.touch()
            output = root/'escape'
            with self.assertRaisesRegex(ValueError, 'inside the report workspace'):
                imu_stock_scenario.derive(profile_file, workspace, output, 'input')
            self.assertFalse(output.exists())

    def test_derive_rejects_workspace_open_to_other_users(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)/'shared'
            workspace.mkdir(mode=0o755)
            output = workspace/'capture'
            with self.assertRaisesRegex(ValueError, 'owner-private report workspace'):
                imu_stock_scenario.derive(workspace/'profile.json', workspace, output, 'input')
            self.assertFalse(output.exists())

    def test_pair_rejects_audit_output_inside_capture_or_outside_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root/'private'
            workspace.mkdir(mode=0o700)
            left, right = workspace/'left', workspace/'right'
            for capture in (left, right):
                capture.mkdir()
            link = workspace/'link'
            link.symlink_to(root, target_is_directory=True)
            for output in (left/'audit', link/'audit', workspace):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    imu_stock_scenario.audit_pair(left, right, output, workspace=workspace)
            self.assertFalse((left/'audit').exists())
            self.assertFalse((root/'audit').exists())

    def test_failed_live_gate_does_not_create_report_or_start_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace=Path(tmp)
            with patch('imu_stock_scenario.execute', return_value={'passed': False}) as execute:
                with self.assertRaisesRegex(ValueError, 'first evidence was preserved'):
                    blackwall.run_imu_stock_report(workspace, workspace/'profile.json')
            execute.assert_called_once()
            self.assertFalse((workspace/'run/report').exists())
            self.assertFalse((workspace/'run/pair/control').exists())

    def fixture_capture(self, root, mode='input'):
        capture = root / 'capture'
        exports = capture / 'exports'
        exports.mkdir(parents=True)
        spec = imu_stock_scenario.expected_spec(mode)
        (capture / 'imu-stock-profile.json').write_text(json.dumps(spec))
        profile = json.loads((ROOT/'docs/data/original-boot-stock24-profile.json').read_text())
        profile['provenance']['reference'] = 'repo:docs/data/original-boot-stock24-profile.json'
        assets = {name: dict(spec, path=str(root/spec['path'])) for name, spec in profile['assets'].items()}
        (capture/'manifest.json').write_text(json.dumps(dict(profile=profile, assets=assets)))
        shutil.copyfile(ROOT/'models/stock24/input-delay.cs', capture/'input-delay.cs')
        shutil.copyfile(ROOT/'tools/renode-complete-screen-observer.cs', capture/'screen-observer.cs')
        (capture / 'strict.cs').write_bytes((ROOT/'models/stock24/strict.cs').read_bytes()+b'\n'
            +(ROOT/'tools/renode-touch-input-observer.cs').read_bytes()+b'\n'
            +(ROOT/'tools/renode-imu-int1-gpio.cs').read_bytes())
        board=(ROOT/'models/stock24/board.repl').read_text().replace('    runtimePin27: true\n',
            '    runtimePin27: true\n    runtimePin38: true\n    IRQ38 -> nvic@57\n',1)
        probe=(ROOT/'models/stock24/probe.resc').read_text().replace('quit', 'include @/work/imu-post.py\nquit',1)
        (capture/'board.repl').write_text(board)
        (capture/'probe.resc').write_text(probe)
        (capture/'run.py').write_bytes((ROOT/'tools/renode-original-boot-runtime.py').read_bytes())
        (capture / 'imu-post.py').write_text(imu_stock_scenario.POST)
        pins = dict(pulse_sha256=imu_stock_scenario.PULSE_SHA, observer_sha256=imu_stock_scenario.OBSERVER_SHA,
                    pulse_runtime_sha256=imu_stock_scenario.sha(imu_stock_scenario.PULSE),
                    observer_runtime_sha256=imu_stock_scenario.sha(imu_stock_scenario.OBSERVER),
                    derived_strict_sha256=imu_stock_scenario.sha(capture/'strict.cs'),
                    derived_board_sha256=imu_stock_scenario.sha(capture/'board.repl'),
                    derived_probe_sha256=imu_stock_scenario.sha(capture/'probe.resc'),
                    post_sha256=hashlib.sha256(imu_stock_scenario.POST.encode()).hexdigest(),
                    profile_sha256=hashlib.sha256((capture/'imu-stock-profile.json').read_bytes()).hexdigest())
        (capture / 'imu-source-pins.json').write_text(json.dumps(pins))
        registers = list(range(16))
        cpu = dict(registers=registers, instructions=100, ticks=1000, pc=registers[-1])
        before = dict(cpu, gate=1, ring=[0, 0, 0], ready=True, frame_bytes=32, watermark=10,
            interrupt_enabled=True, pin_config=0x93, int1=0xa1, enqueued=0, packets=0,
            consumed=0, read_bytes=0, transactions=4, threshold_events=0, threshold_clears=0,
            gpio_edges=0, gpio_pending=False, threshold_pending=False, halted=False, frames=3,
            gpu_fault='', gpu_rejections=0, accepted_transitions=0, rejected_transitions=0)
        injected = dict(before)
        accepted = []
        final = dict(before)
        rows = []
        if mode == 'input':
            accepted = [True] * 10
            injected.update(enqueued=10, packets=10)
            final.update(enqueued=10, consumed=10, packets=0, read_bytes=324, transactions=8,
                threshold_events=1, threshold_clears=1, gpio_edges=1, ring=[123, 10, 10], accepted_transitions=2)
            watch = dict(imu_stock_scenario.WATCHES)
            rows = [[tag, watch[tag], 0, 0, 0, 0, 0, 0, 0, 73 if tag == 301 else 0, 1001+i]
                    for i, tag in enumerate([301, 303] + [305, 309] * 10)]
        samples = [dict(final, ticks=1000 + 5_000_000*n, instructions=100+n)
                   for n in range(1, 21)]
        after = samples[-1]
        x = dict(schema=1, mode=mode, ready=True, before=before, injected=injected, after=after,
            accepted=accepted, samples=samples, rows=rows, overflow=False,
            cfsr=0, hfsr=0, memory_violations=0, system_control_violations=0,
            hardware_accessed=False, guest_writes=False,
            guards=[dict(name=name, accesses=0) for name in imu_stock_scenario.GUARDS])
        (exports/'boot-reset.json').write_text(json.dumps(dict(cpu, virtual_ticks=cpu['ticks'])))
        (exports/'screen.json').write_text(json.dumps(dict(captures=before['frames'])))
        (exports/'wire-activation.json').write_text('{}')
        for filename, state in (('main-state-sram', before), ('imu-before-sram', before),
                                ('imu-after-enqueue-sram', injected), ('imu-after-sensor-sram', after)):
            ram = bytearray(0x380000)
            struct.pack_into('<III', ram, 0x66640, *state['ring'])
            struct.pack_into('<I', ram, 0x774f4, state['gate'])
            (exports/f'{filename}.bin').write_bytes(ram)
        self.write_sensor_record(capture, x)
        return capture, x

    def write_sensor_record(self, capture, data):
        (capture/'exports/imu-input.json').write_text(json.dumps(data))
        (capture/'renode.log').write_text('BLACKWALL_IMU_INPUT ' + json.dumps(data) + '\n')

    def audit_fixture(self, capture, *outputs):
        with patch('run_original_boot_screen.audit', return_value={'passed': True, 'execution_passed': True}), \
                patch('run_original_boot_screen.checked_asset'):
            return imu_stock_scenario.audit(capture, *outputs)

    def test_audit_accepts_valid_sensor_path_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, _ = self.fixture_capture(Path(tmp))
            result = self.audit_fixture(capture)
            self.assertTrue(result['execution_passed'])
            self.assertTrue(result['passed'], result)

    def test_audit_rejects_missing_slice_state_and_truncated_equal_sram(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, data = self.fixture_capture(Path(tmp))
            data['samples'][1]['ticks'] += 1
            self.write_sensor_record(capture, data)
            result = self.audit_fixture(capture)
            self.assertFalse(result['checks']['identical_observation_window'])
            self.assertFalse(result['passed'])
        with tempfile.TemporaryDirectory() as tmp:
            capture, _ = self.fixture_capture(Path(tmp))
            for path in ('main-state-sram', 'imu-before-sram', 'imu-after-enqueue-sram'):
                (capture/f'exports/{path}.bin').write_bytes(b'same-sram')
            result = self.audit_fixture(capture)
            self.assertFalse(result['checks']['raw_sram_witnesses'])
            self.assertFalse(result['passed'])

    def test_audit_rejects_unlinked_boot_and_changed_final_ring(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, _ = self.fixture_capture(Path(tmp))
            native = capture/'exports/boot-reset.json'
            data = json.loads(native.read_text())
            data['virtual_ticks'] += 1
            native.write_text(json.dumps(data))
            post = capture/'exports/imu-after-sensor-sram.bin'
            ram = bytearray(post.read_bytes())
            struct.pack_into('<I', ram, 0x66644, 9)
            post.write_bytes(ram)
            checks = self.audit_fixture(capture)['checks']
            self.assertFalse(checks['continuous_boot_boundary'])
            self.assertFalse(checks['raw_sram_witnesses'])

    def test_audit_rejects_same_but_noncanonical_initial_asset_and_auxiliary_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, _ = self.fixture_capture(Path(tmp))
            manifest_path = capture/'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['assets']['itcm']['sha256'] = '0' * 64
            manifest['profile']['assets']['itcm']['sha256'] = '0' * 64
            manifest_path.write_text(json.dumps(manifest))
            (capture/'input-delay.cs').write_text('different timer code')
            checks = self.audit_fixture(capture)['checks']
            self.assertFalse(checks['canonical_stock_assets'])
            self.assertFalse(checks['approved_source_derivation'])

    def test_audit_rejects_out_of_order_row_and_missing_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, data = self.fixture_capture(Path(tmp))
            data['rows'][2], data['rows'][3] = data['rows'][3], data['rows'][2]
            data['guards'].pop()
            self.write_sensor_record(capture, data)
            checks = self.audit_fixture(capture)['checks']
            self.assertFalse(checks['guest_trace_contract'])
            self.assertFalse(checks['no_guest_faults'])

    def test_deterministic_initial_boot_is_limited_to_derived_runtime(self):
        stock = (ROOT/'tools/renode-original-boot-runtime.py').read_text()
        runtime = imu_stock_scenario.derive_boot_runtime(stock)
        self.assertIn('RunFor(TimeInterval.FromMicroseconds(20087500))', runtime)
        self.assertIn("if len(requests)!=2:raise Exception('expected two original touch requests')", runtime)
        self.assertIn('time.sleep(0.01)', stock)
        self.assertNotIn('time.sleep(0.01)', runtime)

    def test_audit_output_does_not_overwrite_capture_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capture, _ = self.fixture_capture(root)
            prior = capture / 'imu-audit.json'
            prior.write_text('preserved')
            output = root / 'separate'
            output.mkdir()
            self.audit_fixture(capture, output/'boot-audit', output/'imu-audit.json')
            self.assertEqual(prior.read_text(), 'preserved')
            self.assertTrue((output/'imu-audit.json').is_file())

    def test_cli_serve_uses_only_the_report_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root/'new-output'
            profile_file = output/'profile.json'
            args = type('Args', (), dict(scenario='imu-stock', capture=None, scenario_file=None,
                boot_image=None, main_image=None, port=9876, output=output, volume='test-stock', serve=True))()
            def extract(*unused):
                profile_file.write_text('{}')
                return profile_file
            def run(*unused):
                report = output/'run/report'
                report.mkdir(parents=True)
                (report/'index.html').write_text('report')
                return 0
            with patch.object(blackwall, 'extract_volume', side_effect=extract), \
                    patch.object(blackwall, 'pinned_inputs'), patch.object(blackwall, 'validate_post_screen_source'), \
                    patch.object(blackwall, 'run_imu_stock_report', side_effect=run), \
                    patch.object(blackwall.http.server, 'ThreadingHTTPServer') as server:
                self.assertEqual(blackwall.report(args), 0)
            server.assert_called_once()
            address, handler = server.call_args.args
            self.assertEqual(address, ('127.0.0.1', 9876))
            with patch.object(blackwall.http.server.SimpleHTTPRequestHandler, '__init__', return_value=None) as init:
                handler()
            self.assertEqual(init.call_args.kwargs['directory'], str((output/'run/report').resolve()))

    def test_audit_rejects_nonready_gate_before_injection(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, data = self.fixture_capture(Path(tmp))
            data['before']['gate'] = 0
            (capture/'exports/imu-input.json').write_text(json.dumps(data))
            (capture/'renode.log').write_text('BLACKWALL_IMU_INPUT ' + json.dumps(data) + '\n')
            result = self.audit_fixture(capture)
            self.assertFalse(result['checks']['natural_ready_before_input'])
            self.assertFalse(result['passed'])

    def test_audit_rejects_incorrect_packet_count_and_capture_log_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            capture, data = self.fixture_capture(Path(tmp))
            data['accepted'][-1] = False
            (capture/'exports/imu-input.json').write_text(json.dumps(data))
            (capture/'renode.log').write_text('BLACKWALL_IMU_INPUT ' + json.dumps(data) + '\n')
            result = self.audit_fixture(capture)
            self.assertFalse(result['checks']['input_enqueue'])
            self.assertFalse(result['passed'])
        with tempfile.TemporaryDirectory() as tmp:
            capture, data = self.fixture_capture(Path(tmp))
            data['rows'] = []
            (capture/'exports/imu-input.json').write_text(json.dumps(data))
            result = self.audit_fixture(capture)
            self.assertFalse(result['checks']['native_record_matches'])
            self.assertFalse(result['passed'])


if __name__ == '__main__':
    unittest.main()
