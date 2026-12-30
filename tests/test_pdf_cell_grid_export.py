import json
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.pdf_cell_grid_export import plan_grid,verify_output,enc,extract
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
    @unittest.skipUnless(importlib.util.find_spec("pymupdf"),"optional native reader")
    def test_native_shared_textpage_keeps_cell_values(self):
        import pymupdf
        with pymupdf.open() as doc:
            page=doc.new_page(width=600,height=300)
            boxes=[];rows=[]
            for i in range(10):
                line=[];row=[]
                for j in range(10):
                    x=60*j;y=30*i
                    value=f"{i:02d}-{j:02d}" if (i+j)%7 else ""
                    if value:page.insert_text((x+3,y+12),value,fontsize=8)
                    line.append([x,y,x+60,y+30]);row.append(value)
                boxes.append(line);rows.append(row)
            pdf=doc.tobytes()
        with pymupdf.open(stream=pdf,filetype="pdf") as doc:
            separate=[[doc[0].get_textbox(pymupdf.Rect(*box)) for box in line]
                      for line in boxes]
        self.assertEqual(separate,rows)
        for trim in ("none","ascii_edges"):
            plan=enc(dict(pdf_sha256=sha(pdf),rows=rows,page=1,boxes=boxes,trim=trim))
            output,result=extract(pdf,plan,sha(plan))
            self.assertEqual(json.loads(output)["rows"],separate)
            self.assertTrue(result["matched"])
        wrong=json.loads(plan);wrong["rows"][-1][-1]="different"
        raw=enc(wrong)
        _,result=extract(pdf,raw,sha(raw))
        self.assertEqual(result["different_cells"],[{"row":10,"column":10}])
