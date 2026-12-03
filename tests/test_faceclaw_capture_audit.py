"""Check the public Faceclaw audit interface and its evidence boundaries."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import faceclaw_main as faceclaw


class FaceclawCaptureAudit(unittest.TestCase):
    def test_saved_capture_interface_is_explicit(self):
        result = subprocess.run([sys.executable,'-B',str(ROOT/'blackwall'),'faceclaw38','--help'],
                                capture_output=True,text=True,check=True)
        self.assertIn('--capture',result.stdout)

    def test_retained_real_capture_reports_unavailable_launcher_provenance(self):
        capture = os.getenv('BLACKWALL_FACECLAW_LEGACY')
        if not capture:
            self.skipTest('requires retained exact private Faceclaw CLI capture')
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)/'report'
            process = subprocess.run([sys.executable,'-B',str(ROOT/'blackwall'),'faceclaw38',
                                      '--capture',capture,'--output',str(out)],capture_output=True,text=True)
            self.assertEqual(process.returncode,0,process.stderr)
            report = json.loads((out/'audit.json').read_text())
            self.assertEqual(report['evidence_level'],'historical')
            self.assertEqual(report['execution_provenance'],'not-recorded')
            self.assertIsNone(report['execution_passed'])
            self.assertEqual(report['frame']['nonzero'],5553)
            self.assertFalse((out/'main.bin').exists())
            self.assertNotIn('renode.log',(out/'index.html').read_text())

    def test_retained_capture_independent_mutations_fail(self):
        source = os.getenv('BLACKWALL_FACECLAW_LEGACY')
        if not source:
            self.skipTest('requires retained exact private Faceclaw CLI capture')
        with tempfile.TemporaryDirectory() as temporary:
            capture = Path(temporary)/'capture'
            shutil.copytree(source,capture)
            summary,_ = faceclaw.audit_capture(capture)
            self.assertTrue(summary['semantic_checks_passed'])

            def reject(name, transform, reason):
                path = capture/name
                old = path.read_bytes()
                try:
                    path.write_bytes(transform(old))
                    with self.assertRaisesRegex(ValueError,reason):
                        faceclaw.audit_capture(capture)
                finally:
                    path.write_bytes(old)

            def alter_pixel(data):
                frame = bytearray(data)
                idx = next(i for i,pixel in enumerate(frame) if 1<=pixel<=13)
                frame[idx] += 1
                return frame

            def wrong_callback(data):
                captured = json.loads(data)
                captured['callback']['pc'] ^= 2
                return json.dumps(captured).encode()

            def missing_guard(data):
                touch = json.loads(data)
                touch['guards'].pop()
                return touch

            reject('exports/family-screen.bin',alter_pixel,'differs from stopped guest SRAM')
            reject('exports/family-boot.json',wrong_callback,'callback')
            reject('board.repl',lambda data:data+b'\n','component differs')
            reject('renode.log',lambda data:data.replace(faceclaw.TOUCH_RECORD.encode(),
                                                        b'INVALID_TOUCH_RUNTIME '),'native')
            reject('exports/touch.json',lambda data:json.dumps(missing_guard(data)).encode(),'differs from the native log')
            # A guard truncation in both JSON and log still violates the exact guard inventory.
            touch_path = capture/'exports/touch.json'
            log_path = capture/'renode.log'
            touch = touch_path.read_bytes()
            log = log_path.read_bytes()
            truncated = json.dumps(missing_guard(touch))
            touch_path.write_text(truncated)
            log_path.write_bytes(b'\n'.join((faceclaw.TOUCH_RECORD+truncated).encode()
                if row.startswith(faceclaw.TOUCH_RECORD.encode()) else row for row in log.splitlines()))
            with self.assertRaisesRegex(ValueError,'guard'):
                faceclaw.audit_capture(capture)
            touch_path.write_bytes(touch)
            log_path.write_bytes(log)
            with self.assertRaisesRegex(ValueError,'outside the repository and capture'):
                faceclaw.audit_report(capture,capture/'report')
            local_frame = capture/'exports/family-screen.bin'
            local_frame.unlink()
            local_frame.symlink_to(Path(source)/'exports/family-screen.bin')
            with self.assertRaisesRegex(ValueError,'Unsafe capture file'):
                faceclaw.audit_capture(capture)

    def test_versioned_launch_rejects_unrecorded_return_and_altered_invocation(self):
        with tempfile.TemporaryDirectory() as temporary:
            capture = Path(temporary).resolve()
            manifest = dict(schema=faceclaw.CAPTURE_SCHEMA,image_id=faceclaw.IMAGE,
                            launch_directory=str(capture),command=faceclaw.docker_command(capture),
                            return_status=None)
            with self.assertRaisesRegex(ValueError,'successful pinned'):
                faceclaw.validate_launch(capture,manifest)
            manifest['return_status'] = 0
            manifest['command'][0] = 'other-runner'
            with self.assertRaisesRegex(ValueError,'successful pinned'):
                faceclaw.validate_launch(capture,manifest)

    def test_versioned_real_capture_rejects_changed_or_missing_provenance(self):
        source = os.getenv('BLACKWALL_FACECLAW_VERSIONED')
        if not source:
            self.skipTest('requires the versioned private Faceclaw CLI capture')
        with tempfile.TemporaryDirectory() as temporary:
            capture = Path(temporary)/'capture'
            shutil.copytree(source,capture)
            summary,_ = faceclaw.audit_capture(capture)
            self.assertEqual(summary['evidence_level'],'versioned')
            self.assertTrue(summary['execution_passed'])
            self.assertEqual(summary['framebuffer_source'],'native-record')

            manifest = capture/'capture.json'
            pristine = manifest.read_bytes()
            for field,modified in (('return_status',1),('image_id','sha256:wrong'),('command',[])):
                with self.subTest(field=field):
                    data = json.loads(pristine)
                    data[field] = modified
                    manifest.write_text(json.dumps(data))
                    with self.assertRaises(ValueError):
                        faceclaw.audit_capture(capture)
            manifest.unlink()
            with self.assertRaisesRegex(ValueError,'missing launch provenance'):
                faceclaw.audit_capture(capture)
            manifest.write_bytes(pristine)

            frame_record = faceclaw.FRAME_RECORD.encode()
            log_path = capture/'renode.log'
            log = log_path.read_bytes()
            altered = []
            for row in log.splitlines():
                if row.startswith(frame_record):
                    data = json.loads(row[len(frame_record):])
                    data['address'] += 1
                    row = frame_record+json.dumps(data).encode()
                altered.append(row)
            log_path.write_bytes(b'\n'.join(altered))
            with self.assertRaisesRegex(ValueError,'differs from stopped guest SRAM'):
                faceclaw.audit_capture(capture)
