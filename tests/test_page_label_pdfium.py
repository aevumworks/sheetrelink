import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.page_label_review import compare,inventory


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("pymupdf","pypdf","pypdfium2")),
                     "optional three native PDF readers")
class PDFiumLabelTests(unittest.TestCase):
    def test_native_unicode_and_literal_hex_are_distinct(self):
        import pymupdf
        import pypdfium2
        from pypdf import PdfWriter,PdfReader
        pair="pypdf-pdfium"
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            fixtures={"han":"附-","emoji":"🐋-","accent":"é-","literal":"<FEFF9644002D>","ascii":"APP-"}
            def make(name,prefix,start=1):
                p=root/(name+".pdf");w=PdfWriter()
                for _ in range(3):w.add_blank_page(72,72)
                if prefix is not None:w.set_page_label(0,2,style="/D",prefix=prefix,start=start)
                w.write(p);return p
            files={k:make(k,v) for k,v in fixtures.items()}
            files["absent"]=make("absent",None)
            files["changed"]=make("changed","附-",2)
            before={k:v.read_bytes() for k,v in files.items()}
            for name,prefix in fixtures.items():
                p=files[name];expected=[prefix+str(i) for i in range(1,4)]
                self.assertEqual(PdfReader(p).page_labels,expected)
                with pypdfium2.PdfDocument(p) as pdf:
                    self.assertEqual([pdf.get_page_label(i) for i in range(3)],expected)
                result=inventory(p,pair)
                self.assertEqual(result["labels"],expected)
                self.assertEqual(result["native_disagreement_ordinals"],[])
                self.assertEqual(compare(p,p,reader_pair=pair)["status"],"matches")
                if name in ("han","emoji","accent"):
                    self.assertEqual(result["pymupdf_disagreement_ordinals"],[1,2,3])
                    self.assertEqual(compare(p,p)["status"],"unavailable")
            def mupdf_labels(p):
                with pymupdf.open(p) as doc:return [page.get_label() for page in doc]
            # The two different PDF strings collapse to the same projection.
            self.assertEqual(mupdf_labels(files["han"]),mupdf_labels(files["literal"]))
            self.assertNotEqual(PdfReader(files["han"]).page_labels,PdfReader(files["literal"]).page_labels)
            self.assertEqual(compare(files["han"],files["literal"],reader_pair=pair)["changed_physical_pages"],[1,2,3])
            self.assertEqual(compare(files["han"],files["changed"],reader_pair=pair)["status"],"different")
            self.assertEqual(compare(files["han"],files["absent"],reader_pair=pair)["status"],"different")
            for candidate,code in (("han",0),("literal",1),("changed",1),("absent",1)):
                cmd=[sys.executable,"-B","-m","examples.page_label_review",str(files["han"]),
                     str(files[candidate]),"--reader-pair",pair]
                result=subprocess.run(cmd,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,code,result.stderr)
                self.assertEqual(json.loads(result.stdout),compare(files["han"],files[candidate],reader_pair=pair))
                self.assertNotIn(b"FEFF9644002D",result.stdout+result.stderr)
            self.assertEqual(before,{k:v.read_bytes() for k,v in files.items()})
            print(json.dumps({"pdfium":str(pypdfium2.PYPDFIUM_INFO),"candidate_controls":len(files),
                              "pypdf_pdfium_agreement_on_explicit_prefixes":len(fixtures)*3,
                              "mupdf_han_literal_collision":True}))
