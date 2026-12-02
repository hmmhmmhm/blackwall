"""Experimental boot fixtures must identify reviewed and unreviewed inputs."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generic_main_probe import run
from generic_probe_workbench import build_model
from boot_anchor_audit import REFERENCE_SHA


class BootFixtureReportingTests(unittest.TestCase):
    def test_preflight_marks_unknown_boot_without_claiming_compatibility(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            main = base/'main.bin'
            boot = base/'boot.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            boot.write_bytes(struct.pack('<IIH', 0x20001000, 0x410009, 0xbf00))
            info = run(main, None, board='shared-experimental', boot_image=boot, preflight=True)['input']
            self.assertEqual(info['boot_fixture']['image_review'], 'unreviewed-image')
            self.assertIsNone(info['boot_fixture']['marker_consumer_pc'])
            self.assertEqual(info['boot_fixture']['compatibility'], 'unknown')
            self.assertEqual(build_model(info, {})['identity']['boot_fixture']['image_review'], 'unreviewed-image')

    def test_exact_stock_hash_is_identity_only_not_compatibility(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            main = base/'main.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            fake = {'sha256': REFERENCE_SHA, 'reset': 0x410009, 'stack': 0x20001000, 'load_address': 0x410000}
            with patch('generic_main_probe.inspect_boot', return_value=fake):
                info = run(main, None, board='shared-experimental', boot_image=base/'dummy.bin', preflight=True)['input']
            self.assertEqual(info['boot_fixture']['image_review'], 'exact-reviewed-image')
            self.assertEqual(info['boot_fixture']['compatibility'], 'unknown')

    def test_shared_board_selects_relocated_marker_only_for_exact_stock23_boot(self):
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main = root/'main.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            boot = root/'boot.bin'
            boot.write_bytes(struct.pack('<IIH', 0x20001000, 0x410009, 0xbf00))
            fake = {'sha256': '22a2b98e606b4d296e957a3a8b600a2158497638d79485c817c2025536329ba7',
                    'reset': 0x410009, 'stack': 0x20001000, 'load_address': 0x410000}
            with patch('generic_main_probe.inspect_boot', return_value=fake):
                info = run(main, None, board='shared-experimental', boot_image=boot, preflight=True)['input']
            self.assertEqual(info['boot_fixture']['marker_consumer_pc'], '0x42e572')
            self.assertEqual(info['boot_fixture']['image_review'], 'exact-reviewed-image')
            self.assertEqual(info['boot_fixture']['compatibility'], 'unknown')
            with patch('generic_main_probe.inspect_boot', return_value=dict(fake, sha256='0'*64)):
                unknown = run(main, None, board='shared-experimental', boot_image=boot, preflight=True)['input']
            self.assertIsNone(unknown['boot_fixture']['marker_consumer_pc'])
            self.assertEqual(unknown['boot_fixture']['image_review'], 'unreviewed-image')
            self.assertNotEqual(info['model_sha256']['board.repl'], unknown['model_sha256']['board.repl'])

    def test_nonshared_board_does_not_claim_stock23_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main = root/'main.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            fake = {'sha256': '22a2b98e606b4d296e957a3a8b600a2158497638d79485c817c2025536329ba7',
                    'reset': 0x410009, 'stack': 0x20001000, 'load_address': 0x410000}
            with patch('generic_main_probe.inspect_boot', return_value=fake):
                info = run(main, None, board='faceclaw38', boot_image=root/'dummy.bin', preflight=True)['input']
            self.assertIsNone(info['boot_fixture']['marker_consumer_pc'])
            self.assertEqual(info['boot_fixture']['image_review'], 'unreviewed-image')

    def test_stock23024_marker_requires_exact_boot_on_shared_board(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main, boot = root/'main.bin', root/'boot.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            exact = '52ed1c4d043f278f9011d2f2e6555b668ef2ff1e312695f5c28fa7986523b75b'
            info = {'sha256': exact, 'reset': 0x432c9f, 'stack': 0x2007fb00, 'load_address': 0x410000}
            for board, identity, selected in (
                ('shared-experimental', exact, True),
                ('shared-experimental', exact[:-2] + '00', False),
                ('stock24', exact, False),
                ('stock23', exact, False),
                ('faceclaw38', exact, False),
            ):
                with self.subTest(board=board, identity=identity):
                    with patch('generic_main_probe.inspect_boot', return_value=dict(info, sha256=identity)):
                        result = run(main, None, board=board, boot_image=boot, preflight=True)['input']
                    fixture = result['boot_fixture']
                    self.assertEqual(fixture['marker_consumer_pc'], '0x42e56e' if selected else None)
                    self.assertEqual(fixture['marker_state'], 'enabled-reviewed' if selected else 'disabled-unreviewed')
                    self.assertEqual(fixture['compatibility'], 'unknown')
                    if selected:
                        self.assertEqual(result['model_sha256']['board.repl'],
                                         '87e4219828fd88c4b3a375effaff48e2af1ff607f1f78bb5585139664b592555')

    def test_unknown_boot_disables_marker_on_each_board(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main, boot = root/'main.bin', root/'boot.bin'
            main.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            boot.write_bytes(struct.pack('<IIH', 0x20001000, 0x410009, 0xbf00))
            for board in ('stock24', 'stock23', 'faceclaw38', 'shared-experimental'):
                with self.subTest(board=board):
                    info = run(main, None, board=board, boot_image=boot, preflight=True)['input']
                    self.assertIsNone(info['boot_fixture']['marker_consumer_pc'])
                    self.assertEqual(info['boot_fixture']['marker_state'], 'disabled-unreviewed')
