import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.text_widget_review import compare

@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),"optional PDF parsers")
class StoredFlagTest(unittest.TestCase):
    def test_raw_type_and_explicit_default(self):
        import pymupdf
        from pypdf import PdfReader,PdfWriter
        from pypdf.generic import NumberObject,FloatObject,NameObject
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);a=root/"approved.pdf"
            with pymupdf.open() as doc:
                page=doc.new_page(width=240,height=150)
                w=pymupdf.Widget();w.field_name="note"
                w.field_type=pymupdf.PDF_WIDGET_TYPE_TEXT
                w.rect=pymupdf.Rect(25,50,210,75);w.field_value="SYNTHETIC"
                page.add_widget(w);w=next(page.widgets())
                doc.xref_set_key(w.xref,"Ff","0")
                doc.save(a)
            paths={}
            for tag,raw in (("int","0"),("real","0.0"),("changed","1"),("omitted","null")):
                b=root/(tag+".pdf");paths[tag]=b
                out=PdfWriter(clone_from=PdfReader(a))
                widget=out.pages[0]["/Annots"][0].get_object()
                if tag=="omitted":del widget[NameObject("/Ff")]
                else:widget[NameObject("/Ff")]=FloatObject(0) if tag=="real" else NumberObject(int(raw))
                out.write(b)
                with pymupdf.open(a) as doc,pymupdf.open(b) as after:
                    self.assertEqual(doc[0].get_pixmap().samples,after[0].get_pixmap().samples)
                if tag in ("int","real"):
                    field=PdfReader(b).get_fields()["note"]
                    self.assertIs(type(field["/Ff"]),NumberObject if tag=="int" else FloatObject)
                self.assertEqual(compare(a,b,["note"],compare_flags=True)["matches"],tag!="changed")
                expected={"int":"same","real":"not_integer","changed":"changed","omitted":"absent_default"}[tag]
                before=b.read_bytes()
                result=compare(a,b,["note"],compare_stored_flags=True)
                self.assertEqual(result["fields"],[{"field":"note","status":"same","stored_flags_status":expected}])
                self.assertEqual(result["matches"],tag=="int")
                combined=compare(a,b,["note"],compare_flags=True,compare_stored_flags=True)
                self.assertEqual(combined["matches"],tag=="int")
                self.assertEqual(combined["fields"][0]["stored_flags_status"],expected)
                p=subprocess.run([sys.executable,"-B","-m","examples.text_widget_review",str(a),str(b),"--field","note","--compare-stored-flags"],capture_output=True)
                self.assertEqual(p.returncode,int(tag!="int"),p.stderr);self.assertEqual(json.loads(p.stdout),result)
                self.assertNotIn(b"SYNTHETIC",p.stdout);self.assertEqual(b.read_bytes(),before)
            for tag in ("real","omitted"):
                with self.assertRaises(ValueError):compare(paths[tag],a,["note"],compare_stored_flags=True)
            missing=root/"missing.pdf"
            with pymupdf.open() as doc:doc.new_page();doc.save(missing)
            self.assertEqual(compare(a,missing,["note"],compare_stored_flags=True)["fields"],
                             [{"field":"note","status":"missing","stored_flags_status":"missing"}])
            for flag in (-1,2**32):
                bad=root/f"bad-{flag}.pdf"
                w=PdfWriter(clone_from=PdfReader(a))
                w.pages[0]["/Annots"][0].get_object()[NameObject("/Ff")]=NumberObject(flag)
                w.write(bad)
                result=compare(a,bad,["note"],compare_stored_flags=True)
                self.assertEqual(result["fields"][0]["stored_flags_status"],"invalid_integer")
                with self.assertRaises(ValueError):compare(bad,a,["note"],compare_stored_flags=True)
