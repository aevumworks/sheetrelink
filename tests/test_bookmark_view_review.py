import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.bookmark_view_review import compare, inventory
from examples.bookmark_destination_review import compare as page_only


@unittest.skipUnless(importlib.util.find_spec("pypdf") and importlib.util.find_spec("pymupdf"), "PDF readers unavailable")
class BookmarkViewTests(unittest.TestCase):
    def make_pdf(self, path, fits, order=(0, 1), target_pages=None):
        import pymupdf
        from pypdf import PdfWriter, PdfReader
        source = path.with_suffix(".source.pdf")
        with pymupdf.open() as doc:
            for text in ("INDEX", "DETAIL"):
                page = doc.new_page(width=300, height=400)
                page.insert_text((40, 40), text)
            doc.save(source)
        writer = PdfWriter()
        reader = PdfReader(source)
        for index in order:
            writer.add_page(reader.pages[index])
        parent = None
        for index, fit in enumerate(fits):
            page = target_pages[index] if target_pages is not None else index % 2
            item = writer.add_outline_item(f"Detail {index % 2}", page,
                                           parent=parent if index == 1 else None, fit=fit)
            if index == 0:
                parent = item
        writer.write(path)

    def pixels(self, path, order=(0, 1)):
        import pymupdf
        with pymupdf.open(path) as doc:
            return [hashlib.sha256(doc[n].get_pixmap().samples).hexdigest() for n in order]

    def test_same_pages_titles_and_destinations_but_changed_xyz_view(self):
        from pypdf.generic import Fit
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b = root / "a.pdf", root / "b.pdf"
            self.make_pdf(a, [Fit.xyz(12, 200, 1.5), Fit.xyz(None, None, None)])
            self.make_pdf(b, [Fit.xyz(12, 150, 2.0), Fit.xyz(0, 0, 0)])
            self.assertEqual(self.pixels(a), self.pixels(b))
            self.assertTrue(page_only(a, b)["matches"])
            report = compare(a, b)
            self.assertFalse(report["matches"])
            self.assertEqual([r["status"] for r in report["entries"]], ["changed", "changed"])
            self.assertEqual(report["entries"][0]["before"]["operands"], ["12", "200", "1.5"])
            self.assertEqual(report["entries"][1]["before"]["operands"], [None, None, None])
            self.assertEqual(report["entries"][1]["after"]["operands"], ["0", "0", "0"])
            mixed = root / "mixed.pdf"
            self.make_pdf(mixed, [Fit.xyz(12, 150, 2.0), Fit.xyz(0, None, 0)])
            self.assertEqual(compare(a, mixed)["entries"][1]["after"]["operands"], ["0", None, "0"])
            with self.assertRaises(ValueError):
                page_only(a, mixed)

    def test_eight_fit_modes_and_independently_declared_page_reorder(self):
        from pypdf.generic import Fit
        fits = [Fit.xyz(12, 200, 1.5), Fit.fit(), Fit.fit_horizontally(240),
                Fit.fit_vertically(10), Fit.fit_rectangle(1, 2, 100, 200),
                Fit.fit_box(), Fit.fit_box_horizontally(None), Fit.fit_box_vertically(None)]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b, c = root / "a.pdf", root / "b.pdf", root / "c.pdf"
            self.make_pdf(a, fits)
            self.make_pdf(b, fits, order=(1, 0), target_pages=[1-i%2 for i in range(len(fits))])
            modified = list(fits)
            modified[4] = Fit.fit_rectangle(1, 2, 110, 200)
            self.make_pdf(c, modified, order=(1, 0), target_pages=[1-i%2 for i in range(len(fits))])
            rows, _ = inventory(a)
            self.assertEqual({r["view"] for r in rows}, {"/XYZ", "/Fit", "/FitH", "/FitV", "/FitR", "/FitB", "/FitBH", "/FitBV"})
            self.assertEqual(self.pixels(a), self.pixels(b, (1, 0)))
            self.assertTrue(compare(a, b, [2, 1])["matches"])
            self.assertFalse(compare(a, b)["matches"])
            self.assertEqual([r["outline_ordinal"] for r in compare(a, c, [2, 1])["entries"] if r["status"] != "matched"], [5])
            mapping = root / "map.json"
            mapping.write_text("[2,1]")
            p = subprocess.run([sys.executable, "-B", "-m", "examples.bookmark_view_review",
                               str(a), str(c), "--page-map", str(mapping)], capture_output=True)
            self.assertEqual(p.returncode, 1, p.stderr)
            self.assertEqual(json.loads(p.stdout), compare(a, c, [2, 1]))

    def test_external_action_and_invalid_map_refused(self):
        from pypdf import PdfWriter
        from pypdf.generic import Fit, NameObject
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, bad = root / "a.pdf", root / "bad.pdf"
            self.make_pdf(a, [Fit.xyz(12, 200, 1.5)])
            writer = PdfWriter()
            writer.add_blank_page(300, 400)
            ref = writer.add_outline_item("external", 0, fit=Fit.fit())
            ref.get_object()["/A"].get_object()[NameObject("/S")] = NameObject("/URI")
            writer.write(bad)
            with self.assertRaises(ValueError):
                inventory(bad)
            with self.assertRaises(ValueError):
                compare(a, a, [1, 1])
            p = subprocess.run([sys.executable, "-B", "-m", "examples.bookmark_view_review",
                               str(a), str(bad)], capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
