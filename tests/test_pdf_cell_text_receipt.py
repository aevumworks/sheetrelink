import io
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.pdf_cell_text_receipt import SCHEMA,load,review,sha


from examples.pdf_cell_text_replay import plan,fixture


class PlanTests(unittest.TestCase):
    def test_pin_and_nonoverlap(self):
        p=plan();self.assertEqual(len(load(p,sha(p))),3)
        data=json.loads(p);data["cells"][1]["box"][0]=100
        b=json.dumps(data).encode()
        with self.assertRaises(ValueError):load(b,sha(b))
        with self.assertRaises(ValueError):load(p,"0"*64)


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdfium2"),"optional dual readers")
class NativeCellTests(unittest.TestCase):
    def test_actual_cjk_table_and_selected_mismatch(self):
        p=plan();pin=sha(p)
        with TemporaryDirectory() as d:
            a=Path(d)/"plan.json";a.write_bytes(p);b=Path(d)/"candidate.pdf"
            for values,status in ((["8,800","11,000","1"],0),(["8,801","11,000","1"],1),(["8,800","11,000",""],1)):
                raw=fixture(values);b.write_bytes(raw)
                r=review(raw,p,pin);self.assertEqual(r["matched"],status==0)
                if status==1:self.assertEqual(sum(c["status"]=="different" for c in r["cells"]),1)
                run=subprocess.run([sys.executable,"-B","-m","examples.pdf_cell_text_receipt",str(b),str(a),"--require-plan-sha256",pin],capture_output=True)
                self.assertEqual(run.returncode,status,run.stderr);self.assertEqual(json.loads(run.stdout),r)
                self.assertEqual(b.read_bytes(),raw)
            with self.assertRaises(ValueError):review(fixture(["8,800","11,000","1"],rotate=True),p,pin)
            # Deliberately move the first approved rectangle into empty space;
            # equal overall document text must not establish cell identity.
            obj=json.loads(p);obj["cells"][0]["box"]=[5,5,60,20];q=json.dumps(obj).encode()
            self.assertFalse(review(fixture(["8,800","11,000","1"]),q,sha(q))["matched"])

    def test_interleaved_page_groups_keep_approved_order(self):
        import pymupdf as fitz
        with fitz.open() as doc:
            for p in range(3):
                page=doc.new_page(width=300,height=300)
                for i in range(5):
                    page.insert_text((15,20+i*40),str(100*p+i),fontsize=10)
            raw=doc.tobytes()
        cells=[]
        for i in range(5):
            for p in (2,0,1):
                cells.append({"id":f"{p}-{i}","page":p+1,"box":[5,5+i*40,75,35+i*40],
                              "expected":str(100*p+i) if (p,i)!=(0,3) else "999"})
        # Include a same-page consecutive pair, then revisit previous pages.
        cells[0],cells[3]=cells[3],cells[0]
        cells[1],cells[3]=cells[3],cells[1]
        plan_bytes=json.dumps({"schema":SCHEMA,"cells":cells}).encode()
        r=review(raw,plan_bytes,sha(plan_bytes))
        self.assertFalse(r["matched"])
        self.assertEqual(r["cells"],[
            {"approved_cell_ordinal":j,"status":"different" if c["expected"]=="999" else "matched"}
            for j,c in enumerate(cells)])
        cells[-1]["box"]=[5,280,75,301]
        bad=json.dumps({"schema":SCHEMA,"cells":cells}).encode()
        with self.assertRaises(ValueError):
            review(raw,bad,sha(bad))
