"""Test the v2 initial stop without changing v1 fixtures."""

import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import probe_post_screen_touch as post
import run_original_boot_screen as boot


class StockBootTiming(unittest.TestCase):
    def timing_block(self, stop):
        source = (boot.ROOT / boot.canonical_profile(boot.V2_ID)['components']['run.py']['path']).read_text()
        initial = source[source.index('start=int(m.ElapsedVirtualTime'):source.index("if reason=='first-frame':")]
        machine = SimpleNamespace(IsPaused=False, IsAborted=False,
                                  ElapsedVirtualTime=SimpleNamespace(TimeElapsed=SimpleNamespace(Ticks=0)))
        cpu = SimpleNamespace(IsHalted=False)
        gpu = SimpleNamespace(CompleteScreenCaptures=0, CompleteScreenHasDetail=False)
        elapsed = SimpleNamespace(TotalSeconds=0)
        timer = SimpleNamespace(Fired=False, cancelled=False)
        timer.Cancel = lambda: setattr(timer, 'cancelled', True)
        machine.Pause = lambda: setattr(machine, 'IsPaused', True)

        def sleep(_interval):
            stop(machine, cpu, gpu, elapsed, timer)

        scope = dict(m=machine, cpu=cpu, gpu=gpu, time=SimpleNamespace(sleep=sleep),
                     Stopwatch=SimpleNamespace(StartNew=lambda: SimpleNamespace(Elapsed=elapsed)),
                     BlackwallCandidateInitialStop=lambda _machine, _us: timer,
                     bus=SimpleNamespace(ReadDoubleWord=lambda _address: 0),
                     EmulationManager=SimpleNamespace(Instance=SimpleNamespace(
                         CurrentEmulation=SimpleNamespace(StartAll=lambda: None))))
        exec(initial, scope)
        self.assertTrue(timer.cancelled)
        self.assertTrue(machine.IsPaused)
        return scope['initial_observation']

    def test_v2_keeps_original_boot_setup_and_wire_continuation(self):
        legacy, timed = ((boot.ROOT / boot.canonical_profile(version)['components']['run.py']['path']).read_text()
                         for version in (boot.V1_ID, boot.V2_ID))
        init_anchor = 'start=int(m.ElapsedVirtualTime'
        wire_anchor = ' baseline=int(uart.DmaTx.Transfers.Count)'
        self.assertTrue(timed.startswith(legacy[:legacy.index(init_anchor)]))
        self.assertEqual(legacy[legacy.index(wire_anchor):], timed[timed.index(wire_anchor):])

    def test_timer_owns_deadline_when_the_host_poll_returns_late(self):
        def stop(machine, cpu, gpu, elapsed, timer):
            machine.ElapsedVirtualTime.TimeElapsed.Ticks = 20_087_500_000
            machine.Pause()
            timer.Fired = True
            elapsed.TotalSeconds = 2

        record = self.timing_block(stop)
        wire = dict(touch=dict(before=dict(ticks=record['stop_ticks'])))
        self.assertTrue(boot.valid_initial_observation(record, wire, 20_087_500, 'normal'))
        self.assertFalse(boot.valid_initial_observation(dict(record, stop_ticks=20_253_203_500),
                                                        wire, 20_087_500, 'normal'))
        self.assertFalse(boot.valid_initial_observation(dict(record, timer_fired=False),
                                                        wire, 20_087_500, 'normal'))
        self.assertFalse(boot.valid_initial_observation(record, {}, 20_087_500, 'normal'))

    def test_early_frame_stops_and_invalid_boundaries_cannot_qualify(self):
        def frame(machine, cpu, gpu, elapsed, timer):
            machine.ElapsedVirtualTime.TimeElapsed.Ticks = 10
            gpu.CompleteScreenCaptures = 1
            gpu.CompleteScreenHasDetail = True

        record = self.timing_block(frame)
        self.assertEqual('first-frame', record['reason'])
        wire = dict(touch=dict(before=dict(ticks=10)))
        self.assertFalse(boot.valid_initial_observation(record, wire, 20_087_500, 'normal'))
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            pixels = bytes([0, 1]) * (576 * 288 // 2)
            (folder / 'initial-frame.bin').write_bytes(pixels)
            (folder / 'initial-frame-sram.bin').write_bytes(pixels)
            state = dict(ticks=10, instructions=1, registers=[0]*16, vtor=0x438000)
            record['early_frame'] = dict(address=0x20000000,width=576,height=288,before=state,after=dict(state))
            wire['touch']['before'] = dict(state)
            self.assertTrue(boot.valid_initial_observation(record, wire, 20_087_500, 'normal', folder))
            record['early_frame']['after']['instructions'] += 1
            self.assertFalse(boot.valid_initial_observation(record, wire, 20_087_500, 'normal', folder))
            record['early_frame']['after']['instructions'] -= 1
            (folder / 'initial-frame-sram.bin').write_bytes(bytes(len(pixels)))
            self.assertFalse(boot.valid_initial_observation(record, wire, 20_087_500, 'normal', folder))

        def host_timeout(machine, cpu, gpu, elapsed, timer):
            elapsed.TotalSeconds = 300

        def guard(machine, cpu, gpu, elapsed, timer):
            machine.IsAborted = True
            machine.Pause()

        def late_frame(machine, cpu, gpu, elapsed, timer):
            frame(machine, cpu, gpu, elapsed, timer)
            elapsed.TotalSeconds = 300

        def paused_frame(machine, cpu, gpu, elapsed, timer):
            frame(machine, cpu, gpu, elapsed, timer)
            machine.Pause()

        def frame_with_guard(machine, cpu, gpu, elapsed, timer):
            frame(machine, cpu, gpu, elapsed, timer)
            guard(machine, cpu, gpu, elapsed, timer)

        for stop, reason in ((host_timeout, 'host-limit'), (guard, 'machine-paused'),
                             (late_frame, 'host-limit'), (paused_frame, 'machine-paused'),
                             (frame_with_guard, 'machine-paused')):
            with self.subTest(reason=reason):
                record = self.timing_block(stop)
                self.assertEqual(reason, record['reason'])
                self.assertFalse(boot.valid_initial_observation(record,
                    dict(touch=dict(before=dict(ticks=record['stop_ticks']))), 20_087_500, 'normal'))

    def test_runtime_blocks_wire_for_invalid_stop_or_strict_fault(self):
        source = (boot.ROOT / boot.canonical_profile(boot.V2_ID)['components']['run.py']['path']).read_text()
        block = source[source.index(' valid_virtual='):source.index(' baseline=int(uart.DmaTx')]
        import textwrap
        gate = textwrap.dedent(block)
        clean = dict(reason='virtual-limit', start=0, stop=20_087_500_000,
                     m=SimpleNamespace(IsPaused=True, IsAborted=False), cpu=SimpleNamespace(IsHalted=False),
                     initial_observation=dict(cfsr=0,hfsr=0), clean=lambda: True,
                     g=SimpleNamespace(Rtc=SimpleNamespace(AccessCount=0),
                                       UartPowers=[SimpleNamespace(Phase='on')],
                                       GpioConfig=SimpleNamespace(Values={0x4001006c: 0x53})))
        exec(gate, dict(clean))
        state = dict(registers=[0]*16,instructions=1,ticks=100,vtor=0x438000)
        early = dict(clean, reason='first-frame', stop=100,
                     initial_observation=dict(cfsr=0,hfsr=0,early_frame={'before':state}),
                     cpu=SimpleNamespace(IsHalted=False, VectorTableOffset=0x438000), witness=lambda:state)
        exec(gate, early)
        with self.assertRaisesRegex(Exception, 'state changed'):
            exec(gate, dict(early, witness=lambda:dict(state,instructions=2)))
        with self.assertRaisesRegex(Exception, 'readiness'):
            exec(gate, dict(early, clean=lambda:False))
        for bad in (dict(reason='host-limit'), dict(reason='machine-paused'), dict(stop=20_253_203_500),
                    dict(initial_observation=dict(cfsr=1,hfsr=0)), dict(clean=lambda: False)):
            with self.subTest(bad=bad), self.assertRaises(Exception):
                exec(gate, dict(clean, **bad))

    def test_only_canonical_volume_is_promoted_in_extracted_workspace(self):
        profile = boot.canonical_profile(boot.V1_ID)
        profile['assets']['main']['path'] = 'different-directory/main.bin'
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            old = workspace / 'profile.json'
            old.write_text(json.dumps(profile))
            original = old.read_bytes()
            new = boot.effective_stock_profile(profile, workspace)
            effective = json.loads(new.read_text())
            self.assertEqual(boot.V2_ID, effective['profile_id'])
            self.assertEqual(profile['assets'], effective['assets'])
            self.assertNotEqual(old, new)
            self.assertEqual(original, old.read_bytes())
            profile['components']['run.py']['sha256'] = '0' * 64
            self.assertIsNone(boot.effective_stock_profile(profile, workspace))

    def test_direct_unknown_marker_stays_v1_and_normal_selects_v2(self):
        for scenario, expected in (('normal', boot.TIMED_PROFILE), ('unknown-boot-marker', boot.PROFILE)):
            argv = ['runner', '--private-root', '/tmp/private', '--output', '/tmp/private/new',
                    '--derive-only', '--scenario', scenario]
            with self.subTest(scenario=scenario), patch.object(sys, 'argv', argv), patch.object(boot, 'derive') as derive:
                self.assertEqual(0, boot.main())
                self.assertEqual(expected, derive.call_args.args[0])

    def test_public_cli_promotes_only_fresh_canonical_normal(self):
        spec = importlib.util.spec_from_loader('timed_blackwall_cli',
            SourceFileLoader('timed_blackwall_cli', str(boot.ROOT / 'blackwall')))
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)

        cases = (
            ('normal', False, False, boot.V2_ID),
            ('normal', False, True, boot.V1_ID),
            ('unknown-boot-marker', False, False, boot.V1_ID),
            (None, True, False, boot.V1_ID),
        )
        for scenario, custom, noncanonical, expected in cases:
            with self.subTest(scenario=scenario, custom=custom, noncanonical=noncanonical), TemporaryDirectory() as directory:
                root = Path(directory)
                profile = boot.canonical_profile(boot.V1_ID)
                if noncanonical:
                    profile['scope_notes'].append('explicit private observation')

                def extract(_name, output):
                    file = output / 'profile.json'
                    file.write_text(json.dumps(profile))
                    return file

                with patch.object(cli, 'extract_volume', side_effect=extract), patch.object(cli, 'pinned_inputs'), \
                        patch.object(cli.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as process:
                    args = SimpleNamespace(scenario=scenario, capture=None, scenario_file=root/'custom.json' if custom else None,
                        boot_image=None, main_image=None, port=8765, output=root/'report', volume='fake', serve=False)
                    self.assertEqual(0, cli.report(args))
                command = process.call_args.args[0]
                routed = Path(command[command.index('--profile') + 1])
                self.assertEqual(expected, json.loads(routed.read_text())['profile_id'])
                self.assertEqual(profile, json.loads((root/'report/profile.json').read_text()))

    def test_retained_capture_bypasses_volume_and_timed_profile(self):
        spec = importlib.util.spec_from_loader('timed_blackwall_cli',
            SourceFileLoader('timed_blackwall_cli', str(boot.ROOT / 'blackwall')))
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            capture = root / 'retained-capture'
            capture.mkdir()
            output = root / 'new-report'
            args = SimpleNamespace(scenario=None, capture=capture, scenario_file=None,
                boot_image=None, main_image=None, port=8765, output=output, volume='unused', serve=False)
            with (patch.object(cli, 'extract_volume') as extract,
                  patch.object(cli, 'pinned_inputs') as pins,
                  patch.object(boot, 'effective_stock_profile') as promote,
                  patch.object(cli.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as report):
                self.assertEqual(cli.report(args), 0)
            extract.assert_not_called()
            pins.assert_not_called()
            promote.assert_not_called()
            report.assert_called_once_with([
                sys.executable, '-B', str(boot.ROOT / 'tools/blackwall_report.py'),
                '--workspace', str(output), '--output', str(output / 'run'), '--capture', str(capture),
            ], cwd=boot.ROOT)

    @unittest.skipUnless(os.environ.get('BLACKWALL_TIMED_STOCK_CAPTURE'), 'private timed capture needed')
    def test_timed_audit_rejects_native_stop_log_tampering(self):
        capture = Path(os.environ['BLACKWALL_TIMED_STOCK_CAPTURE']).resolve()
        read = Path.read_text

        def tampered(path, *args, **kwargs):
            text = read(path, *args, **kwargs)
            if path == capture/'renode.log':
                return text.replace(boot.INITIAL_STOP_TAG, 'INVALID_INITIAL_STOP ')
            return text

        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertTrue(boot.audit(capture, root/'untouched')['passed'])
            with patch.object(Path, 'read_text', tampered):
                self.assertFalse(boot.audit(capture, root/'tampered')['passed'])

    def test_mixed_post_screen_pair_is_rejected_before_auditing_captures(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for lane, version in (('control', boot.V1_ID), ('touch', boot.V2_ID)):
                (root / lane).mkdir()
                (root / lane / 'manifest.json').write_text(json.dumps({'profile': {'profile_id': version}}))
            with self.assertRaisesRegex(ValueError, 'same stock profile version'):
                post.audit_pair(root)


if __name__ == '__main__':
    unittest.main()
