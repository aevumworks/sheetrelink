from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import importlib.util
import json
import subprocess
import sys
import unittest

import pypdfium2 as pdfium
from reportlab.pdfgen.canvas import Canvas
from examples.trim_box_review import edges, review
from examples.declared_paper_review import sizes

PAIR = {"before": [{"page": 1, "state": "paired", "partner": 1}],
        "after": [{"page": 1, "state": "paired", "partner": 1}]}

@unittest.skipUnless(importlib.util.find_spec("pypdf"), "optional pypdf required")
class TrimBoxTest(unittest.TestCase):
    def test_native_pixels_and_paper_match_but_trim_changes(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, RectangleObject, NumberObject
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.pdf"
            c = Canvas(str(base), pagesize=(600, 360))
            c.rect(80, 80, 440, 200)
            c.drawString(100, 140, "SYNTHETIC SHEET")
            c.showPage()
            c.save()
            fixtures = [(20,20,580,340), (30,20,590,340),
                        (20,20,570,340), None, (-1,20,580,340)]
            observed = []
            pixels = []
            paper = []
            for i, box in enumerate(fixtures):
                path = root / f"{i}.pdf"
                writer = PdfWriter(clone_from=base)
                if box is not None:
                    writer.pages[0][NameObject("/TrimBox")] = RectangleObject(box)
                with path.open("wb") as f:
                    writer.write(f)
                with pdfium.PdfDocument(path) as doc:
                    page = doc[0]
                    bitmap = page.render(scale=1)
                    try:
                        pixels.append(hashlib.sha256(bitmap.to_pil().tobytes()).hexdigest())
                    finally:
                        bitmap.close()
                        page.close()
                observed.append(edges(path))
                paper.append(sizes(path))
            self.assertEqual(len(set(pixels[:4])), 1)
            self.assertTrue(all(x == paper[0] for x in paper))
            self.assertEqual(observed[0], [(20,20,20,20)])
            self.assertEqual(observed[1], [(30,20,10,20)])
            self.assertEqual(observed[2], [(20,20,30,20)])
            self.assertEqual(observed[3:], [[None], [None]])
            self.assertEqual([review(PAIR, observed[0], x)["pairs"][0]["status"]
                              for x in observed],
                             ["same", "changed", "changed", "unavailable", "unavailable"])
            self.assertEqual(review(PAIR, observed[0], observed[1])["review_count"], 1)
            unit = root / "unit.pdf"
            writer = PdfWriter(clone_from=root / "0.pdf")
            writer.pages[0][NameObject("/UserUnit")] = NumberObject(2)
            with unit.open("wb") as f:
                writer.write(f)
            self.assertEqual(edges(unit), [(40,40,40,40)])
            with self.assertRaises(ValueError):
                review({**PAIR, "after": []}, observed[0], observed[1])

            report = root / "pairs.json"
            report.write_text(json.dumps(PAIR), encoding="utf-8")
            command = [sys.executable, "-m", "examples.trim_box_review",
                       str(root / "0.pdf"), str(root / "1.pdf"), str(report)]
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 1, run.stderr)
            self.assertEqual(json.loads(run.stdout)["review_count"], 1)
            report.write_text('{"before":[],"before":[],"after":[]}', encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("Duplicate JSON member", run.stderr)
