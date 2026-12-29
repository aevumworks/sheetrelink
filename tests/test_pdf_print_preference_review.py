import tempfile
from io import BytesIO
from reportlab.pdfgen import canvas
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, DictionaryObject, NameObject, NumberObject, NullObject
from examples.pdf_print_preference_review import FIELDS, compare


class PrintPreferenceReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.pdf"
        writer = PdfWriter()
        buffer = BytesIO()
        drawing = canvas.Canvas(buffer, pagesize=(200, 300))
        for page in (1, 2):
            drawing.drawString(22, 130, f"Receipt page {page}")
            drawing.rect(20, 20, 140, 230)
            drawing.showPage()
        drawing.save()
        buffer.seek(0)
        writer.append(PdfReader(buffer))
        writer._root_object[NameObject("/ViewerPreferences")] = DictionaryObject({
            NameObject("/PrintScaling"): NameObject("/None"),
            NameObject("/Duplex"): NameObject("/DuplexFlipLongEdge"),
            NameObject("/PickTrayByPDFSize"): BooleanObject(True),
            NameObject("/NumCopies"): NumberObject(2),
            NameObject("/PrintPageRange"): ArrayObject([NumberObject(0), NumberObject(1)]),
        })
        writer.write(self.source)

    def write_variant(self, kind, update=None):
        writer = PdfWriter()
        if kind == "append":
            writer.append(PdfReader(self.source))
        else:
            writer.clone_document_from_reader(PdfReader(self.source))
        if update:
            key, value = update
            writer._root_object["/ViewerPreferences"][NameObject(key)] = value
        path = self.root / (kind + ".pdf")
        writer.write(path)
        return path

    def test_native_append_vs_clone(self):
        original = self.source.read_bytes()
        append = self.write_variant("append")
        clone = self.write_variant("clone")
        self.assertTrue(compare(self.source, clone, FIELDS)["matches"])
        result = compare(self.source, append, FIELDS)
        self.assertEqual([row["status"] for row in result["fields"]], ["missing"] * 5)
        self.assertFalse(result["matches"])
        self.assertEqual(self.source.read_bytes(), original)

    def test_change_selected_flags(self):
        for key, value in (
            ("/PrintScaling", NameObject("/AppDefault")),
            ("/Duplex", NameObject("/Simplex")),
            ("/PickTrayByPDFSize", BooleanObject(False)),
            ("/NumCopies", NumberObject(1)),
            ("/PrintPageRange", ArrayObject([NumberObject(1), NumberObject(1)])),
        ):
            with self.subTest(key=key):
                actual = self.write_variant("clone", (key, value))
                result = compare(self.source, actual, FIELDS)
                self.assertEqual([row["field"] for row in result["fields"] if row["status"] == "changed"], [key])

    def test_explicit_invalid_value_and_reference(self):
        for key, value in (
            ("/NumCopies", NumberObject(0)),
            ("/PrintScaling", NullObject()),
            ("/PrintPageRange", ArrayObject([NumberObject(0), NumberObject(2)])),
            ("/PickTrayByPDFSize", NumberObject(1)),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare(self.source, self.write_variant("clone", (key, value)), [key])
        with self.assertRaises(ValueError):
            compare(self.write_variant("append"), self.source, FIELDS)

    def test_independent_native_catalog_and_raster(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("optional native independent reader")
        import hashlib
        signatures = []
        for name, path in (("source", self.source), ("append", self.write_variant("append")), ("clone", self.write_variant("clone"))):
            with pymupdf.open(path) as doc:
                kind, raw = doc.xref_get_key(doc.pdf_catalog(), "ViewerPreferences")
                if name == "append":
                    self.assertEqual(kind, "null")
                else:
                    self.assertIn("/PrintScaling/None", raw.replace(" ", ""))
                    self.assertIn("/Duplex/DuplexFlipLongEdge", raw.replace(" ", ""))
                    self.assertIn("/PickTrayByPDFSizetrue", raw.replace(" ", ""))
                    self.assertIn("/NumCopies2", raw.replace(" ", ""))
                    self.assertIn("/PrintPageRange[01]", raw.replace(" ", ""))
                self.assertEqual([p.get_text().strip() for p in doc], ["Receipt page 1", "Receipt page 2"])
                signatures.append([hashlib.sha256(page.get_pixmap().samples).hexdigest() for page in doc])
        self.assertEqual(signatures[0], signatures[1])
        self.assertEqual(signatures[0], signatures[2])


if __name__ == "__main__":
    unittest.main()
