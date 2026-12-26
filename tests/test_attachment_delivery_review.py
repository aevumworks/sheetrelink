import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.attachment_delivery_review import compare,snapshot,MAX_FILE


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional native PDF fixture dependencies")
class AttachmentDeliveryReviewTests(unittest.TestCase):
    def test_native_independent_attachment_scopes(self):
        import pymupdf
        from pypdf import PdfReader
        with TemporaryDirectory() as td:
            root=Path(td); paths={}
            for name,catalog,page,extra,count in (("approved",b"{}",b"[]",False,2),
                                                   ("same",b"{}",b"[]",False,2),
                                                   ("catalog",b"[]",b"[]",False,2),
                                                   ("page",b"{}",b"{}",False,2),
                                                   ("relocated",None,b"[]",True,2),
                                                   ("page_unavailable",b"[]",b"[]",False,257)):
                p=root/(name+".pdf");paths[name]=p
                with pymupdf.open() as d:
                    for i in range(count):
                        sheet=d.new_page(width=200,height=150)
                        sheet.insert_text((20,30),f"PAGE {i+1}")
                    if catalog is not None:
                        d.embfile_add("catalog-data",catalog,filename="catalog.json")
                    if page is not None:
                        d[0].add_file_annot((40,50),page,"page.json")
                    if extra:
                        d[1].add_file_annot((40,50),b"{}","catalog.json")
                    d.save(p)
                r=PdfReader(p)
                self.assertEqual(r.attachments.get("catalog-data"),[catalog] if catalog is not None else None)
                self.assertEqual(r.pages[0]["/Annots"][0].get_object()["/FS"]["/EF"]["/F"].get_data(),page)
            source={n:p.read_bytes() for n,p in paths.items()}
            with pymupdf.open(paths["approved"]) as d:
                base=[p.get_pixmap(annots=False).samples for p in d]
            for n in ("same","catalog","page","relocated","page_unavailable"):
                with pymupdf.open(paths[n]) as d:
                    self.assertEqual(base,[d[i].get_pixmap(annots=False).samples for i in range(2)])
            for n,code,states in (("same",0,("match","match")),("catalog",1,("different","match")),
                                  ("page",1,("match","different")),("relocated",1,("different","different")),
                                  ("page_unavailable",2,("different","unavailable"))):
                proc=subprocess.run([sys.executable,"-m","examples.attachment_delivery_review",
                                     str(paths["approved"]),str(paths[n]),"--check","catalog","--check","page"],
                                    capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                r=json.loads(proc.stdout)
                self.assertEqual((r["checks"]["catalog"]["status"],r["checks"]["page"]["status"]),states)
                self.assertIs(r["matches"],None if code==2 else code==0)
                self.assertEqual(r["before_sha256"],hashlib.sha256(source["approved"]).hexdigest())
                self.assertEqual(r["after_sha256"],hashlib.sha256(source[n]).hexdigest())
                self.assertEqual(r["not_checked"],[])
            r,code=compare(paths["approved"],paths["catalog"],["page"])
            self.assertEqual(code,0);self.assertEqual(r["not_checked"],["catalog"])
            self.assertEqual(source,{n:p.read_bytes() for n,p in paths.items()})
            for checks in ([],["catalog","catalog"],["unknown"]):
                with self.assertRaises(ValueError):compare(paths["approved"],paths["same"],checks)

    def test_snapshot_budget(self):
        with TemporaryDirectory() as td:
            root=Path(td);p=root/"file";out=root/"copy"
            p.write_bytes(b"fixture")
            self.assertEqual(snapshot(p,out),hashlib.sha256(b"fixture").hexdigest())
            with p.open("wb") as f:f.truncate(MAX_FILE+1)
            with self.assertRaises(ValueError):snapshot(p,root/"bad")
            self.assertFalse((root/"bad").exists())


if __name__=="__main__":unittest.main()
