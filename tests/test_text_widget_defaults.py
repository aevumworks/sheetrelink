import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.text_widget_review import compare


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional PDF parsers")
class DefaultValueTest(unittest.TestCase):
    def test_pixel_identical_fields_reset_to_different_values(self):
        import pymupdf as fitz
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import NameObject, TextStringObject
        with tempfile.TemporaryDirectory() as t:
            root = Path(t); ref = root/"approved.pdf"
            with fitz.open() as d:
                p = d.new_page(width=240, height=150)
                w = fitz.Widget(); w.field_name = "quantity"
                w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
                w.rect = fitz.Rect(25, 50, 210, 75); w.field_value = "20"
                p.add_widget(w); w = next(p.widgets())
                d.xref_set_key(w.xref, "DV", "(10)")
                d.save(ref)
            cases = [
                ("same", "10", "same", "10"),
                ("changed", "99", "changed", "99"),
                ("absent", None, "absent", ""),
                ("empty", "", "changed", ""),
            ]
            for name, default, state, reset in cases:
                b = root/(name+".pdf")
                out = PdfWriter(clone_from=PdfReader(ref))
                w = out.pages[0]["/Annots"][0].get_object()
                if default is None:
                    del w[NameObject("/DV")]
                else:
                    w[NameObject("/DV")] = TextStringObject(default)
                out.write(b)
                before = b.read_bytes()
                with fitz.open(ref) as d, fitz.open(b) as after:
                    p = after[0]; w = next(p.widgets())
                    self.assertEqual(w.field_value, "20")
                    self.assertEqual(p.get_pixmap().samples, d[0].get_pixmap().samples)
                    # Mutate only this synthetic in-memory control, never save.
                    w.reset()
                    self.assertEqual(next(after[0].widgets()).field_value, reset)
                self.assertTrue(compare(ref, b, ["quantity"])["matches"])
                result = compare(ref, b, ["quantity"], compare_defaults=True)
                self.assertEqual(result["fields"], [{"field":"quantity","status":"same","default_status":state}])
                self.assertEqual(result["matches"], name == "same")
                proc = subprocess.run([sys.executable, "-B", "-m", "examples.text_widget_review",
                                       str(ref), str(b), "--field", "quantity", "--compare-defaults"],
                                      capture_output=True, timeout=20)
                self.assertEqual(proc.returncode, int(name != "same"), proc.stderr)
                self.assertEqual(json.loads(proc.stdout), result)
                self.assertEqual(b.read_bytes(), before)
                self.assertEqual(compare(ref,b,["quantity"],compare_defaults=True,compare_flags=True)["matches"],name=="same")
                if default is None:
                    with self.assertRaises(ValueError):
                        compare(b, ref, ["quantity"], compare_defaults=True)
            bad = root/"unsupported.pdf"
            out=PdfWriter(clone_from=PdfReader(ref))
            out.pages[0]["/Annots"][0].get_object()[NameObject("/DV")]=NameObject("/NotText")
            out.write(bad)
            result=compare(ref,bad,["quantity"],compare_defaults=True)
            self.assertEqual(result["fields"][0]["default_status"],"not_direct_text")
            self.assertFalse(result["matches"])
            with self.assertRaises(ValueError):compare(bad,ref,["quantity"],compare_defaults=True)
            # Exercise ordinary writer operations, not only changed declarations.
            for method in ("fitz_insert", "fitz_update", "pypdf_append"):
                b = root/(method+".pdf")
                if method == "fitz_insert":
                    with fitz.open() as d, fitz.open(ref) as source:
                        d.insert_pdf(source); d.save(b)
                elif method == "fitz_update":
                    with fitz.open(ref) as d:
                        p = d[0]; w = next(p.widgets()); w.field_value = "20"; w.update(); d.save(b)
                else:
                    out = PdfWriter(); out.append(ref); out.write(b)
                self.assertTrue(compare(ref, b, ["quantity"], compare_defaults=True)["matches"])
