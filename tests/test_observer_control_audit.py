import importlib.util
from pathlib import Path
import unittest
spec = importlib.util.spec_from_file_location('audit', Path(__file__).parents[1] / 'tools/observer_control_audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class ObserverAuditTests(unittest.TestCase):
    def test_matching_runs_find_independent_main_pc(self):
        info = dict(sha256='main', boot={'sha256':'boot'}, board='stock24', model_sha256={'strict':'x'}, runtime_sha256='r', probe_sha256='p', renode_image='i', wall_seconds=60, virtual_seconds=8, rtc_effective='x', controller_profile='x', entry='boot-reset', load_address=0x438000, size=100)
        on = {'input': dict(info, entry_observer=True), 'observation': {'entry_observation': {'main_reset_hits':1}, 'samples': []}}
        off = {'input': dict(info, entry_observer=False), 'observation': {'samples': [{'pc':0x438010, 'elapsed_seconds':1.0}]}}
        result = audit.analyze(on, off)
        self.assertTrue(result['conditions_match'])
        self.assertTrue(result['observer_saw_main_reset'])
        self.assertEqual(result['observer_off_main_pc_samples'][0]['pc'], 0x438010)
        self.assertFalse(result['exact_reset_witnessed_without_observer'])

    def test_changed_inputs_are_not_comparable(self):
        base = {'input': {'sha256': 'one', 'entry_observer': True}, 'observation': {}}
        other = {'input': {'sha256':'two', 'entry_observer': False}, 'observation': {}}
        self.assertFalse(audit.analyze(base, other)['conditions_match'])

if __name__ == '__main__': unittest.main()
