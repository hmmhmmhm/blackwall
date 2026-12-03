import json
import importlib.util
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPT = Path(__file__).with_name('triage.py')


class TriageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.db = self.root / 'ledger.sqlite3'
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE entries(path TEXT PRIMARY KEY, kind TEXT, bytes INTEGER, category TEXT)')
            db.execute('INSERT INTO entries VALUES(?,?,?,?)', ('/old/__pycache__/a.pyc', 'files', 7, 'hold-document-identity'))
            db.execute('INSERT INTO entries VALUES(?,?,?,?)', ('/old/__pycache__/b.pyc', 'files', 8, 'retain-referenced-evidence'))
        self.out = self.root / 'report.json'

    def run_tool(self, *extra):
        return subprocess.run([sys.executable, str(SCRIPT), '--repo', str(self.repo), '--ledger', str(self.db),
                               '--output', str(self.out), *extra], capture_output=True, text=True, timeout=20)

    def test_classifies_without_mutating_and_can_rerun(self):
        (self.repo / 'good.py').write_text('print("hello")\n')
        (self.repo / 'private.txt').write_text('password = "not-a-real-password"\n')
        (self.repo / 'image.bin').write_bytes(b'\0binary')
        before = {p.name: p.read_bytes() for p in self.repo.iterdir() if p.is_file()}
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(self.out.read_text())
        self.assertTrue(report['complete'])
        self.assertTrue(report['read_only'])
        found = {x['path']: x['classification'] for x in report['git_changes']}
        self.assertEqual(found['good.py'], 'git_candidate')
        self.assertEqual(found['private.txt'], 'hold')
        self.assertEqual(found['image.bin'], 'hold')
        self.assertNotIn('not-a-real-password', self.out.read_text())
        self.assertEqual(len(report['cache_candidates']), 1)
        self.assertEqual(report['cache_candidates'][0]['classification'], 'delete_candidate_requires_revalidation')
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.repo.iterdir() if p.is_file()})
        self.assertEqual(stat_mode(self.out), 0o600)
        self.assertEqual(self.run_tool().returncode, 0)
        self.assertEqual(subprocess.check_output(['git', '-C', str(self.repo), 'diff', '--cached', '--name-only']), b'')

    def test_never_overwrites_unrelated_report(self):
        self.out.write_text('{"user_data": true}')
        result = self.run_tool()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(self.out.read_text()), {'user_data': True})

    def test_output_inside_repo_is_rejected(self):
        self.out = self.repo / 'report.json'
        result = self.run_tool()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())

    def test_symlinked_parent_cannot_read_outside_repository(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'file.py').write_text('value = 1\n')
        (self.repo / 'linked').symlink_to(outside, target_is_directory=True)
        spec = importlib.util.spec_from_file_location('triage', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.inspect_change(self.repo, {'status': '??', 'path': 'linked/file.py'})
        self.assertEqual(result['classification'], 'hold')

    def test_timed_out_scan_batch_is_held(self):
        spec = importlib.util.spec_from_file_location('triage', SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.SCAN_BATCH_TIMEOUT = 0.001
        items = [{'status': '??', 'path': 'slow.py'}]
        results, failures = module.scan_changes(self.repo, items, time.monotonic() + 5)
        self.assertEqual(failures, 1)
        self.assertEqual(results[0]['classification'], 'hold')

    def test_git_timeout_is_reported_without_candidates(self):
        fakebin = self.root / 'bin'
        fakebin.mkdir()
        fakegit = fakebin / 'git'
        fakegit.write_text('#!/bin/sh\nsleep 20\n')
        fakegit.chmod(0o755)
        env = dict(os.environ, PATH=str(fakebin) + os.pathsep + os.environ.get('PATH', ''))
        result = subprocess.run([sys.executable, str(SCRIPT), '--repo', str(self.repo), '--ledger', str(self.db),
                                 '--output', str(self.out), '--git-timeout', '1'], capture_output=True, text=True,
                                timeout=10, env=env)
        self.assertEqual(result.returncode, 2, result.stderr)
        report = json.loads(self.out.read_text())
        self.assertFalse(report['complete'])
        self.assertEqual(report['git_changes'], [])
        self.assertTrue(any('time limit' in x for x in report['warnings']))

    def test_untracked_fallback_never_claims_complete(self):
        (self.repo / 'candidate.py').write_text('value = 1\n')
        fakebin = self.root / 'bin'
        fakebin.mkdir()
        fakegit = fakebin / 'git'
        fakegit.write_text('#!/bin/sh\ncase "$*" in\n  *status*) sleep 20;;\n  *ls-files*) printf "candidate.py\\0";;\nesac\n')
        fakegit.chmod(0o755)
        env = dict(os.environ, PATH=str(fakebin) + os.pathsep + os.environ.get('PATH', ''))
        result = subprocess.run([sys.executable, str(SCRIPT), '--repo', str(self.repo), '--ledger', str(self.db),
                                 '--output', str(self.out), '--git-timeout', '1'], capture_output=True, text=True,
                                timeout=10, env=env)
        self.assertEqual(result.returncode, 2, result.stderr)
        report = json.loads(self.out.read_text())
        self.assertFalse(report['complete'])
        self.assertEqual(report['git_changes'][0]['path'], 'candidate.py')
        self.assertTrue(any('tracked and staged changes are not covered' in x for x in report['warnings']))


def stat_mode(path):
    return path.stat().st_mode & 0o777


if __name__ == '__main__':
    unittest.main()
