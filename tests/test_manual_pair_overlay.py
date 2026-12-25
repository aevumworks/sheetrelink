from pathlib import Path
import hashlib
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from reportlab.pdfgen.canvas import Canvas

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
from hatch_overlap_replay import drawing
from manual_pair_overlay import run,verify


class ManualPairTests(unittest.TestCase):
    def test_known_hatch_pair_reuses_pixel_overlay_and_verifies_bytes(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            old,new=p/"old.pdf",p/"new.pdf"
            drawing(old,False,False)
            drawing(new,True,True)
            original=old.read_bytes(),new.read_bytes()
            out=p/"manual"
            result=run(old,new,out,1,1)
            self.assertEqual(result["pair_origin"],"reviewer_declared")
            self.assertTrue(result["manual_review_required"])
            self.assertEqual(result["manual_shift_pixels"],{"dy":0,"dx":0})
            self.assertGreater(result["color_counts"]["new_only"],0)
            self.assertEqual(verify(old,new,out),[])
            self.assertEqual((old.read_bytes(),new.read_bytes()),original)
            receipt=json.loads((out/"receipt.json").read_text())
            for role,path in (("before",old),("after",new),
                              ("manual-overlay.png",out/"manual-overlay.png"),
                              ("manual-overlay.json",out/"manual-overlay.json")):
                self.assertEqual(receipt["sha256"][role],hashlib.sha256(path.read_bytes()).hexdigest())
            meta=out/"manual-overlay.json"
            meta.write_text(meta.read_text()+"\n",encoding="utf-8")
            self.assertEqual(verify(old,new,out),["manual-overlay.json"])
            self.assertEqual(verify(new,old,out),["before","after","manual-overlay.json"])
            png=out/"manual-overlay.png"
            png.write_bytes(png.read_bytes()+b"changed")
            self.assertEqual(verify(old,new,out),["manual-overlay.png","manual-overlay.json"])
            with self.assertRaises(ValueError): run(old,new,out,1,1)

    def test_explicit_nonordinal_selection_and_refusals(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            old,new=p/"old.pdf",p/"new.pdf"
            for path,labels,size in ((old,["A"],(200,100)),(new,["B","A"],(200,100))):
                c=Canvas(str(path),pagesize=size,invariant=True)
                for label in labels:
                    c.drawString(30,60,label);c.showPage()
                c.save()
            out=p/"chosen"
            r=run(old,new,out,1,2)
            self.assertEqual([r["before_page"],r["after_page"]],[1,2])
            self.assertEqual(r["color_counts"]["old_only"]+r["color_counts"]["new_only"],0)
            with self.assertRaises(ValueError):run(old,new,p/"bad-page",1,3)
            with self.assertRaises(ValueError):run(old,new,p/"bad-rotation",1,2,rotation=90)
            self.assertFalse((p/"bad-page").exists())
            self.assertFalse((p/"bad-rotation").exists())
            proc=subprocess.run([sys.executable,str(ROOT/"examples/manual_pair_overlay.py"),
                                 "verify",str(old),str(new),"--out",str(out)],
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
