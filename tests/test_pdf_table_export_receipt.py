import json
import unittest
import subprocess
import sys
from pathlib import Path
import tempfile
from examples.pdf_table_export_receipt import review,sha

def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True).encode()

class PDFTableExportTests(unittest.TestCase):
    def test_independent_literal_grid(self):
        pdf=b"%PDF-fictional-source";plan={"pdf_sha256":sha(pdf),"rows":[["ID","Description","Amount"],["0007","VALUE قيمة","12.34"]]}
        raw=enc(plan);pin=sha(raw)
        self.assertTrue(review(pdf,raw,raw,pin)["matched"])
        wrong=dict(plan,rows=[plan["rows"][0],["0007","VALUE ةميق","12.34"]])
        self.assertEqual(review(pdf,raw,enc(wrong),pin)["different_cells"],[{"row":2,"column":2}])
        wrong["rows"][1][0]="7";self.assertFalse(review(pdf,raw,enc(wrong),pin)["matched"])
        swapped=dict(plan,rows=[row[::-1] for row in plan["rows"]])
        self.assertFalse(review(pdf,raw,enc(swapped),pin)["matched"])
        self.assertFalse(review(pdf,raw,enc(dict(plan,rows=plan["rows"][:1])),pin)["shape_matched"])
        self.assertFalse(review(pdf,raw,enc(dict(plan,pdf_sha256="0"*64)),pin)["source_matched"])
        with self.assertRaises(ValueError):review(pdf+b"x",raw,raw,pin)
        with self.assertRaises(ValueError):review(pdf,raw,raw,"0"*64)
        with self.assertRaises(ValueError):review(pdf,raw,enc(dict(plan,rows=[["7",12.34]])),pin)


    def test_cli_literal_grid(self):
        pdf=b"%PDF-fictional";plan={"pdf_sha256":sha(pdf),"rows":[["0007","قيمة"]]}
        raw=enc(plan)
        with tempfile.TemporaryDirectory() as d:
            a,b,c=[Path(d)/name for name in ("pdf","approved","observed")]
            a.write_bytes(pdf);b.write_bytes(raw);c.write_bytes(raw)
            cmd=[sys.executable,"-S","-B","-m","examples.pdf_table_export_receipt",str(a),str(b),str(c),
                 "--require-approved-sha256",sha(raw)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            c.write_bytes(enc(dict(plan,rows=[["0007","ةميق"]])))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            c.write_bytes(b'{"rows":[],"rows":[]}')
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
