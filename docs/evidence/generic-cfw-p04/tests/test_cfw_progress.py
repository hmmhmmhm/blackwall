import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('cfw_progress', Path(__file__).parents[1] / 'tools/cfw_progress.py')
tracker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tracker)

class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.scope = json.loads((Path(__file__).parents[1] / 'docs/data/generic-cfw-boot-scope.json').read_text())
        self.evidence = self.root / 'evidence.txt'
        self.evidence.write_text('verified evidence')

    def claim(self, gate):
        row = next(x for x in self.scope['gates'] if x['id'] == gate)
        sha = hashlib.sha256(self.evidence.read_bytes()).hexdigest()
        return {'gate': gate, 'reviewer': 'test reviewer', 'evidence': {k: [{'path': 'evidence.txt', 'sha256': sha}] for k in row['acceptance']}}

    def test_initial_baseline_is_independent_of_historical_scope(self):
        (self.root / 'project-scope.json').write_text('{"progress": 100}')
        report = tracker.evaluate(self.scope, [], self.root)
        self.assertEqual(report['points'], 0)
        self.assertEqual(len(report['gates']), 11)

    def test_partial_evidence_cannot_earn_gate_points(self):
        claim = self.claim('P01')
        claim['evidence'].pop('dashboard')
        self.assertEqual(tracker.evaluate(self.scope, [claim], self.root)['points'], 0)

    def test_complete_gate_loses_points_when_evidence_changes(self):
        claim = self.claim('P01')
        self.assertEqual(tracker.evaluate(self.scope, [claim], self.root)['points'], 5)
        self.evidence.write_text('changed')
        self.assertEqual(tracker.evaluate(self.scope, [claim], self.root)['points'], 0)

    def test_dependent_gate_requires_its_prerequisite(self):
        self.assertEqual(tracker.evaluate(self.scope, [self.claim('P02')], self.root)['points'], 0)
        self.assertEqual(tracker.evaluate(self.scope, [self.claim('P01'), self.claim('P02')], self.root)['points'], 13)

    def test_scope_change_is_rejected(self):
        self.scope['gates'][0]['weight'] = 100
        with self.assertRaises(ValueError):
            tracker.evaluate(self.scope, [], self.root)

    def test_ledger_blocks_duplicates_and_keeps_interruption_history(self):
        ledger = tracker.Ledger(self.root / 'ledger.jsonl')
        first = ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke')
        with self.assertRaisesRegex(ValueError, 'already active'):
            ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke')
        with self.assertRaisesRegex(ValueError, 'reason'):
            ledger.recover(first, '')
        ledger.recover(first, 'process was confirmed stopped')
        second = ledger.start('boot-smoke', 'abc123', 'owner', 'retry after recovery')
        self.assertNotEqual(first, second)
        self.assertEqual([e['event'] for e in ledger.read()], ['start', 'recover', 'start'])

    def test_completed_input_is_not_rerun_without_reason(self):
        ledger = tracker.Ledger(self.root / 'ledger.jsonl')
        task = ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke')
        ledger.finish(task, 'done', 'report.json', 'passed')
        with self.assertRaisesRegex(ValueError, 'already completed'):
            ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke')
        ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke', repeat_reason='reproduce regression')

    def test_unknown_or_finished_task_cannot_be_finished(self):
        ledger = tracker.Ledger(self.root / 'ledger.jsonl')
        with self.assertRaisesRegex(ValueError, 'active'):
            ledger.finish('missing', 'done', 'report.json', 'passed')
        task = ledger.start('boot-smoke', 'abc123', 'owner', 'run smoke')
        ledger.finish(task, 'failed', 'report.json', 'failed before startup')
        with self.assertRaisesRegex(ValueError, 'active'):
            ledger.finish(task, 'done', 'report.json', 'passed')

    def test_cli_records_input_fingerprint_and_finish(self):
        script = Path(__file__).parents[1] / 'tools/cfw_progress.py'
        ledger = self.root / 'work.jsonl'
        cmd = [sys.executable, str(script), 'start', '--ledger', str(ledger), '--key', 'example', '--owner', 'test', '--description', 'example run', '--input', str(self.evidence)]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        task = result.stdout.strip()
        subprocess.run([sys.executable, str(script), 'finish', '--ledger', str(ledger), '--task', task, '--outcome', 'done', '--evidence', 'result.json', '--reason', 'passed'], capture_output=True, text=True, check=True)
        events = tracker.Ledger(ledger).read()
        self.assertEqual(len(events[0]['fingerprint']), 64)
        self.assertEqual(events[1]['outcome'], 'done')

    def test_concurrent_starts_allow_only_one_active_task(self):
        script = Path(__file__).parents[1] / 'tools/cfw_progress.py'
        ledger = self.root / 'work.jsonl'
        cmd = [sys.executable, str(script), 'start', '--ledger', str(ledger), '--key', 'race', '--owner', 'test', '--description', 'same input', '--input', str(self.evidence)]
        processes = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(6)]
        results = [p.communicate(timeout=10) for p in processes]
        self.assertEqual(sum(p.returncode == 0 for p in processes), 1, results)
        self.assertEqual(len(tracker.Ledger(ledger).read()), 1)

    def test_corrupted_log_fails_closed(self):
        path = self.root / 'work.jsonl'
        path.write_text('{broken')
        with self.assertRaises(json.JSONDecodeError):
            tracker.Ledger(path).start('test', 'abc', 'owner', 'description')
        self.assertEqual(path.read_text(), '{broken')

    def test_markdown_dashboard_includes_all_gates_and_baseline(self):
        report = tracker.evaluate(self.scope, [], self.root)
        dashboard = tracker.render_markdown(self.scope, report)
        self.assertIn('0 / 100', dashboard)
        for gate in self.scope['gates']:
            self.assertIn(gate['id'], dashboard)
        self.assertIn('unverified', dashboard)

    def test_dead_worker_requires_explicit_recovery_before_retry(self):
        script = Path(__file__).parents[1] / 'tools/cfw_progress.py'
        path = self.root / 'interrupted.jsonl'
        child = ("import importlib.util,sys,time; "
                 "s=importlib.util.spec_from_file_location('tracker',sys.argv[1]); "
                 "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                 "print(m.Ledger(sys.argv[2]).start('run','digest','worker','execute'),flush=True); "
                 "time.sleep(60)")
        proc = subprocess.Popen([sys.executable, '-u', '-c', child, str(script), str(path)], stdout=subprocess.PIPE, text=True)
        try:
            task = proc.stdout.readline().strip()
            self.assertTrue(task.startswith('cfw-'))
            self.assertIsNone(proc.poll())
            ledger = tracker.Ledger(path)
            with self.assertRaisesRegex(ValueError, 'already active'):
                ledger.start('run', 'digest', 'worker', 'retry')
            proc.kill()
            proc.wait(timeout=10)
            with self.assertRaisesRegex(ValueError, 'already active'):
                ledger.start('run', 'digest', 'worker', 'retry')
            ledger.recover(task, 'worker process terminated; observed exit')
            replacement = ledger.start('run', 'digest', 'worker', 'retry')
            self.assertNotEqual(task, replacement)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            proc.stdout.close()

    def test_process_death_releases_ledger_lock(self):
        script = Path(__file__).parents[1] / 'tools/cfw_progress.py'
        lock = self.root / 'held.lock'
        child = ("import importlib.util,sys,time; "
                 "s=importlib.util.spec_from_file_location('tracker',sys.argv[1]); "
                 "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                 "context=m._lock(m.Path(sys.argv[2])); context.__enter__(); "
                 "print('locked',flush=True); time.sleep(60)")
        proc = subprocess.Popen([sys.executable, '-u', '-c', child, str(script), str(lock)], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(proc.stdout.readline().strip(), 'locked')
            proc.kill()
            proc.wait(timeout=10)
            with tracker._lock(lock):
                self.assertTrue(lock.exists())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            proc.stdout.close()

    def test_dashboard_loads_persisted_claim_and_rechecks_evidence(self):
        import shutil
        project = self.root / 'project'
        (project / 'tools').mkdir(parents=True)
        (project / 'docs/data').mkdir(parents=True)
        shutil.copy(Path(__file__).parents[1] / 'tools/cfw_progress.py', project / 'tools/cfw_progress.py')
        shutil.copy(Path(__file__).parents[1] / 'docs/data/generic-cfw-boot-scope.json', project / 'docs/data/generic-cfw-boot-scope.json')
        (project / 'proof.txt').write_text('reviewed')
        sha = hashlib.sha256((project / 'proof.txt').read_bytes()).hexdigest()
        gate = self.scope['gates'][0]
        claim = {'gate': 'P01', 'reviewer': 'reviewer', 'evidence': {key: [{'path': 'proof.txt', 'sha256': sha}] for key in gate['acceptance']}}
        (project / 'docs/data/generic-cfw-boot-claims.json').write_text(json.dumps([claim]))
        cmd = [sys.executable, str(project / 'tools/cfw_progress.py'), 'report']
        self.assertEqual(json.loads(subprocess.check_output(cmd))['points'], 5)
        (project / 'proof.txt').write_text('changed')
        self.assertEqual(json.loads(subprocess.check_output(cmd))['points'], 0)

    def test_evidence_path_cannot_escape_root(self):
        claim = self.claim('P01')
        claim['evidence']['dashboard'][0]['path'] = '../outside'
        self.assertEqual(tracker.evaluate(self.scope, [claim], self.root)['points'], 0)

if __name__ == '__main__':
    unittest.main()
