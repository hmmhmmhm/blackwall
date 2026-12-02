import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_candidate as comparison


class PairTests(unittest.TestCase):
    def test_both_lanes_must_observe_original_reset(self):
        reset = {'label': 'boot-reset', 'pc': 0x432cb2, 'vtor': 0x410000}
        report = {'contexts': [reset]}
        for missing in ({'contexts': []}, {'contexts': [{'label': 'main-reset'}]}):
            for stock, candidate in ((report, missing), (missing, report)):
                with self.subTest(stock=stock, candidate=candidate):
                    with self.assertRaisesRegex(ValueError, 'Both lanes must observe the original boot reset'):
                        comparison.check_pair(stock, candidate)


class RetainedCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        capture = os.environ.get('BLACKWALL_CANDIDATE_TEST_CAPTURE')
        if not capture:
            raise unittest.SkipTest('Set BLACKWALL_CANDIDATE_TEST_CAPTURE to a private completed comparison')
        cls.capture = Path(capture).resolve()
        cls.profile, cls.components = comparison.inputs()

    def copy_candidate(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        lane = Path(temp.name) / 'faceclaw38'
        shutil.copytree(self.capture / 'faceclaw38', lane)
        comparison.boot.write_json(lane / 'launcher.json', {'command': comparison.lane_command(lane, self.profile)})
        return lane

    def audit_candidate(self, lane):
        return comparison.audit(lane, self.profile, self.components, 'faceclaw38')

    def test_capture_audits_original_handoff_and_modeled_boundary(self):
        stock = comparison.audit(self.capture / 'stock24', self.profile, self.components, 'stock24')
        candidate = self.audit_candidate(self.capture / 'faceclaw38')
        comparison.check_pair(stock, candidate)
        self.assertTrue(candidate['handoff_observed'])
        self.assertEqual('modeled-boundary', candidate['outcome'])

    def edit_native_record(self, lane, name, edit):
        path = lane / 'exports' / name
        record = comparison.boot.read_json(path)
        edit(record)
        comparison.boot.write_json(path, record)
        log = lane / 'renode.log'
        tag = comparison.RECORDS[name]
        lines = log.read_text().splitlines()
        matches = [i for i, line in enumerate(lines) if line.startswith(tag)]
        self.assertEqual(1, len(matches))
        lines[matches[0]] = tag + json.dumps(record)
        log.write_text('\n'.join(lines) + '\n')

    def test_duplicate_context_is_rejected_even_when_log_agrees(self):
        lane = self.copy_candidate()
        self.edit_native_record(lane, 'handoff-context.json',
                                lambda record: record['contexts'].append(record['contexts'][0]))
        with self.assertRaisesRegex(ValueError, 'Duplicate boot context'):
            self.audit_candidate(lane)

    def test_cpu_fault_and_guard_are_ambiguous(self):
        lane = self.copy_candidate()
        self.edit_native_record(lane, 'boot-reset.json', lambda record: record.update(cfsr=256))
        result = self.audit_candidate(lane)
        self.assertEqual('ambiguous-stop', result['outcome'])
        self.assertEqual({'cfsr': 256}, result['cpu_faults'])
        self.assertEqual(1, len(result['boundary']))

    def test_multiple_guard_hits_are_ambiguous(self):
        lane = self.copy_candidate()
        self.edit_native_record(lane, 'boot-reset.json',
                                lambda record: record['guards'][0].update(accesses=1))
        result = self.audit_candidate(lane)
        self.assertEqual('ambiguous-stop', result['outcome'])
        self.assertEqual(2, len(result['boundary']))

    def test_repeated_guard_without_access_history_is_ambiguous(self):
        lane = self.copy_candidate()

        def repeat_guard(record):
            next(row for row in record['guards'] if row['accesses'])['accesses'] = 2

        self.edit_native_record(lane, 'boot-reset.json', repeat_guard)
        result = self.audit_candidate(lane)
        self.assertEqual('ambiguous-stop', result['outcome'])
        self.assertEqual(2, result['boundary'][0]['accesses'])

    def test_missing_guest_main_is_rejected(self):
        lane = self.copy_candidate()
        (lane / 'exports/initial-guest-main.bin').unlink()
        with self.assertRaisesRegex(FileNotFoundError, 'initial-guest-main.bin'):
            self.audit_candidate(lane)

    def test_same_size_guest_main_mutation_is_rejected(self):
        lane = self.copy_candidate()
        with (lane / 'exports/initial-guest-main.bin').open('r+b') as guest:
            guest.seek(1024)
            original = guest.read(1)
            guest.seek(1024)
            guest.write(bytes([original[0] ^ 1]))
        with self.assertRaisesRegex(ValueError, 'initial-guest-main.bin hash or size'):
            self.audit_candidate(lane)

    def test_missing_native_evidence_is_rejected(self):
        lane = self.copy_candidate()
        (lane / 'exports/handoff-context.json').unlink()
        with self.assertRaisesRegex(FileNotFoundError, 'handoff-context.json'):
            self.audit_candidate(lane)

    def test_changed_guard_evidence_is_rejected(self):
        lane = self.copy_candidate()
        path = lane / 'exports/boot-reset.json'
        native = comparison.boot.read_json(path)
        guard = next(row for row in native['guards'] if row['accesses'])
        guard['address'] += 4
        comparison.boot.write_json(path, native)
        with self.assertRaisesRegex(ValueError, 'Native export differs from its log: boot-reset.json'):
            self.audit_candidate(lane)


if __name__ == '__main__':
    unittest.main()
