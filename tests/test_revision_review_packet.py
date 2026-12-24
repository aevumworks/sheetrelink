from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest

from sheetrelink.demo import example, write_set

ROOT = Path(__file__).resolve().parents[1]


class RevisionReviewPacketTests(unittest.TestCase):
    def test_real_mixed_demo_and_no_accepted_pair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old,new = example(root)
            originals = [p.read_bytes() for p in (old,new)]
            def run(a,b,name,*flags):
                return subprocess.run([sys.executable,str(ROOT/"examples/revision_review_packet.py"),
                                       str(a),str(b),"--out",str(root/name),*flags],
                                      cwd=ROOT,capture_output=True,text=True)
            result=run(old,new,"packet","--ignore-pdf-annotations")
            self.assertEqual(result.returncode,0,result.stderr)
            data=json.loads(result.stdout)
            self.assertEqual(data["expected_accepted_pairs"],3)
            self.assertEqual(len(data["overlays"]),3)
            self.assertEqual(len(data["unresolved"]["before"]),3)
            self.assertEqual(len(data["unresolved"]["after"]),4)
            self.assertTrue(data["manual_review_required"])
            self.assertTrue((root/"packet"/data["overlay_review_pdf"]).exists())
            self.assertEqual(len(data["artifact_sha256"]),11)
            for name,digest in data["artifact_sha256"].items():
                self.assertEqual(hashlib.sha256((root/"packet"/name).read_bytes()).hexdigest(),digest)
            for r in data["overlays"]:
                overlay=json.loads((root/"packet"/r["json"]).read_text())
                self.assertEqual(overlay["manual_shift_pixels"],{"dy":0,"dx":0})
                self.assertFalse(overlay["draw_annots"])
            self.assertEqual(originals,[p.read_bytes() for p in (old,new)])
            self.assertEqual(run(old,new,"packet").returncode,2)
            blank=root/"blank.pdf";write_set(blank,[None])
            no_pair=run(blank,blank,"blank-packet")
            self.assertEqual(no_pair.returncode,1,no_pair.stderr)
            data=json.loads(no_pair.stdout)
            self.assertEqual(data["expected_accepted_pairs"],0)
            self.assertIsNone(data["overlay_review_pdf"])
            self.assertEqual(data["unresolved"]["before"],[{"page":1,"state":"blank"}])
            self.assertEqual(run(old,new,"invalid","--min-gap","0").returncode,2)
            self.assertFalse((root/"invalid").exists())

    def test_accepted_pair_with_different_dimensions_is_reported_refused(self):
        try:
            from pypdf import PdfWriter
        except ImportError:
            self.skipTest("optional PDF scaling fixture dependency")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old, new = root/"old.pdf", root/"new.pdf"
            write_set(old,[1])
            writer=PdfWriter(clone_from=old)
            writer.pages[0].scale_by(1.1)
            writer.write(new)
            out=root/"packet"
            result=subprocess.run([sys.executable,str(ROOT/"examples/revision_review_packet.py"),
                                   str(old),str(new),"--out",str(out)],cwd=ROOT,
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,1,result.stderr)
            data=json.loads(result.stdout)
            self.assertEqual(data["expected_accepted_pairs"],1)
            self.assertEqual(data["overlays"],[])
            self.assertEqual(len(data["refused"]),1)
            self.assertIn("dimensions differ",data["refused"][0]["reason"])
            self.assertIsNone(data["overlay_review_pdf"])
            self.assertTrue((out/"packet.json").exists())
