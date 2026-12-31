import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.pdf_crop_grid_replay import pdf_bytes, cell, bounds
from examples.pdf_crop_grid_file_review import load_plan


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@unittest.skipUnless(importlib.util.find_spec("pdfplumber") and importlib.util.find_spec("reportlab"),
                     "optional native PDF crop reader and fixture writer required")
class FileReviewTests(unittest.TestCase):
    def invoke(self, paper, plan, *, pin=None):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "输入 表格.pdf"
            approved = Path(tmp) / "确认 计划.json"
            source.write_bytes(paper)
            raw = json.dumps(plan).encode()
            approved.write_bytes(raw)
            run = subprocess.run([sys.executable, "-B", "-m", "examples.pdf_crop_grid_file_review",
                                  str(source), str(approved), "--require-approved-sha256", pin or digest(raw)],
                                  capture_output=True, text=True, timeout=15)
            self.assertEqual(source.read_bytes(), paper)
            self.assertEqual(approved.read_bytes(), raw)
            return run

    def fixture(self, style="lines", blank=False, window=(0, 1, 0, 2)):
        raw = pdf_bytes(3, 3, "lines" if style == "redrawn" else style,
                        blank, window if style == "redrawn" else None)
        r0, r1, k0, k1 = window
        rows = [[cell(r, k, blank) for k in range(k0, k1)] for r in range(r0, r1)]
        return raw, {"pdf_sha256": digest(raw), "page": 1, "crop": bounds(window), "rows": rows}

    def test_native_routes(self):
        counts = {}
        for style, blank, window in itertools.product(
            ("lines", "connected", "redrawn"), (False, True),
            ((0, 1, 0, 2), (1, 3, 1, 3), (0, 3, 0, 3))
        ):
            with self.subTest(style=style, blank=blank, window=window):
                raw, plan = self.fixture(style, blank, window)
                run = self.invoke(raw, plan)
                wanted = int(style == "connected" and window != (0, 3, 0, 3))
                self.assertEqual(run.returncode, wanted, run.stderr)
                report = json.loads(run.stdout)
                self.assertEqual(report["accepted"], not wanted)
                self.assertEqual(report["pdf_sha256"], digest(raw))
                if wanted:
                    self.assertGreater(report["escaped_edges"], 0)
                counts[style, wanted] = counts.get((style, wanted), 0) + 1
        self.assertEqual(counts, {("lines", 0): 6, ("connected", 0): 2,
                                  ("connected", 1): 4, ("redrawn", 0): 6})

    def test_wrong_pin_and_source(self):
        raw, plan = self.fixture()
        self.assertEqual(self.invoke(raw, plan, pin="0" * 64).returncode, 2)
        self.assertEqual(self.invoke(raw + b"\n", plan).returncode, 2)

    def test_wrong_page_and_crop(self):
        raw, plan = self.fixture()
        self.assertEqual(self.invoke(raw, {**plan, "page": 2}).returncode, 2)
        self.assertEqual(self.invoke(raw, {**plan, "crop": [0, 1, 900, 10]}).returncode, 2)
        self.assertEqual(self.invoke(raw, {**plan, "page": True}).returncode, 2)

    def test_same_shape_wrong_literal(self):
        raw, plan = self.fixture()
        run = self.invoke(raw, {**plan, "rows": [["R0C1", "R0C0"]]})
        self.assertEqual(run.returncode, 1)
        self.assertFalse(json.loads(run.stdout)["exact_cell_grid"])

    def test_malformed_grid(self):
        raw, plan = self.fixture()
        self.assertEqual(self.invoke(raw, {**plan, "rows": [["a"], ["b", "c"]]}).returncode, 2)
        self.assertEqual(self.invoke(raw, {**plan, "rows": [[None]]}).returncode, 2)


class PlanTests(unittest.TestCase):
    def test_identity_and_literal_rows(self):
        plan = {"pdf_sha256": "a" * 64, "page": 1, "crop": [50, 100, 160, 140],
                "rows": [["A", ""]]}
        raw = json.dumps(plan).encode()
        self.assertEqual(load_plan(raw, digest(raw)), plan)
        with self.assertRaises(ValueError):
            load_plan(raw, "0" * 64)
        for changed in ({"page": True}, {"crop": [0, 0, 0, 1]}, {"rows": [[None]]},
                        {"rows": [["a"], ["b", "c"]]}, {"pdf_sha256": "wrong"}):
            with self.subTest(changed=changed):
                invalid = json.dumps({**plan, **changed}).encode()
                with self.assertRaises(ValueError):
                    load_plan(invalid, digest(invalid))


if __name__ == "__main__":
    unittest.main()
