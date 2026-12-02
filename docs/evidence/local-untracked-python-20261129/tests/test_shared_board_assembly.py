"""The experimental board must reproduce its reviewed model without changing the base."""
import hashlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from shared_board import assemble


class SharedBoardAssemblyTests(unittest.TestCase):
    def test_mspi1_transfer_tracks_only_its_own_clock_fields(self):
        strict, _ = assemble((ROOT / 'models/stock24/strict.cs').read_bytes(),
                             (ROOT / 'models/stock24/board.repl').read_bytes())
        source = strict.decode('utf-8')
        start = source.index('class BlackwallMspi1ClockStorage')
        end = source.index('\nnamespace Antmicro.', start)
        clock = source[start:end]
        start = source.index('class BlackwallMspi1PioReset')
        end = source.index('\nnamespace Antmicro.', start)
        pio = source[start:end]
        self.assertIn('((Value^value)&0x3e0u)!=0', clock)
        self.assertIn('Mspi1ChangeEpoch++', clock)
        self.assertIn('clockEpoch=clock.Mspi1ChangeEpoch', pio)
        self.assertIn('clock.Mspi1ChangeEpoch!=clockEpoch', pio)
        self.assertIn('ChangeEpoch++', clock)

    def test_reconstructs_both_exact_reviewed_components(self):
        strict = (ROOT / 'models/stock24/strict.cs').read_bytes()
        board = (ROOT / 'models/stock24/board.repl').read_bytes()
        result = assemble(strict, board)
        self.assertEqual(hashlib.sha256(result[0]).hexdigest(), 'cf23a0ce5da9931fc341410bf92395d1d71a0abfbd876fdbbd470a091ee19d8f')
        self.assertEqual(hashlib.sha256(result[1]).hexdigest(), '2340b699e8d5ce6ed3f9462ea22f4ad03326648dd3d5d74e91deffc2a979d475')

    def test_changed_base_is_rejected(self):
        strict = (ROOT / 'models/stock24/strict.cs').read_bytes()
        board = (ROOT / 'models/stock24/board.repl').read_bytes()
        for a, b in ((strict + b' ', board), (strict, board + b' ')):
            with self.subTest(component='strict' if a != strict else 'board'):
                with self.assertRaises(ValueError):
                    assemble(a, b)

class SharedBoardPreflightTests(unittest.TestCase):
    def test_explicit_board_reconstructs_experimental_fixture(self):
        import struct
        import tempfile
        from generic_main_probe import run
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'main.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            info = run(image, None, board='shared-experimental', preflight=True)['input']
            self.assertEqual(info['board'], 'shared-experimental')
            self.assertEqual(info['model_sha256']['strict.cs'], 'cf23a0ce5da9931fc341410bf92395d1d71a0abfbd876fdbbd470a091ee19d8f')
            self.assertEqual(info['model_sha256']['board.repl'], '2340b699e8d5ce6ed3f9462ea22f4ad03326648dd3d5d74e91deffc2a979d475')

    def test_incompatible_board_modifiers_fail_before_execution(self):
        import struct
        import tempfile
        from generic_main_probe import run
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'main.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            for options in ({'shared_iom': True}, {'controller_profile': 'startup-version'}, {'rtc_profile': 'independent-weekday'}):
                with self.subTest(options=options):
                    with self.assertRaises(ValueError):
                        run(image, None, board='shared-experimental', preflight=True, **options)

    def test_changed_delta_is_rejected(self):
        import tempfile
        from unittest.mock import patch
        import shared_board
        strict = (ROOT / 'models/stock24/strict.cs').read_bytes()
        board = (ROOT / 'models/stock24/board.repl').read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            delta = Path(directory) / 'delta.json'
            delta.write_bytes(shared_board.DELTA.read_bytes() + b' ')
            with patch.object(shared_board, 'DELTA', delta):
                with self.assertRaises(ValueError):
                    shared_board.assemble(strict, board)
