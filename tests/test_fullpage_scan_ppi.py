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
