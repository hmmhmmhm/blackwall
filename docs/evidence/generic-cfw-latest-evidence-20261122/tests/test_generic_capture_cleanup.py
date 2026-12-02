import json
import subprocess
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import generic_capture_cleanup as cleanup
from generic_main_probe import inspect_boot, inspect_image


class CaptureCleanupTests(unittest.TestCase):
    def test_reference_scanner_fails_closed_on_match_or_error(self):
        capture = Path('/tmp/example-capture')
        with patch.object(cleanup.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'doc.md\n', '')):
            with self.assertRaisesRegex(ValueError, 'referenced'):
                cleanup.check_references(capture)
        with patch.object(cleanup.subprocess, 'run', return_value=subprocess.CompletedProcess([], 2, '', 'unreadable')):
            with self.assertRaisesRegex(ValueError, 'check failed'):
                cleanup.check_references(capture)
        with patch.object(cleanup.subprocess, 'run', side_effect=FileNotFoundError()):
            with self.assertRaisesRegex(ValueError, 'Cannot complete'):
                cleanup.check_references(capture)

    def fixture(self, root):
        root = Path(root)
        original = root / 'original-main.bin'
        original.write_bytes(struct.pack('<II', 0x2007fb00, 0x438011) + bytes(24))
        boot = root / 'original-boot.bin'
        boot.write_bytes(struct.pack('<II', 0x2007fb00, 0x410011) + bytes(24))
        capture = root / 'capture'; capture.mkdir()
        (capture / 'main.bin').write_bytes(original.read_bytes())
        (capture / 'boot.bin').write_bytes(boot.read_bytes())
        (capture / 'sram-fill.bin').write_bytes(b'\xa5' * 3670016)
        (capture / 'itcm-fill.bin').write_bytes(b'\xa5' * 262144)
        info = inspect_image(original); info['boot'] = inspect_boot(boot)
        (capture / 'report.json').write_text(json.dumps({'input': info, 'observation': {}}))
        (capture / 'renode.process.json').write_text(json.dumps({'status':'removed', 'directory':str(capture)}))
        (capture / 'dashboard').mkdir(); (capture / 'dashboard/index.html').write_text('report')
        return capture, original, boot

    def test_deletes_only_verified_generated_copies_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            with patch.object(cleanup, 'check_references'):
                result = cleanup.clean(capture, original, boot)
                self.assertEqual(cleanup.clean(capture, original, boot), result)
            self.assertEqual(result['removed_files'], 4)
            self.assertTrue(original.is_file() and boot.is_file() and (capture/'report.json').is_file())
            self.assertFalse((capture/'main.bin').exists())
            self.assertFalse((capture/'boot.bin').exists())
            self.assertEqual(json.loads((capture/'generated-input-cleanup.jsonl').read_text().splitlines()[-1])['event'], 'finished')

    def test_wrong_source_or_modified_fill_refuses_before_deleting(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            (capture/'sram-fill.bin').write_bytes(bytes(3670016))
            with patch.object(cleanup, 'check_references'):
                with self.assertRaisesRegex(ValueError, 'does not match'):
                    cleanup.clean(capture, original, boot)
            self.assertTrue((capture/'main.bin').is_file())
            self.assertFalse((capture/'generated-input-cleanup.jsonl').exists())

    def test_changed_original_and_incomplete_journal_are_not_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            original.write_bytes(original.read_bytes()[:-1] + b'\x01')
            with patch.object(cleanup, 'check_references'):
                with self.assertRaisesRegex(ValueError, 'Original main image'):
                    cleanup.clean(capture, original, boot)
                (capture/'generated-input-cleanup.jsonl').write_text('{"event":"planned"}\n')
                with self.assertRaisesRegex(ValueError, 'incomplete'):
                    cleanup.clean(capture, original, boot)
            self.assertTrue((capture/'main.bin').is_file())

    def test_referenced_or_running_capture_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            with patch.object(cleanup, 'check_references', side_effect=ValueError('referenced')):
                with self.assertRaisesRegex(ValueError, 'referenced'):
                    cleanup.clean(capture, original, boot)
            (capture/'renode.process.json').write_text(json.dumps({'status':'running','directory':str(capture)}))
            with self.assertRaisesRegex(ValueError, 'not confirmed finished'):
                cleanup.clean(capture, original, boot)
            self.assertTrue((capture/'main.bin').is_file())

    def test_boot_copy_is_retained_without_original_boot(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            with patch.object(cleanup, 'check_references'):
                result = cleanup.clean(capture, original)
            self.assertTrue(result['boot_copy_retained'])
            self.assertTrue((capture/'boot.bin').is_file())

    def test_source_guard_is_checked_before_deleting(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            def changed():
                raise ValueError('package changed')
            with patch.object(cleanup, 'check_references'):
                with self.assertRaisesRegex(ValueError, 'package changed'):
                    cleanup.clean(capture, original, boot, source_guard=changed)
            self.assertTrue((capture/'main.bin').exists())
            self.assertFalse((capture/'generated-input-cleanup.jsonl').exists())

    def test_source_guard_is_rechecked_at_each_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, original, boot = self.fixture(folder)
            calls = []
            def changed():
                calls.append(1)
                if len(calls) == 2:
                    raise ValueError('package changed')
            with patch.object(cleanup, 'check_references'):
                with self.assertRaisesRegex(ValueError, 'package changed'):
                    cleanup.clean(capture, original, boot, source_guard=changed)
            self.assertTrue((capture/'main.bin').exists())
            events = [json.loads(x) for x in (capture/'generated-input-cleanup.jsonl').read_text().splitlines()]
            self.assertEqual([x['event'] for x in events], ['planned'])
