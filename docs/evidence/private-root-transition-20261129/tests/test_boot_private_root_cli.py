"""Legacy virtual boot tools require an explicit asset workspace."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class BootPrivateRootTests(unittest.TestCase):
    def test_each_legacy_cli_imports_and_documents_explicit_root(self):
        tools = ('run_boot_validation.py', 'run_pending_metadata_cycle.py', 'run_upstream_boot_probe.py',
                 'run_same_board_uart2.py', 'run_restored_boot.py', 'run_restore_interruption_matrix.py',
                 'run_full_main_restore.py', 'run_boot_self_restore.py', 'audit_boot_self_restore.py',
                 'audit_full_main_restore.py')
        for name in tools:
            with self.subTest(tool=name):
                result = subprocess.run([sys.executable, str(ROOT/'tools'/name), '--help'],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('--private-root', result.stdout)

    def test_pending_metadata_rejects_outside_path_before_read(self):
        from run_pending_metadata_cycle import run
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, 'private16byte'):
                run(root/'private'/'output', initial_path=root/'missing-outside.bin', private_root=root/'private')
            self.assertFalse((root/'private'/'output').exists())

    def test_other_git_worktree_is_rejected_as_private_output(self):
        from run_boot_validation import derive
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); other = root/'other-worktree'; other.mkdir()
            (other/'.git').write_text('gitdir: /unused')
            with self.assertRaisesRegex(ValueError, 'Fresh private output'):
                derive('invalid-sp', other/'capture', root)
            self.assertFalse((other/'capture').exists())

    def test_default_restore_baseline_symlink_cannot_escape_private_root(self):
        import run_full_main_restore as restore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); private = root/'private'; private.mkdir()
            main = private/'main.bin'; main.write_bytes(bytes(3700068))
            baseline = private/'simulator/recovery-m55-writer-12/success/mram.bin'
            baseline.parent.mkdir(parents=True); baseline.symlink_to(root/'outside.bin')
            with patch.object(restore, 'read_json', return_value={'assets': {'main': {}}}), \
                 patch.object(restore, 'validate_profile'), patch.object(restore, 'checked_asset', return_value=main), \
                 patch.object(restore, 'sha', return_value=restore.MAIN_SHA):
                with self.assertRaisesRegex(ValueError, 'escapes'):
                    restore.run(private/'output', private_root=private)
            self.assertFalse((private/'output').exists())

    def test_restored_boot_rejects_linked_writer_report(self):
        from run_restored_boot import run
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); private = root/'private'; writer = private/'writer'
            writer.mkdir(parents=True); (writer/'report.json').symlink_to(root/'outside.json')
            with self.assertRaisesRegex(ValueError, 'escapes'):
                run(writer, private/'output', 'restored', private_root=private)
            self.assertFalse((private/'output').exists())

    def test_interruption_matrix_rejects_linked_capture(self):
        from run_restore_interruption_matrix import run
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); private = root/'private'; restore = private/'restore'
            restore.mkdir(parents=True); (restore/'body-capture').symlink_to(root/'outside')
            with self.assertRaisesRegex(ValueError, 'escapes'):
                run(restore, private/'output', private_root=private)
            self.assertFalse((private/'output').exists())


if __name__ == '__main__':
    unittest.main()
