import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
try:
    from pypdf import PdfReader
except ImportError as error:
    raise unittest.SkipTest("optional PDF text extraction dependency") from error
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
from overlay_review_report import write_report, COLORS


class OverlayReviewReportTests(unittest.TestCase):
    def test_order_color_validation_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            def fixture(i, changes):
                folder=d/str(i);folder.mkdir()
                counts=dict.fromkeys(COLORS,0)
                counts.update(old_only=changes, neither=10-changes)
                img=Image.new("RGB",(10,1))
                img.putdata([COLORS["old_only"]]*changes+[COLORS["neither"]]*(10-changes))
                img.save(folder/"overlay.png")
                (folder/"overlay.json").write_text(json.dumps({"before_page":i,"after_page":i,
                                                               "color_counts":counts}))
                return folder
            a,b=fixture(1,1),fixture(2,4)
            pdf=d/"review.pdf"
            write_report([a,b],pdf)
            pages=PdfReader(pdf).pages
            self.assertEqual(len(pages),3)
            self.assertIn("2 / 2",pages[0].extract_text())
            self.assertIn("Before 2 / After 2",pages[1].extract_text())
            self.assertIn("Before 1 / After 1",pages[2].extract_text())
            original=pdf.read_bytes()
            with self.assertRaises(FileExistsError):
                write_report([a,b],pdf)
            self.assertEqual(pdf.read_bytes(),original)
            with self.assertRaises(ValueError):
                write_report([a,a],d/"duplicate.pdf")
            Image.new("RGB",(10,1),COLORS["neither"]).save(b/"overlay.png")
            with self.assertRaises(ValueError):
                write_report([a,b],d/"bad.pdf")
            self.assertFalse((d/"bad.pdf").exists())
