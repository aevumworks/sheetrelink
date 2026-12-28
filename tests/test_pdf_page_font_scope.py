import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfWriter
from pypdf.errors import PyPdfError
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject, NullObject
from examples.pdf_page_font_scope import audit


def synthetic(mode):
    w=PdfWriter()
    p=w.add_blank_page(120,120)
    content=DecodedStreamObject()
    content.set_data(b"BT /Demo 12 Tf (TEST) Tj ET")
    p[NameObject("/Contents")]=w._add_object(content)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),
                           NameObject("/Subtype"):NameObject("/Type1"),
                           NameObject("/BaseFont"):NameObject("/Helvetica")})
    fonts=DictionaryObject()
    if mode not in ("missing",):
        fonts[NameObject("/Demo")]=NullObject() if mode=="null" else w._add_object(font)
    resources=DictionaryObject({NameObject("/Font"):fonts})
    if mode=="inherited":
        p.pop(NameObject("/Resources"),None)
        p["/Parent"][NameObject("/Resources")]=resources
    else:
        p[NameObject("/Resources")]=resources
    f=io.BytesIO()
    w.write(f)
    return f.getvalue()


class PageFontScopeTests(unittest.TestCase):
    def test_effective_scope_and_null_target(self):
        for mode in ("own","inherited","missing","null"):
            with self.subTest(mode=mode):
                r=audit(synthetic(mode))
                self.assertEqual(r["page_font_selections"],1)
                self.assertEqual(r["accepted"],mode in ("own","inherited"))
        with self.assertRaises((ValueError, PyPdfError)):
            audit(b"not a pdf")

    def test_cli_is_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"检查.pdf"
            cmd=[sys.executable,"-B","-m","examples.pdf_page_font_scope",str(p)]
            for mode,code in (("own",0),("missing",1)):
                data=synthetic(mode)
                p.write_bytes(data)
                r=subprocess.run(cmd,capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(json.loads(r.stdout)["accepted"],code==0)
                self.assertEqual(p.read_bytes(),data)
            p.write_bytes(b"invalid")
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
