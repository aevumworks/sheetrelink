from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reportlab.pdfgen.canvas import Canvas

from examples.page_geometry_review import page_sizes, review


def pair(angle=0):
    return {"before": [{"page": 1, "state": "paired", "partner": 1,
                        "candidates": [{"page": 1, "rotate_after_ccw": angle}]}],
            "after": [{"page": 1, "state": "paired", "partner": 1}]}


class GeometryTest(unittest.TestCase):
    def test_uniform_page_resize_is_not_flagged(self):
        r = review(pair(), [(600, 300)], [(1200, 600)])
        self.assertEqual(r["warning_count"], 0)
        self.assertEqual(r["pairs"][0]["width_ratio"], 2)

    def test_unequal_axis_resize_is_flagged(self):
        r = review(pair(), [(600, 300)], [(780, 300)])
        self.assertEqual(r["warning_count"], 1)
        self.assertAlmostEqual(r["pairs"][0]["aspect_ratio_difference"], .3)

    def test_quarter_turn_uses_correct_orientation(self):
        for angle in (90, 270):
            self.assertEqual(review(pair(angle), [(600, 300)], [(300, 600)])["warning_count"], 0)
            self.assertEqual(review(pair(angle), [(600, 300)], [(300, 780)])["warning_count"], 1)

    def test_unaccepted_links_are_ignored(self):
        report = pair()
        report["before"][0]["state"] = "review"
        self.assertEqual(review(report, [(600, 300)], [(780, 300)])["pairs"], [])

    def test_reject_inconsistent_metadata(self):
        for report in ({**pair(), "after": []}, pair(45)):
            with self.assertRaises(ValueError):
                review(report, [(600, 300)], [(780, 300)])
        with self.assertRaises(ValueError):
            review(pair(), [(600, 0)], [(780, 300)])
        with self.assertRaises(ValueError):
            review(pair(), [(600, 300)], [(780, 300)], tolerance=float("nan"))

    def test_real_pdf_sizes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "rotated.pdf"
            c = Canvas(str(path), pagesize=(600, 300))
            c.setPageRotation(90)
            c.showPage()
            c.save()
            # ReportLab writes a rotated media box; PDFium returns displayed size.
            self.assertEqual(page_sizes(path), [(600, 300)])
