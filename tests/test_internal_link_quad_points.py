import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.internal_link_review import compare

LEFT = [20, 60, 60, 60, 60, 40, 20, 40]
RIGHT = [100, 60, 140, 60, 140, 40, 100, 40]


@unittest.skipUnless(importlib.util.find_spec("pypdf") and importlib.util.find_spec("pypdfium2"),
                     "native PDF readers unavailable")
class InternalLinkQuadPointsTests(unittest.TestCase):
    def make_pdf(self, path, points, *, zoom=None):
        from pypdf import PdfWriter
        from pypdf.annotations import Link
        from pypdf.generic import ArrayObject, FloatObject, NameObject, Fit
        writer = PdfWriter()
        writer.add_blank_page(200, 100)
        writer.add_blank_page(200, 100)
        annotation = Link(rect=(20, 40, 140, 60), target_page_index=1,
                          border=[0, 0, 0], fit=Fit.xyz(0, 90, zoom))
        if points is not None:
            annotation[NameObject("/QuadPoints")] = ArrayObject([FloatObject(v) for v in points])
        writer.add_annotation(0, annotation)
        writer.write(path)

    def native(self, path):
        import pypdfium2 as pdfium
        from pypdfium2 import raw
        with pdfium.PdfDocument(path) as doc:
            page = doc[0]
            try:
                bitmap = page.render()
                try:
                    digest = hashlib.sha256(bitmap.to_numpy().tobytes()).hexdigest()
                finally:
                    bitmap.close()
                pos, link = ctypes.c_int(0), raw.FPDF_LINK()
                self.assertTrue(raw.FPDFLink_Enumerate(page, ctypes.byref(pos), ctypes.byref(link)))
                groups = []
                for i in range(raw.FPDFLink_CountQuadPoints(link)):
                    quad = raw.FS_QUADPOINTSF()
                    self.assertTrue(raw.FPDFLink_GetQuadPoints(link, i, ctypes.byref(quad)))
                    groups.append([getattr(quad, field) for field, _ in quad._fields_])
                dest = raw.FPDFLink_GetDest(doc, link)
                if not dest:
                    action = raw.FPDFLink_GetAction(link)
                    dest = raw.FPDFAction_GetDest(doc, action)
                target = raw.FPDFDest_GetDestPageIndex(doc, dest)
                hits = [bool(raw.FPDFLink_GetLinkAtPoint(page, x, 50)) for x in (10, 40, 80, 120, 150)]
                return digest, target, groups, hits
            finally:
                page.close()

    def test_native_same_pixels_rect_target_and_point_hits_but_different_quads(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths, signatures = {}, {}
            for name, points in (("left", LEFT), ("right", RIGHT), ("none", None), ("both", LEFT + RIGHT)):
                path = root / (name + ".pdf")
                self.make_pdf(path, points)
                paths[name] = path
                signatures[name] = self.native(path)
            self.assertEqual(len({v[0] for v in signatures.values()}), 1)
            self.assertTrue(all(v[1] == 1 for v in signatures.values()))
            self.assertEqual([v[2] for v in signatures.values()], [[LEFT], [RIGHT], [], [LEFT, RIGHT]])
            self.assertTrue(all(v[3] == [False, True, True, True, False] for v in signatures.values()))
            for name, path in paths.items():
                self.assertTrue(compare(paths["left"], path, 1)["matches"])
                report = compare(paths["left"], path, 1, compare_quad_points=True)
                self.assertEqual(report["matches"], name == "left")
                self.assertEqual(report["links"][0]["after_quad_points"],
                                 None if name == "none" else signatures[name][2])
                self.assertEqual(report["links"][0]["status"], "same" if name == "left" else "changed_quad_points")

    def test_combined_view_and_quad_declarations_and_malformed_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b, c = root / "a.pdf", root / "b.pdf", root / "c.pdf"
            self.make_pdf(a, LEFT, zoom=1.0)
            self.make_pdf(b, RIGHT, zoom=2.0)
            self.make_pdf(c, LEFT[:-1], zoom=1.0)
            report = compare(a, b, 1, compare_view=True, compare_quad_points=True)
            self.assertEqual(report["links"][0]["status"], "changed_destination_view_and_quad_points")
            cmd = [sys.executable, "-B", "-m", "examples.internal_link_review",
                   str(a), str(b), "--source-page", "1", "--compare-view", "--compare-quad-points"]
            p = subprocess.run(cmd, capture_output=True)
            self.assertEqual(p.returncode, 1, p.stderr)
            self.assertEqual(json.loads(p.stdout), report)
            with self.assertRaises(ValueError):
                compare(a, c, 1, compare_quad_points=True)
            p = subprocess.run([sys.executable, "-B", "-m", "examples.internal_link_review",
                                str(a), str(c), "--source-page", "1", "--compare-quad-points"],
                               capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertFalse(p.stdout)
