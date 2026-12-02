import copy
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_xip as xip


class OriginalBootXip(unittest.TestCase):
    def setUp(self):
        self.profile, self.components = xip.original.inputs()

    def test_only_candidate_board_and_observer_are_derived(self):
        for lane in ('stock24', 'faceclaw38'):
            base = xip.gpio.derive(self.profile, self.components, lane)
            derived = xip.derive(self.profile, self.components, lane)
            self.assertEqual(set(base), set(derived))
            changed = {name for name in base if base[name] != derived[name]}
            self.assertEqual(set() if lane == 'stock24' else {'board.repl', 'run.py'}, changed)
            if lane == 'faceclaw38':
                self.assertEqual(base['board.repl'], derived['board.repl'].replace(
                    b'0x47132c', b'0x47605a').replace(b'0x47140c', b'0x476134'))

    def test_reject_missing_or_duplicate_configuration(self):
        for substitute in ('', xip.STOCK_BLOCK * 2):
            components = dict(self.components)
            components['board.repl'] = components['board.repl'].replace(
                xip.STOCK_BLOCK.encode(), substitute.encode())
            with self.assertRaisesRegex(ValueError, 'configuration block'):
                xip.derive(self.profile, components, 'faceclaw38')

    def evidence(self):
        events = [dict(label='gpio156-role-return', sequence=1)]
        diagnosis = dict(profile=xip.PROFILE, reads=2, last_pc=xip.HEADERS[-1][1],
                         descriptors=[])
        for index, (_, read, invalid, cleared, descriptor) in enumerate(xip.HEADERS):
            for name, pc in (('read', read), ('invalid', invalid), ('cleared', cleared)):
                label = f'xip-{name}-{index}'
                sequence = len(events) + 1
                events.append(dict(label=label, pc=pc, sequence=sequence, r0=0xffffffff))
                if name == 'cleared':
                    diagnosis['descriptors'].append(dict(
                        label=label, address=descriptor, sequence=sequence, words=[0]))
        events.append(dict(label='xip-manager-return', pc=xip.MANAGER_PC, sequence=8))
        return diagnosis, {'events': events}

    def test_audits_order_context_magic_descriptor_and_budget(self):
        diagnosis, native = self.evidence()
        self.assertTrue(xip.verify_diagnosis(diagnosis, native, [])['manager_epilogue_observed'])
        mutations = [
            lambda d, n: d.update(reads=3),
            lambda d, n: d.update(last_pc=0),
            lambda d, n: d['descriptors'][0].update(words=[1]),
            lambda d, n: n['events'][0].update(sequence=2),
            lambda d, n: n['events'][1].update(pc=0),
            lambda d, n: n['events'][2].update(r0=0),
            lambda d, n: n['events'].reverse(),
            lambda d, n: n['events'].append(n['events'][1]),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                d, n = copy.deepcopy((diagnosis, native))
                mutate(d, n)
                with self.assertRaises(ValueError):
                    xip.verify_diagnosis(d, n, [])

    def test_unaccepted_attempt_must_match_strict_guard(self):
        diagnosis, native = self.evidence()
        diagnosis.update(reads=0, last_pc=0, descriptors=[])
        native['events'] = native['events'][:2]
        boundary = dict(name='xip_guard', address=xip.HEADERS[0][0], width=4, operation='read')
        self.assertEqual([], xip.verify_diagnosis(diagnosis, native, [boundary])['headers'])
        for field, value in (('address', 0), ('width', 2), ('operation', 'write')):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    xip.verify_diagnosis(diagnosis, native, [{**boundary, field: value}])

    @unittest.skipUnless(os.environ.get('BLACKWALL_XIP_REFERENCE_CAPTURE'), 'private capture needed')
    def test_audits_original_reference_frame_and_xip_boundary(self):
        reference = Path(os.environ['BLACKWALL_XIP_REFERENCE_CAPTURE'])
        self.assertEqual('first-frame', xip.audit_reference(
            reference, self.profile, self.components)['outcome'])


    @unittest.skipUnless(
        all(os.environ.get(key) for key in ('BLACKWALL_XIP_REFERENCE_CAPTURE', 'BLACKWALL_XIP_TEST_CAPTURE')),
        'private captures needed')
    def test_reference_and_native_capture_reject_tampered_exports_and_log(self):
        reference = xip.audit_reference(Path(os.environ['BLACKWALL_XIP_REFERENCE_CAPTURE']),
                                       self.profile, self.components)
        root = Path(os.environ['BLACKWALL_XIP_TEST_CAPTURE'])
        stock = xip.audit(root / 'stock24', self.profile, self.components, 'stock24', reference=reference)
        self.assertEqual(reference['frame_sha256'], stock['frame_sha256'])
        candidate = root / 'faceclaw38'
        args = (candidate, self.profile, self.components, 'faceclaw38')
        kwargs = dict(reference=reference, allow_initial_observer=True)
        report = xip.audit(*args, **kwargs)
        self.assertEqual('modeled-boundary', report['outcome'])
        self.assertEqual([0x80100000, 0x80700000],
                         [header['address'] for header in report['xip_diagnosis']['headers']])
        self.assertEqual({}, report['cpu_faults'])
        self.assertEqual(0x40010404, report['boundary'][0]['address'])

        original_read = Path.read_text
        for path in (candidate / 'exports' / xip.NAME, candidate / 'renode.log'):
            def corrupted(source, *read_args, **read_kwargs):
                value = original_read(source, *read_args, **read_kwargs)
                if source == path:
                    if source.name == xip.NAME:
                        payload = json.loads(value)
                        payload['reads'] = 1
                        return json.dumps(payload)
                    return value.replace(xip.RECORD, 'CORRUPTED_XIP_RECORD ')
                return value

            with self.subTest(path=path.name), patch.object(Path, 'read_text', corrupted):
                with self.assertRaises(ValueError):
                    xip.audit(*args, **kwargs)


if __name__ == '__main__':
    unittest.main()
