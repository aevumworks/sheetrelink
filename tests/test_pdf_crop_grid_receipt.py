import json
from pathlib import Path
import unittest
from examples.pdf_crop_grid_receipt import review

class CropGridReceiptTests(unittest.TestCase):
    def test_intended_blank_is_not_phantom(self):
        expected=[["A",""],["B","C"]]
        crop=(0,0,20,20)
        self.assertTrue(review(expected,[expected],crop,[(0,0,20,0)])["accepted"])
        observed=[[["A","",""],["B","C",""]]]
        self.assertFalse(review(expected,observed,crop,[])["exact_cell_grid"])
    def test_same_count_wrong_order(self):
        self.assertFalse(review([["A","B"]],[[["B","A"]]],(0,0,10,10),[])["accepted"])
    def test_edge_bounds_independent_of_text(self):
        expected=[["A","B"]]
        r=review(expected,[expected],(0,0,10,10),[(0,0,11,0),(5,5,5,10)])
        self.assertTrue(r["exact_cell_grid"])
        self.assertEqual(r["escaped_edges"],1)
        self.assertFalse(r["accepted"])
        for edge in [(1,2,0,2),(0,0,float("nan"),5)]:
            with self.assertRaises(ValueError): review(expected,[expected],(0,0,10,10),[edge])
    def test_archived_native_runs(self):
        for version,tag in (("0.11.9","0119"),("0.11.11","01111")):
            d=json.loads((Path(__file__).resolve().parents[1]/"examples"/f"pdf-crop-grid-{tag}.json").read_text())
            self.assertEqual(d["pdfplumber"],version)
            for name in ("lines","redrawn"):
                self.assertEqual(d["results"][name]["accepted"],150)
                self.assertEqual(d["results"][name]["cases_with_escaped_edges"],0)
            self.assertEqual(d["results"]["connected"]["accepted"],4)
            self.assertEqual(d["results"]["connected"]["cases_with_escaped_edges"],146)
            self.assertEqual(d["results"]["connected"]["cases"],150)
            self.assertTrue(all(not x["receipt"]["accepted"] for x in d["examples"]))
