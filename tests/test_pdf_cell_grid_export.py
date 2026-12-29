import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.pdf_cell_grid_export import plan_grid,verify_output,enc
from examples.pdf_table_export_receipt import sha

ROOT=Path(__file__).resolve().parents[1]/"examples"/"bilingual-table"
class CellGridTests(unittest.TestCase):
    def setUp(self):
        self.pdf=(ROOT/"ltr.pdf").read_bytes()
        self.plan=(ROOT/"ltr-grid.json").read_bytes()
        self.pin=sha(self.plan)
    def test_bad_geometry_and_source_pin(self):
        for change in ("overlap","wrong_width","zero_area","bad_trim"):
            x=json.loads(self.plan)
            if change=="overlap":x["boxes"][0][1]=x["boxes"][0][0]
            elif change=="wrong_width":x["boxes"][0].pop()
            elif change=="zero_area":x["boxes"][0][0][2]=x["boxes"][0][0][0]
            else:x["trim"]="guess"
            raw=enc(x)
            with self.assertRaises(ValueError):plan_grid(self.pdf,raw,sha(raw))
        with self.assertRaises(ValueError):plan_grid(self.pdf+b"x",self.plan,self.pin)
    def test_literal_json_receiver_without_native_engine(self):
        p=json.loads(self.plan)
        output=enc({"pdf_sha256":p["pdf_sha256"],"rows":p["rows"]})
        self.assertTrue(verify_output(self.pdf,self.plan,self.pin,output,"json")["matched"])
        p["rows"][1][0]="1"
        self.assertFalse(verify_output(self.pdf,self.plan,self.pin,enc({"pdf_sha256":p["pdf_sha256"],"rows":p["rows"]}),"json")["matched"])
