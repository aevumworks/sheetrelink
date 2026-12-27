import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.page_label_review import inventory,compare


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional native PDF readers")
class PageLabelTests(unittest.TestCase):
    def test_native_same_pages_label_loss_and_parser_disagreement(self):
        import pymupdf
        from pypdf import PdfReader,PdfWriter
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);plain=root/"plain.pdf"
            with pymupdf.open() as doc:
                for i in range(5):
                    doc.new_page(width=144,height=144).insert_text((20,40),"PAGE "+str(i+1))
                doc.save(plain)
            def make(name,ranges):
                writer=PdfWriter(clone_from=plain)
                for begin,end,style,prefix,start in ranges:
                    writer.set_page_label(begin,end,style=style,prefix=prefix,start=start)
                out=root/(name+".pdf");writer.write(out);return out
            numeric=make("numeric",[(0,4,"/D","",1)])
            approved=make("approved",[(0,1,"/r","",1),(2,3,"/D","",1),(4,4,"/D","APP-",1)])
            same=make("same",[(0,0,"/r","",1),(1,1,"/r","",2),(2,3,"/D","",1),(4,4,"/D","APP-",1)])
            shifted=make("shifted",[(0,1,"/r","",1),(2,3,"/D","",2),(4,4,"/D","APP-",1)])
            duplicate=make("duplicate",[(0,1,"/D","",1),(2,4,"/D","",1)])
            chinese=make("chinese",[(0,1,"/r","",1),(2,3,"/D","",1),(4,4,"/D","附-",1)])
            files=(plain,numeric,approved,same,shifted,duplicate,chinese)
            before={f:f.read_bytes() for f in files}
            with pymupdf.open(plain) as doc:
                pixels=[p.get_pixmap().samples for p in doc]
            for f in files:
                with pymupdf.open(f) as doc:
                    self.assertEqual([p.get_pixmap().samples for p in doc],pixels)
            self.assertEqual(inventory(approved)["labels"],["i","ii","1","2","APP-1"])
            self.assertEqual(inventory(plain)["native_disagreement_ordinals"],[1,2,3,4,5])
            self.assertEqual(compare(approved,same)["status"],"matches")
            self.assertEqual(compare(approved,shifted)["changed_physical_pages"],[3,4])
            self.assertEqual(compare(numeric,plain)["status"],"different")
            self.assertEqual(inventory(duplicate)["duplicate_groups"],2)
            self.assertEqual(compare(duplicate,duplicate)["status"],"matches")
            self.assertEqual(compare(duplicate,duplicate,True)["status"],"different")
            self.assertEqual(PdfReader(chinese).page_labels[-1],"附-1")
            with pymupdf.open(chinese) as doc:
                observed=doc[-1].get_label()
                raw=doc.xref_get_key(doc.pdf_catalog(),"PageLabels/Nums")[1]
                self.assertIn("<FEFF9644002D>",raw.upper())  # explicit UTF-16BE string
            self.assertEqual(observed,"<FEFF9644002D>1")
            self.assertEqual(inventory(chinese)["native_disagreement_ordinals"],[5])
            self.assertEqual(compare(approved,chinese)["status"],"unavailable")
            self.assertEqual(compare(chinese,chinese)["status"],"unavailable")
            for ref,cand,extra,code in ((approved,same,[],0),(approved,shifted,[],1),
                                       (numeric,plain,[],1),(duplicate,duplicate,["--require-unique"],1),
                                       (approved,chinese,[],2),(plain,plain,[],2)):
                cmd=[sys.executable,"-B","-m","examples.page_label_review",str(ref),str(cand),*extra]
                p=subprocess.run(cmd,capture_output=True,timeout=20)
                self.assertEqual(p.returncode,code,p.stderr)
                self.assertNotIn(b"APP-",p.stdout+p.stderr)
                self.assertEqual(json.loads(p.stdout),compare(ref,cand,bool(extra)))
            self.assertEqual(before,{f:f.read_bytes() for f in files})
            print(json.dumps({"pymupdf":pymupdf.VersionBind,"chinese_pypdf":PdfReader(chinese).page_labels[-1],
                              "chinese_pymupdf":observed,"identical_native_page_rasters":len(files)*5},
                             ensure_ascii=True))
