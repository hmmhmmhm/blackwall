import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dedup', ROOT / 'tools/deduplicate_apfs_clones.py')
dedup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dedup)


@unittest.skipUnless(os.uname().sysname == 'Darwin', 'requires APFS clonefile')
class DeduplicateApfsClonesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'runs'
        self.root.mkdir()
        self.plan = Path(self.temp.name) / 'plan.json'

    def file(self, relative, data):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_duplicate_clones_keep_paths_bytes_and_independent_writes(self):
        a = self.file('a/main.bin', b'firmware fixture')
        b = self.file('b/main.bin', b'firmware fixture')
        os.chmod(b, 0o640)
        mtime = b.stat().st_mtime_ns
        self.assertEqual(dedup.scan(self.root, self.plan, {'main.bin'})['targets'], 1)
        self.assertEqual(dedup.apply(self.plan)['cloned'], 1)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertNotEqual(a.stat().st_ino, b.stat().st_ino)
        self.assertEqual(b.stat().st_mode & 0o777, 0o640)
        self.assertEqual(b.stat().st_mtime_ns, mtime)
        b.write_bytes(b'changed')
        self.assertEqual(a.read_bytes(), b'firmware fixture')
        self.assertEqual(dedup.apply(self.plan)['cloned'], 0)

    def test_changed_target_and_distinct_contents_are_not_replaced(self):
        self.file('a/main.bin', b'equal')
        b = self.file('b/main.bin', b'equal')
        c = self.file('c/main.bin', b'different')
        dedup.scan(self.root, self.plan, {'main.bin'})
        b.write_bytes(b'changed')
        self.assertEqual(dedup.apply(self.plan)['cloned'], 0)
        self.assertEqual(b.read_bytes(), b'changed')
        self.assertEqual(c.read_bytes(), b'different')

    def test_hardlinks_are_excluded(self):
        a = self.file('a/main.bin', b'equal')
        b = self.root / 'b/main.bin'
        b.parent.mkdir()
        os.link(a, b)
        self.assertEqual(dedup.scan(self.root, self.plan, {'main.bin'})['targets'], 0)
