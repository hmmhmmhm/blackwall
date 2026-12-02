import contextlib
import io
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import imu_base_template


class BoardAnchorStandaloneTests(unittest.TestCase):
    def test_standalone_passes_base_fixture_to_audit(self):
        namespace = runpy.run_path(str(ROOT/'tools/board_anchor_audit.py'), run_name='anchor_test')
        main = namespace['main']
        argv = ['board_anchor_audit.py', '--board', 'shared-experimental', '--reference', 'reference.bin',
                '--main-image', 'main.bin', '--imu-base-fixture', 'base.bin']
        result = {'compatibility': 'unknown'}
        with patch.object(sys, 'argv', argv), patch.object(imu_base_template, 'read_base_fixture', return_value=b'fixture') as read, \
                patch.dict(main.__globals__, {'audit': lambda *args, **kwargs: result if kwargs.get('base_fixture') == b'fixture' else None}), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            main()
        read.assert_called_once_with(Path('base.bin'))
        self.assertIn('unknown', output.getvalue())


if __name__ == '__main__':
    unittest.main()
