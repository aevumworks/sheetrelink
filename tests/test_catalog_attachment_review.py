import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from examples.catalog_attachment_review import compare
from sheetrelink.documents import read_pdf


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional PDF attachment fixture dependencies")
class CatalogAttachmentReviewTests(unittest.TestCase):
    def test_native_pdf_document_embedded_payload_independent_of_default_render(self):
        import pymupdf
        from pypdf import PdfReader
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {}
            for name, payload, filename in (
                ("approved", b"{}", "evidence.json"), ("same", b"{}", "evidence.json"),
                ("changed", b"[]", "evidence.json"), ("renamed", b"{}", "other.json"),
                ("missing", None, None)):
                path = root / (name + ".pdf")
                paths[name] = path
                with pymupdf.open() as doc:
                    page = doc.new_page(width=200, height=150)
                    page.insert_text((25, 30), "SYNTHETIC EVIDENCE")
                    page.draw_rect(pymupdf.Rect(20, 40, 180, 130), width=2)
                    if payload is not None:
                        doc.embfile_add("evidence", payload, filename=filename)
                    doc.save(path)
                self.assertEqual(PdfReader(path).attachments.get("evidence"), [payload] if payload is not None else None)
            source = {n: p.read_bytes() for n, p in paths.items()}
            before_maps, before_views = read_pdf(paths["approved"])
            with pymupdf.open(paths["approved"]) as d:
                baseline = d[0].get_pixmap().samples
            for n in paths:
                maps, views = read_pdf(paths[n])
                self.assertTrue(np.array_equal(before_maps[0], maps[0]))
                self.assertTrue(np.array_equal(before_views[0], views[0]))
                with pymupdf.open(paths[n]) as d:
                    self.assertEqual(baseline, d[0].get_pixmap().samples)
            for n, code, status in (("same", 0, "unchanged"), ("changed", 1, "changed"),
                                    ("renamed", 1, "changed"), ("missing", 1, "missing")):
                proc = subprocess.run([sys.executable, "-m", "examples.catalog_attachment_review",
                                       str(paths["approved"]), str(paths[n])], capture_output=True, text=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                result = json.loads(proc.stdout)
                self.assertEqual(result, compare(paths["approved"], paths[n]))
                self.assertEqual(result["entries"][0]["status"], status)
                self.assertEqual(result["entries"][0]["before"]["sha256"], hashlib.sha256(b"{}").hexdigest())
                if n == "changed":
                    self.assertEqual(result["entries"][0]["after"]["sha256"], hashlib.sha256(b"[]").hexdigest())
            bad = root / "bad.pdf"
            bad.write_bytes(b"invalid")
            proc = subprocess.run([sys.executable, "-m", "examples.catalog_attachment_review",
                                   str(paths["approved"]), str(bad)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertEqual(source, {n: p.read_bytes() for n, p in paths.items()})
