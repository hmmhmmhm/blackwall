"""Static shared-board signatures are diagnostics, never compatibility verdicts."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from shared_board_preflight import assess, marker_setter_matches, marker_setter_patterns


class SharedBoardPreflightTests(unittest.TestCase):
    def test_marker_setter_masks_reject_significant_changes_and_allow_wildcards(self):
        pattern, mask = marker_setter_patterns()[0]
        original = bytearray(4) + bytearray(pattern) + bytearray(4)
        result = marker_setter_matches(bytes(original), [(pattern, mask)])['patterns'][0]
        self.assertEqual(result['aligned_count'], 1)
        wildcard = mask.index(0)
        changed = bytearray(original)
        changed[4 + wildcard] ^= 1
        self.assertEqual(marker_setter_matches(bytes(changed), [(pattern, mask)])['patterns'][0]['aligned_count'], 1)
        significant = mask.index(255)
        changed[4 + significant] ^= 1
        self.assertEqual(marker_setter_matches(bytes(changed), [(pattern, mask)])['patterns'][0]['aligned_count'], 0)
        self.assertEqual(marker_setter_matches(b'\x00' + pattern, [(pattern, mask)])['patterns'][0]['aligned_count'], 0)

    def test_duplicate_setter_window_is_reported_as_ambiguous(self):
        pattern, mask = marker_setter_patterns()[0]
        result = marker_setter_matches(pattern * 2, [(pattern, mask)])
        self.assertFalse(result['executed'])
        self.assertEqual(result['patterns'][0]['status'], 'ambiguous')
        self.assertEqual(result['patterns'][0]['aligned_count'], 2)

    def test_missing_all_is_reported_as_unknown(self):
        result = assess(bytes(128))
        self.assertEqual(result['compatibility'], 'unknown')
        self.assertTrue(all(x['status'] == 'missing' for x in result['signatures']))

    def test_alignment_multiple_matches_and_addresses(self):
        data = bytearray(256)
        signature = bytes.fromhex('d1f8b012c5f8b818696810eb0131d1f81411')
        data[10:10+len(signature)] = signature
        data[51:51+len(signature)] = signature  # Odd positions are not valid Thumb PCs.
        item = next(x for x in assess(data)['signatures'] if x['name'] == 'mspi0-retention-read')
        self.assertEqual(item['status'], 'unique-aligned-match')
        self.assertEqual(item['addresses'], ['0x43800a'])
        data[100:100+len(signature)] = signature
        item = next(x for x in assess(data)['signatures'] if x['name'] == 'mspi0-retention-read')
        self.assertEqual(item['status'], 'ambiguous')

    def test_cli_emits_no_execution_or_firmware_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'test.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            p = subprocess.run([sys.executable, str(ROOT/'blackwall'), 'check-shared-board', '--main-image', str(image)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            report = json.loads(p.stdout)
            self.assertFalse(report['executed'])
            self.assertEqual(report['compatibility'], 'unknown')
            self.assertEqual(len(report['marker_setter']['patterns']), 3)
            self.assertTrue(all(item['status'] == 'missing' for item in report['marker_setter']['patterns']))
            self.assertNotIn('d1f8b012', p.stdout)

    def test_many_matches_are_counted_but_addresses_are_bounded(self):
        signature = bytes.fromhex('d1f8b012c5f8b818696810eb0131d1f81411')
        data = signature * 12
        item = next(x for x in assess(data)['signatures'] if x['name'] == 'mspi0-retention-read')
        self.assertEqual(item['aligned_count'], 12)
        self.assertEqual(len(item['addresses']), 8)
        self.assertTrue(item['addresses_truncated'])

    def test_model_contains_exact_signatures(self):
        import re
        from shared_board import assemble
        from shared_board_preflight import SIGNATURES
        strict, _ = assemble((ROOT/'models/stock24/strict.cs').read_bytes(),
                             (ROOT/'models/stock24/board.repl').read_bytes())
        text = strict.decode('utf-8')
        arrays = re.findall(r'byte\[\]\s+(?:expected|store|caller)=\{([^}]+)\}', text)
        encoded = {bytes(int(value.strip(), 16) for value in array.split(',')).hex() for array in arrays}
        for name, pattern, _ in SIGNATURES:
            with self.subTest(signature=name):
                self.assertIn(pattern, encoded)

    def test_retention_pair_requires_a_direct_branch_to_store_function(self):
        data = bytearray(0x60000)
        store = bytes.fromhex('51ea00119df8020001437e480160002001b07047')
        caller = bytes.fromhex('02208df800006a4600210020')
        store_offset = 0x4956e2 - 0x438000
        return_offset = 0x44df60 - 0x438000
        data[store_offset-12:store_offset-12+len(store)] = store
        data[return_offset:return_offset+len(caller)] = caller
        data[return_offset-4:return_offset] = bytes.fromhex('47f0a6fb')
        pair = assess(data)['retention_call']
        self.assertEqual(pair['status'], 'target-matches-store-function')
        self.assertEqual(pair['target'], '0x4956ac')
        data[return_offset-4] ^= 1
        self.assertEqual(assess(data)['retention_call']['status'], 'target-differs')
        data[return_offset-4:return_offset] = bytes(4)
        self.assertEqual(assess(data)['retention_call']['status'], 'not-thumb-bl')
        data[store_offset-12] ^= 1
        self.assertEqual(assess(data)['retention_call']['status'], 'unavailable')

    def test_retention_pair_is_unavailable_for_ambiguous_anchors(self):
        data = bytearray(0x60000)
        store = bytes.fromhex('51ea00119df8020001437e480160002001b07047')
        caller = bytes.fromhex('02208df800006a4600210020')
        data[0x100:0x100+len(store)] = store
        data[0x200:0x200+len(store)] = store
        data[0x300:0x300+len(caller)] = caller
        self.assertEqual(assess(data)['retention_call']['status'], 'unavailable')

    def test_probe_preflight_embeds_the_same_unknown_diagnostics(self):
        from generic_main_probe import run
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'test.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            report = run(image, None, board='shared-experimental', preflight=True)
            audit = report['input']['shared_preflight']
            self.assertEqual(audit['compatibility'], 'unknown')
            self.assertFalse(audit['executed'])
            self.assertEqual(audit['main_sha256'], report['input']['sha256'])
            self.assertTrue(all(item['status'] == 'missing' for item in audit['signatures']))

    def test_dashboard_identity_shows_static_evidence_without_a_pass_claim(self):
        from generic_probe_workbench import build_model
        audit = assess(bytes(128))
        info = {'board': 'shared-experimental', 'shared_preflight': audit}
        identity = build_model(info, {})['identity']
        report = json.loads(identity['shared_static_inspection'])
        self.assertEqual(report['compatibility'], 'unknown')
        self.assertEqual(report['retention_call']['status'], 'unavailable')
        self.assertEqual(len(report['signatures']), 4)

    def test_probe_rejects_input_changed_during_inspection(self):
        from generic_main_probe import run
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'test.bin'
            image.write_bytes(struct.pack('<IIH', 0x20001000, 0x438009, 0xbf00))
            with patch('shared_board_preflight.inspect', return_value={'main_sha256': 'changed', 'source_sha256': 'changed'}):
                with self.assertRaisesRegex(ValueError, 'changed during shared-board inspection'):
                    run(image, None, board='shared-experimental', preflight=True)
