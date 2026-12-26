import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.page_attachment_review import compare


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional PDF attachment fixture dependencies")
class PageAttachmentReviewTests(unittest.TestCase):
    def test_native_annotation_attachment_position_payload_and_multiplicity(self):
        import pymupdf
        from pypdf import PdfReader
        with TemporaryDirectory() as tmp:
            root=Path(tmp); paths={}; expected={}
            for name,rows in (("approved",[(0,b"{}")]),("same",[(0,b"{}")]),
                              ("changed",[(0,b"[]")]),("moved",[(1,b"{}")]),
                              ("missing",[]),("duplicate",[(0,b"{}"),(0,b"{}")])):
                path=root/(name+".pdf");paths[name]=path;expected[name]=rows
                with pymupdf.open() as d:
                    for i in range(2):
                        page=d.new_page(width=200,height=150)
                        page.insert_text((25,30),f"SYNTHETIC PAGE {i+1}")
                        page.draw_rect(pymupdf.Rect(20,40,180,130),width=2)
                    for i, payload in rows:
                        page=d[i];page.add_file_annot((40,50),payload,"evidence.json")
                    d.save(path)
                r=PdfReader(path)
                observed=[]
                for index,page in enumerate(r.pages):
                    for link in page.get("/Annots",[]):
                        annot=link.get_object()
                        if annot["/Subtype"]=="/FileAttachment":
                            observed.append((index,annot["/FS"]["/EF"]["/F"].get_data()))
                self.assertEqual(rows,observed)
                self.assertEqual(len(r.attachments),0)
            source={n:p.read_bytes() for n,p in paths.items()}
            with pymupdf.open(paths["approved"]) as d:
                base=[p.get_pixmap(annots=False).samples for p in d]
                annotated=[p.get_pixmap().samples for p in d]
            for n,path in paths.items():
                with pymupdf.open(path) as d:
                    self.assertEqual(base,[p.get_pixmap(annots=False).samples for p in d])
                    self.assertEqual(d.embfile_names(),[])
                    if n in ("same","changed"):
                        self.assertEqual(annotated,[p.get_pixmap().samples for p in d])
            for n,code,missing,extra in (("same",0,0,0),("changed",1,1,1),("moved",1,1,1),
                                         ("missing",1,1,0),("duplicate",1,0,1)):
                proc=subprocess.run([sys.executable,"-m","examples.page_attachment_review",
                                     str(paths["approved"]),str(paths[n])],capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                r=json.loads(proc.stdout)
                self.assertEqual(r,compare(paths["approved"],paths[n]))
                self.assertEqual(sum(x["count"] for x in r["missing"]),missing)
                self.assertEqual(sum(x["count"] for x in r["unexpected"]),extra)
                if n=="moved":
                    self.assertEqual(r["missing"][0]["page"],1)
                    self.assertEqual(r["unexpected"][0]["page"],2)
                    self.assertEqual(r["missing"][0]["sha256"],r["unexpected"][0]["sha256"])
                if n=="changed":
                    self.assertEqual(r["unexpected"][0]["sha256"],hashlib.sha256(b"[]").hexdigest())
            self.assertEqual(source,{n:p.read_bytes() for n,p in paths.items()})
            bad=root/"bad.pdf";bad.write_bytes(b"not a pdf")
            proc=subprocess.run([sys.executable,"-m","examples.page_attachment_review",str(paths["approved"]),str(bad)],capture_output=True)
            self.assertEqual(proc.returncode,2)


if __name__=="__main__":unittest.main()
