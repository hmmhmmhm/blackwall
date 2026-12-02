import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_fixture_provenance import audit, board_field


class FixtureProvenanceTests(unittest.TestCase):
    def test_compares_without_returning_fixture_bytes(self):
        command = bytes(36)
        reply = bytes([1]) * 23
        packed = (command + reply) * 32
        board = 'aesInitializationHex: "' + packed.hex() + '"\nadvertisingInitializationHex: "0102"\n'
        data = {'cases': [{'case': 'sample', 'pairs': [{'command': command.hex(), 'reply': reply.hex()}] * 32}]}
        result = audit(board, data, 'advertisingInitializationHex: "0102"\n')
        self.assertTrue(result['aes']['cases']['sample']['matches_private_reference'])
        self.assertTrue(result['advertising']['matches_private_reference'])
        self.assertNotIn(packed.hex(), repr(result))

    def test_rejects_a_malformed_duplicate_even_when_another_value_is_valid(self):
        with self.assertRaises(ValueError):
            board_field('x: "00"\nx: "zz"\n', 'x')

    def test_rejects_ambiguous_or_missing_fields(self):
        with self.assertRaises(ValueError):
            board_field('x: "00"\nx: "00"\n', 'x')
        with self.assertRaises(ValueError):
            board_field('', 'x')


if __name__ == '__main__':
    unittest.main()
