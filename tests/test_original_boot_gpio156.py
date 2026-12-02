import copy
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_gpio156 as gpio


class RoleEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.pc, self.sample, self.role, self.output = gpio.ANCHORS['faceclaw38']
        self.contexts = [{'sequence': i} for i in range(1, 4)]
        self.native = {'events': [
            dict(label='gpio156-sample-return', pc=self.sample, r0=0, sequence=i)
            for i in range(4, 9)
        ] + [dict(label='gpio156-role-return', pc=self.role, r0=1, sequence=9)]}
        self.result = dict(level=0, budget=5, accepted=5,
                           samples=[[self.pc, self.sample | 1, 156, 0x40010414,
                                     4, 0x438000, self.output, 0x93, 0] for _ in range(5)],
                           snapshot=dict(address=self.output, sequence=4, words=[0]))

    def verify(self):
        gpio.verify_role(self.result, self.native, *gpio.ANCHORS['faceclaw38'], self.contexts)

    def test_original_low_path(self):
        self.verify()

    def test_rejects_wrong_consumer_context(self):
        original = copy.deepcopy(self.result)
        for index in range(len(original['samples'][0])):
            with self.subTest(field=index):
                self.result = copy.deepcopy(original)
                self.result['samples'][0][index] ^= 1
                with self.assertRaisesRegex(ValueError, 'sample context'):
                    self.verify()

    def test_rejects_extra_sample(self):
        self.result['samples'].append(self.result['samples'][0])
        with self.assertRaisesRegex(ValueError, 'Five accepted'):
            self.verify()

    def test_rejects_role_without_boot_predecessor(self):
        self.contexts.pop()
        with self.assertRaisesRegex(ValueError, 'boot lineage'):
            self.verify()

    def test_rejects_role_without_original_return(self):
        self.native['events'].pop()
        with self.assertRaisesRegex(ValueError, 'LOW role return'):
            self.verify()

    def test_derived_models_leave_stock_board_and_touch_pc_alone(self):
        profile, stock = gpio.original.inputs()
        for lane in gpio.ANCHORS:
            with self.subTest(lane=lane):
                baseline = gpio.original.lane_components(profile, stock, lane)
                derived = gpio.derive(profile, stock, lane)
                self.assertEqual(baseline['board.repl'], derived['board.repl'])
                touch = b'pin!=27 || pc!=ReadPc || TouchReads>=TouchReadBudget'
                self.assertEqual(baseline['strict.cs'].count(touch), derived['strict.cs'].count(touch))
                self.assertGreater(derived['strict.cs'].count(touch), 0)


class RetainedRoleEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        capture = os.environ.get('BLACKWALL_GPIO156_TEST_CAPTURE')
        baseline = os.environ.get('BLACKWALL_CANDIDATE_TEST_CAPTURE')
        if not capture or not baseline:
            raise unittest.SkipTest('Set both retained comparison capture paths')
        cls.capture = Path(capture).resolve()
        cls.baseline = Path(baseline).resolve()
        cls.profile, cls.components = gpio.original.inputs()

    def audit(self, folder, lane):
        return gpio.audit(folder, self.profile, self.components, lane)

    def test_raw_pair_reproduces_stock_frame_and_observes_later_candidate_boundary(self):
        stock = self.audit(self.capture / 'stock24', 'stock24')
        baseline = gpio.original.audit(self.baseline / 'stock24', self.profile,
                                       self.components, 'stock24')
        self.assertEqual('first-frame', stock['outcome'])
        self.assertEqual(baseline['frame_sha256'], stock['frame_sha256'])
        self.assertEqual(baseline['stop_ticks'], stock['stop_ticks'])

        candidate = self.capture / 'faceclaw38'
        report = self.audit(candidate, 'faceclaw38')
        self.assertEqual('modeled-boundary', report['outcome'])
        self.assertEqual(0x47132c, report['stop_pc'])
        self.assertEqual(11317200000, report['stop_ticks'])
        self.assertEqual({}, report['cpu_faults'])
        self.assertEqual(5, report['gpio156']['accepted'])
        self.assertEqual([('xip_guard', 1, 0x80100000, 4, 'read')], [
            (g['name'], g['accesses'], g['address'], g['width'], g['operation'])
            for g in report['boundary']
        ])

        exports = candidate / 'exports'
        log = (candidate / 'renode.log').read_text()
        records = {}
        for name in ('wire-activation.json', 'screen.json'):
            record = gpio.original.boot.read_json(exports / name)
            self.assertEqual(record, gpio.original.boot.logged_json(log, gpio.original.RECORDS[name]))
            records[name] = record
        wire = records['wire-activation.json']
        self.assertEqual(([], [], [], False), (wire['requests'], wire['replies'], wire['stages'], wire['completed']))
        self.assertNotIn('touch', wire)
        self.assertEqual(0, records['screen.json']['captures'])
        self.assertFalse((exports / 'complete-screen.bin').exists())
        state = gpio.original.boot.read_json(exports / 'main-input-state.json')
        self.assertEqual(state, gpio.original.boot.logged_json(log, 'BLACKWALL_MAIN_INPUT_STATE '))
        self.assertEqual('powered-off', state['gpu']['phase'])
        self.assertEqual(0, state['gpu']['captures'])

    def test_synchronized_model_record_and_log_with_wrong_caller_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            lane = Path(temp) / 'faceclaw38'
            shutil.copytree(self.capture / 'faceclaw38', lane)
            gpio.original.boot.write_json(lane / 'launcher.json',
                                          {'command': gpio.original.lane_command(lane, self.profile)})
            path = lane / 'exports' / 'gpio156-comparison.json'
            changed = gpio.original.boot.read_json(path)
            changed['samples'][0][1] ^= 2
            gpio.original.boot.write_json(path, changed)
            log = lane / 'renode.log'
            lines = log.read_text().splitlines()
            indexes = [i for i, line in enumerate(lines) if line.startswith(gpio.RECORD)]
            self.assertEqual(1, len(indexes))
            lines[indexes[0]] = gpio.RECORD + json.dumps(changed)
            log.write_text('\n'.join(lines) + '\n')
            report = self.audit(lane, 'faceclaw38')
            self.assertEqual('evidence-incomplete', report['outcome'])
            self.assertIn('sample context', report['gpio156_error'])


if __name__ == '__main__':
    unittest.main()
