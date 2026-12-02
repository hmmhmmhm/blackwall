import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('audit_glassly_wake',ROOT/'tools/audit_glassly_wake.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class GlasslyPinnedSourceTests(unittest.TestCase):
    def test_recorded_layout_source_hashes_reject_changes_and_missing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);p=root/'cfw_context.h';p.write_bytes(b'reviewed')
            expected={'cfw_context.h':hashlib.sha256(b'reviewed').hexdigest()}
            with patch.object(audit,'LAYOUT_SOURCE_SHA',expected):
                self.assertEqual(audit.validate_layout_sources(root),expected)
                p.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'layout source'):
                    audit.validate_layout_sources(root)
                p.unlink()
                with self.assertRaises(OSError):audit.validate_layout_sources(root)

    def test_recorded_branch_hash_rejects_modified_opcode(self):
        source=b'\x00\xf0\x00\xf8'
        digest=hashlib.sha256(source).hexdigest()
        self.assertTrue(audit.branch_bytes_match(source,digest))
        self.assertFalse(audit.branch_bytes_match(source[:-1]+b'\x00',digest))
        self.assertFalse(audit.branch_bytes_match(source+b'\x00',digest))


if __name__=='__main__':unittest.main()
