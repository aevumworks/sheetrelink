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
