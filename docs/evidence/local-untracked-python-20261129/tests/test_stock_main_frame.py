import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import stock_main_frame as stock


class StockFrameTests(unittest.TestCase):
    def fixture(self):
        frame = bytes([1]) + bytes(576 * 288 - 1)
        touch = {'cfsr': 0, 'hfsr': 0, 'memory_violations': 0, 'guards': [{'accesses': 0}]}
        screen = {'width': 576, 'height': 288, 'has_detail': True, 'captures': 1, 'nonzero_pixels': 1}
        observation = {'points': [{'label': 'main-reset', 'address': 0x5fbe3e, 'hits': 1, 'first_sequence': 1,
                                   'context': {'pc': 0x5fbe3e, 'sp': 0x2007fb00, 'vtor': 0x438000}}]}
        return frame, b'prefix' + frame, screen, touch, observation

    def test_capture_checks_entry_faults_and_sram(self):
        frame, ram, screen, touch, obs = self.fixture()
        result = stock.validate_capture(frame, ram, screen, touch, obs)
        self.assertEqual(result['guest_sram_offset'], 6)
        self.assertEqual(result['frame_sha256'], hashlib.sha256(frame).hexdigest())

    def test_missing_entry_frame_or_fault_is_rejected(self):
        frame, ram, screen, touch, obs = self.fixture()
        for args in ((frame, b'wrong', screen, touch, obs),
                     (frame, ram, screen, dict(touch, cfsr=1), obs),
                     (frame, ram, screen, touch, {'points': []}),
                     (frame, ram, dict(screen, has_detail=False), touch, obs)):
            with self.subTest(args=args[2:]), self.assertRaises(ValueError):
                stock.validate_capture(*args)

    def test_reset_context_must_match_firmware_vectors(self):
        frame, ram, screen, touch, obs = self.fixture()
        for key, value in (('pc', 0x5fbe40), ('sp', 0x2007fb08), ('vtor', 0x410000)):
            changed = {'points': [dict(obs['points'][0], context=dict(obs['points'][0]['context'], **{key: value}))]}
            with self.subTest(key=key), self.assertRaises(ValueError):
                stock.validate_capture(frame, ram, screen, touch, changed)

    def test_runtime_observer_records_context_without_guest_writes(self):
        source = (Path(__file__).resolve().parents[1] / 'models/stock24-main/run.py').read_bytes()
        changed = stock.with_reset_context(source)
        self.assertIn(b"observer.CaptureCpuContext('main-reset')", changed)
        self.assertIn(b'context=(dict(pc=int(p.Context.PC)', changed)
        with self.assertRaises(ValueError):
            stock.with_reset_context(source + source)

    def test_trace_preserves_only_recorded_times_and_untimed_packets(self):
        touch = {'ticks': 5000, 'before': {'ticks': 1000}, 'injected': {'accepted': True},
                 'rows': [[56, 0x100, 0, 0, 0, 0, 0, 0, 0, 0, 2000]],
                 'uart_dma': {'transfers': [{'data': 'ab'}]}, 'display_reply': {'bytes': [1, 2]}}
        timed, packets = stock.capture_trace(touch)
        self.assertEqual([event['time_us'] for event in timed], [1, 2])
        self.assertEqual(len(packets), 2)
        self.assertTrue(all('time unavailable' in item for item in packets))
        touch['rows'][0][-1] = 6000
        with self.assertRaises(ValueError):
            stock.capture_trace(touch)

    def test_runtime_failure_writes_failure_dashboard_and_remains_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            main = root / 'main.bin'
            main.write_bytes(struct.pack('<II', 0x20001000, stock.RESET + 1))
            output = root / 'run'
            with patch.object(stock, 'STOCK_SIZE', 8), patch.object(stock, 'STOCK_SHA', hashlib.sha256(main.read_bytes()).hexdigest()), \
                 patch.object(stock, 'execute', side_effect=RuntimeError('runner failed')):
                with self.assertRaisesRegex(RuntimeError, 'runner failed'):
                    stock.run(main, output)
            self.assertTrue((output / 'dashboard/index.html').is_file())
            text = (output / 'dashboard/report-data.js').read_text()
            report = json.loads(text.split('=', 1)[1].strip().removesuffix(';'))
            self.assertFalse(report['passed'])
            self.assertFalse(report['screen'])
            self.assertIn('runner', report['failure'].lower())
            self.assertIn('runner failed', report['failure'])

    def test_missing_capture_writes_diagnostic_dashboard(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            main = root / 'main.bin'
            main.write_bytes(struct.pack('<II', 0x20001000, stock.RESET + 1))
            output = root / 'run'
            def incomplete(command, directory, name, **kwargs):
                (directory / 'renode.log').write_text('BLACKWALL_OBSERVATION {"points": []}\n')
            with patch.object(stock, 'STOCK_SIZE', 8), patch.object(stock, 'STOCK_SHA', hashlib.sha256(main.read_bytes()).hexdigest()), \
                 patch.object(stock, 'execute', side_effect=incomplete):
                with self.assertRaises(RuntimeError):
                    stock.run(main, output)
            self.assertTrue((output / 'dashboard/index.html').is_file())
            self.assertIn('capture', (output / 'dashboard/report-data.js').read_text().lower())

    def test_failure_dashboard_preserves_observed_guest_fault_and_reset(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            (output / 'exports').mkdir()
            (output / 'exports/touch.json').write_text(json.dumps({'cfsr': 1, 'hfsr': 0}))
            (output / 'renode.log').write_text('BLACKWALL_OBSERVATION ' + json.dumps({'points': [
                {'label': 'main-reset', 'address': stock.RESET, 'hits': 1, 'first_sequence': 1}]}) + '\n')
            with self.assertRaises(RuntimeError):
                stock.fail_with_dashboard(output, ValueError('incomplete frame'), 'capture-validation')
            report = json.loads((output / 'dashboard/report-data.js').read_text().split('=', 1)[1].strip().removesuffix(';'))
            self.assertIn('cpu-fault', report['failure'])
            self.assertEqual(report['points'][0]['name'], 'main-reset')
            self.assertFalse(report['passed'])


if __name__ == '__main__':
    unittest.main()

class StockMainBoardDerivationTests(unittest.TestCase):
    def test_derived_board_matches_reviewed_model_and_rejects_mutation(self):
        root = Path(__file__).resolve().parents[1]
        base = (root / 'models/stock24/board.repl').read_bytes()
        self.assertEqual(hashlib.sha256(stock.derive_main_board(base)).hexdigest(),
                         '942bb063e5c8f992e1fc8e08f839a5288b730cb99fc7e99424df1cf882766ad8')
        mutated = bytearray(base)
        mutated[0] ^= 1
        with self.assertRaisesRegex(ValueError, 'base model hash'):
            stock.derive_main_board(bytes(mutated))
