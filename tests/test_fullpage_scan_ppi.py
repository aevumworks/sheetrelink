"""Real PDFs with independently known image sizes and placement."""
import importlib.util
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from reportlab.pdfgen.canvas import Canvas


@unittest.skipUnless(importlib.util.find_spec("pypdf"), "optional pypdf")
class FullpageScanPpiTest(unittest.TestCase):
    def test_threshold_and_non_scan_controls(self):
        from examples.fullpage_scan_ppi import audit

        with TemporaryDirectory() as td:
            root = Path(td)
            path = root / "scans.pdf"
            canvas = Canvas(str(path), pagesize=(720, 720))
            for i, (w, h) in enumerate(((1990, 2000), (1996, 2000),
                                        (2000, 2000), (2004, 2000), (3000, 1500))):
                img = root / f"{i}.png"
                Image.new("L", (w, h), 255).save(img, dpi=(300, 300))
                canvas.drawImage(str(img), 0, 0, width=720, height=720)
                canvas.showPage()
            canvas.drawString(10, 700, "Vector-only control")
            canvas.showPage()
            canvas.drawImage(str(img), 20, 20, width=36, height=36)
            canvas.showPage()
            canvas.save()
            original = path.read_bytes()
            pages = audit(path, Fraction(200))["pages"]
            self.assertEqual([p["status"] for p in pages],
                             ["below", "below", "at_or_above", "at_or_above",
                              "below", "unmeasured", "unmeasured"])
            self.assertEqual([(p["x_ppi"], p["y_ppi"]) for p in pages[:5]],
                             [("199", "200"), ("998/5", "200"), ("200", "200"),
                              ("1002/5", "200"), ("300", "150")])
            self.assertEqual(path.read_bytes(), original)

    def test_composed_scale_and_two_image_refusal(self):
        from examples.fullpage_scan_ppi import audit

        with TemporaryDirectory() as td:
            root = Path(td)
            img, path = root / "scan.png", root / "scaled.pdf"
            Image.new("L", (1000, 1000), 240).save(img)
            canvas = Canvas(str(path), pagesize=(360, 360))
            canvas.saveState()
            canvas.scale(2, 2)
            canvas.drawImage(str(img), 0, 0, width=180, height=180)
            canvas.restoreState()
            canvas.showPage()
            canvas.drawImage(str(img), 0, 0, width=360, height=360)
            canvas.drawImage(str(img), 0, 0, width=360, height=360)
            canvas.showPage()
            canvas.save()
            pages = audit(path, Fraction(200))["pages"]
            self.assertEqual(pages[0], dict(page=1, status="at_or_above",
                                           x_ppi="200", y_ppi="200"))
            self.assertEqual(pages[1]["status"], "unmeasured")

    def test_exact_non_default_user_unit_and_refusal(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import FloatObject, NameObject, TextStringObject
        from examples.fullpage_scan_ppi import audit

        with TemporaryDirectory() as td:
            root = Path(td)
            img, base = root / "image.png", root / "base.pdf"
            Image.new("L", (2000, 1200), 200).save(img, dpi=(300, 300))
            canvas = Canvas(str(base), pagesize=(720, 360), pdfVersion=(1, 6))
            canvas.drawImage(str(img), 0, 0, width=720, height=360)
            canvas.showPage()
            canvas.save()

            # Same pixels and placement in user coordinates. Physical size differs.
            for scale, expected in (
                ("0.5", ("400", "480", "at_or_above")),
                ("1", ("200", "240", "at_or_above")),
                ("1.25", ("160", "192", "below")),
                ("2", ("100", "120", "below")),
                ("0", None),
                ("-1", None),
            ):
                with self.subTest(scale=scale):
                    path = root / f"unit-{scale}.pdf"
                    writer = PdfWriter()
                    writer.pdf_header = "%PDF-1.6"
                    page = writer.add_page(PdfReader(base).pages[0])
                    page[NameObject("/UserUnit")] = FloatObject(scale)
                    writer.write(path)
                    before = path.read_bytes()
                    result = audit(path, Fraction(200))["pages"][0]
                    if expected is None:
                        self.assertEqual(result["status"], "unmeasured")
                    else:
                        self.assertEqual((result["x_ppi"], result["y_ppi"],
                                          result["status"]), expected)
                    self.assertEqual(path.read_bytes(), before)

            # A string that resembles a number is not a valid UserUnit.
            writer = PdfWriter()
            page = writer.add_page(PdfReader(base).pages[0])
            page[NameObject("/UserUnit")] = TextStringObject("2")
            path = root / "string-unit.pdf"
            writer.write(path)
            self.assertEqual(audit(path, Fraction(200))["pages"][0]["status"],
                             "unmeasured")

            # Page-dictionary quarter turns swap the reported display axes,
            # but do not change the two-axis threshold verdict.
            from pypdf.generic import NumberObject
            for unit, xy in [("1", ("200", "240")), ("1.25", ("160", "192"))]:
                for angle in (0, 90, 180, 270, 450, -90, 45):
                    with self.subTest(unit=unit, angle=angle):
                        writer = PdfWriter()
                        writer.pdf_header = "%PDF-1.6"
                        page = writer.add_page(PdfReader(base).pages[0])
                        page[NameObject("/UserUnit")] = FloatObject(unit)
                        page[NameObject("/Rotate")] = NumberObject(angle)
                        path = root / f"rotated-{unit}-{angle}.pdf"
                        writer.write(path)
                        before = path.read_bytes()
                        result = audit(path, Fraction(200))["pages"][0]
                        if angle == 45:
                            self.assertEqual(result["status"], "unmeasured")
                        else:
                            expected = xy[::-1] if angle % 180 else xy
                            self.assertEqual((result["x_ppi"], result["y_ppi"]),
                                             expected)
                            self.assertEqual(result["status"],
                                             "at_or_above" if unit == "1" else "below")
                        self.assertEqual(path.read_bytes(), before)

    def test_cropping_never_inflates_placed_ppi(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import RectangleObject
        from examples.fullpage_scan_ppi import audit

        with TemporaryDirectory() as td:
            root = Path(td)
            img, base = root / "raster.png", root / "base.pdf"
            Image.new("RGB", (1800, 1200), (20, 40, 60)).save(img)
            canvas = Canvas(str(base), pagesize=(720, 360))
            for placement in ((0, 0, 720, 360), (180, 90, 360, 180),
                              (190, 90, 350, 180)):
                canvas.drawImage(str(img), placement[0], placement[1],
                                 width=placement[2], height=placement[3])
                canvas.showPage()
            canvas.save()
            for index, crop, expected in (
                (0, (0, 0, 720, 360), ("180", "240", "below")),
                (0, (180, 90, 540, 270), ("180", "240", "below")),
                (1, (180, 90, 540, 270), ("360", "480", "at_or_above")),
                (2, (180, 90, 540, 270), None),
                (0, (-1, 0, 720, 360), None),
                (0, (180, 90, 180, 270), None),
            ):
                with self.subTest(index=index, crop=crop):
                    writer = PdfWriter()
                    page = writer.add_page(PdfReader(base).pages[index])
                    page.cropbox = RectangleObject(crop)
                    path = root / "crop.pdf"
                    writer.write(path)
                    original = path.read_bytes()
                    result = audit(path, Fraction(200))["pages"][0]
                    if expected is None:
                        self.assertEqual(result["status"], "unmeasured")
                    else:
                        self.assertEqual((result["x_ppi"], result["y_ppi"],
                                          result["status"]), expected)
                    self.assertEqual(path.read_bytes(), original)
