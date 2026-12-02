import hashlib
from types import SimpleNamespace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from imu_base_template import PLACEHOLDER
from test_redacted_source import main, prepare_copy


class RedactedSourceRunnerTests(unittest.TestCase):
    def test_runner_includes_bootstrap_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            profile = source / 'docs/data/original-boot-stock24-profile.json'
            profile.parent.mkdir(parents=True)
            profile.write_bytes((ROOT / profile.relative_to(source)).read_bytes())
            args = ['test_redacted_source.py', '--source', str(source),
                    '--imu-base-fixture', str(root / 'base.bin')]
            with patch.object(sys, 'argv', args), \
                    patch('test_redacted_source.read_base_fixture'), \
                    patch('test_redacted_source.prepare_copy'), \
                    patch('test_redacted_source.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run:
                self.assertEqual(main(), 0)
            self.assertIn('test_imu_bootstrap_diagnostic.py',
                          [call.args[0][-2] for call in run.call_args_list])

    def test_copy_hydrates_only_verified_temporary_copy(self):
        fixture = bytes(range(250)) + bytes(range(125))
        # Use the real board contents without embedding any firmware bytes in the test.
        import re
        stock = (ROOT/'models/stock24/board.repl').read_bytes()
        match = re.search(rb'(?m)^[ \t]*patchFeatureHex: "([0-9a-f]{750})"$', stock)
        self.assertIsNotNone(match)
        fixture = bytes.fromhex(match.group(1).decode())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root/'source'; source.mkdir()
            hashes = {}
            for name in ('models/stock24/board.repl', 'models/stock24-main/board.repl', 'models/faceclaw38/board.repl'):
                data = (ROOT/name).read_bytes(); p = source/name; p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data.replace(fixture.hex().encode(), PLACEHOLDER))
                hashes[name] = hashlib.sha256(data).hexdigest()
            out = root/'copy'
            prepare_copy(source, out, fixture, hashes)
            for name in hashes:
                self.assertIn(PLACEHOLDER, (source/name).read_bytes())
                self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(), hashes[name])
            with self.assertRaises(ValueError):
                prepare_copy(source, root/'bad', bytes(375), hashes)
            self.assertFalse((root/'bad').exists())
            wrong_hashes = dict(hashes)
            wrong_hashes['models/stock24/board.repl'] = '0' * 64
            with self.assertRaises(ValueError):
                prepare_copy(source, root/'wrong-hash', fixture, wrong_hashes)
            self.assertFalse((root/'wrong-hash').exists())
            with self.assertRaises(ValueError):
                prepare_copy(source, source/'nested', fixture, hashes)
            link = source/'link'
            link.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlinks'):
                prepare_copy(source, root/'symlink-copy', fixture, hashes)
            link.unlink()
            (source/'models/stock24/board.repl').unlink()
            with self.assertRaises(FileNotFoundError):
                prepare_copy(source, root/'missing-board', fixture, hashes)
            self.assertFalse((root/'missing-board').exists())


if __name__ == '__main__':
    unittest.main()
