import importlib.util
from pathlib import Path
import unittest
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('iom',ROOT/'tools/iom_shared_power_model.py');iom=importlib.util.module_from_spec(spec);spec.loader.exec_module(iom)

class SharedStockTests(unittest.TestCase):
    def test_stock_model_composes_optional_shared_domain(self):
        model=(ROOT/'models/stock24/strict.cs').read_text()
        candidate=iom.compose(model)
        self.assertIn('TryWriteIomShared',candidate)
        self.assertIn('power.TryWriteIomShared(value&power.Mask,true,',candidate)
        self.assertNotIn('SharedIomGate',model)

    def test_board_enables_only_explicit_five_iom_devices(self):
        board=(ROOT/'models/faceclaw38/board.repl').read_text()
        candidate=iom.board_profile(board)
        self.assertEqual(candidate.count('sharedIomGate: true'),5)

    def test_unrecognized_model_is_rejected(self):
        with self.assertRaises(ValueError):iom.compose('unsupported model')

    def test_modified_power_class_is_rejected(self):
        model=(ROOT/'models/stock24/strict.cs').read_text()
        model=model.replace('public class BlackwallPeripheralPower', 'public class BlackwallPeripheralPower /* changed */', 1)
        with self.assertRaises(ValueError):iom.compose(model)

if __name__=='__main__':unittest.main()
