import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from examples.text_widget_review import compare
from sheetrelink.documents import read_pdf


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional PDF widget fixture dependencies")
class TextWidgetReviewTests(unittest.TestCase):
    def test_native_form_value_and_appearance_are_separate(self):
        import pymupdf
        import pypdfium2
        from pypdf import PdfReader
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            a,b,c,d=(p/x for x in ("approved.pdf","stale.pdf","updated.pdf","missing.pdf"))
            with pymupdf.open() as doc:
                page=doc.new_page(width=240,height=150)
                page.insert_text((15,25),"SYNTHETIC FORM")
                w=pymupdf.Widget();w.field_name="note";w.field_type=pymupdf.PDF_WIDGET_TYPE_TEXT
                w.rect=pymupdf.Rect(25,50,210,75);w.field_value="OLD"
                page.add_widget(w);doc.save(a)
            with pymupdf.open(a) as doc:
                page=doc[0];w=next(page.widgets())
                # Deliberately change /V only, retaining the existing appearance.
                doc.xref_set_key(w.xref,"V","(NEW)");doc.save(b)
            with pymupdf.open(a) as doc:
                page=doc[0];w=next(page.widgets())
                w.field_value="NEW";w.update();doc.save(c)
            with pymupdf.open(a) as doc:
                page=doc[0];w=next(page.widgets())
                page.delete_widget(w);doc.save(d)
            snapshots={x:x.read_bytes() for x in (a,b,c,d)}
            self.assertEqual([PdfReader(x).get_fields()["note"]["/V"] for x in (a,b,c)],["OLD","NEW","NEW"])
            def mupdf_pixels(path):
                with pymupdf.open(path) as doc:
                    return doc[0].get_pixmap().samples
            def pdfium_forms_pixels(path):
                with pypdfium2.PdfDocument(path) as doc:
                    doc.init_forms()
                    page=doc[0];bitmap=page.render(may_draw_forms=True)
                    try:return bitmap.to_numpy().tobytes()
                    finally:bitmap.close();page.close()
            for render in (mupdf_pixels,pdfium_forms_pixels):
                self.assertEqual(render(a),render(b))
                self.assertNotEqual(render(a),render(c))
            am,av=read_pdf(a)
            for path in (b,c):
                m,v=read_pdf(path)
                self.assertTrue(np.array_equal(am[0],m[0]))
                self.assertTrue(np.array_equal(av[0],v[0]))
            for path,code,status in ((a,0,"same"),(b,1,"changed"),(c,1,"changed"),(d,1,"missing")):
                proc=subprocess.run([sys.executable,"-m","examples.text_widget_review",str(a),str(path),
                                     "--field","note"],capture_output=True,text=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                self.assertNotIn("OLD",proc.stdout);self.assertNotIn("NEW",proc.stdout)
                report=json.loads(proc.stdout)
                self.assertEqual(report,compare(a,path,["note"]))
                self.assertEqual(report["fields"],[{"field":"note","status":status}])
            proc=subprocess.run([sys.executable,"-m","examples.text_widget_review",str(a),str(b),
                                 "--field","absent"],capture_output=True,text=True)
            self.assertEqual(proc.returncode,2,proc.stderr)
            self.assertEqual(snapshots,{x:x.read_bytes() for x in snapshots})

    def test_native_field_flags_are_independent_of_value_and_appearance(self):
        import pymupdf
        from pypdf import PdfReader
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            a=p/"approved.pdf"
            with pymupdf.open() as doc:
                page=doc.new_page(width=240,height=150)
                w=pymupdf.Widget();w.field_name="note"
                w.field_type=pymupdf.PDF_WIDGET_TYPE_TEXT
                w.rect=pymupdf.Rect(25,50,210,75);w.field_value="INVENTED"
                page.add_widget(w);doc.save(a)
            with pymupdf.open(a) as doc:
                reference_pixels=doc[0].get_pixmap().samples
            for flags in (0,1,2,4,7):
                b=p/f"flags-{flags}.pdf"
                with pymupdf.open(a) as doc:
                    page=doc[0];w=next(page.widgets())
                    doc.xref_set_key(w.xref,"Ff",str(flags));doc.save(b)
                with pymupdf.open(b) as doc:
                    self.assertEqual(doc[0].get_pixmap().samples,reference_pixels)
                    page=doc[0];self.assertEqual(next(page.widgets()).field_flags,flags)
                field=PdfReader(b).get_fields()["note"]
                self.assertEqual((field["/V"],field["/Ff"]),("INVENTED",flags))
                snapshot=(a.read_bytes(),b.read_bytes())
                self.assertTrue(compare(a,b,["note"])["matches"])
                proc=subprocess.run([sys.executable,"-m","examples.text_widget_review",str(a),str(b),
                                     "--field","note","--compare-flags"],capture_output=True,text=True)
                self.assertEqual(proc.returncode,int(flags!=0),proc.stderr)
                self.assertNotIn("INVENTED",proc.stdout)
                report=json.loads(proc.stdout)
                self.assertEqual(report,compare(a,b,["note"],compare_flags=True))
                self.assertEqual(report["fields"],[{"field":"note","status":"same",
                    "flags_status":"changed" if flags else "same"}])
                self.assertEqual(snapshot,(a.read_bytes(),b.read_bytes()))
            # A value change is still reported independently of a flags change.
            c=p/"both.pdf"
            with pymupdf.open(a) as doc:
                page=doc[0];w=next(page.widgets())
                doc.xref_set_key(w.xref,"Ff","1")
                doc.xref_set_key(w.xref,"V","(OTHER)");doc.save(c)
            self.assertEqual(compare(a,c,["note"],compare_flags=True)["fields"],
                             [{"field":"note","status":"changed","flags_status":"changed"}])
