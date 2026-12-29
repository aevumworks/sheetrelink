import unittest
from examples.pdf_cell_reader_agreement import compare

class ReaderAgreementTests(unittest.TestCase):
    def test_agreement_is_not_truth(self):
        actual=compare([["a"]*5],[["a","a","b","b","b"]],[["a","b","a","b","c"]])
        self.assertFalse(actual["matched"])
        self.assertEqual(list(actual["counts"].values()),[1]*5)
        self.assertEqual(len(actual["different_cells"]),4)
        self.assertTrue(compare([["a"]],[["a"]],[["a"]])["matched"])
        with self.assertRaises(ValueError):compare([["a"]],[[]],[["a"]])
