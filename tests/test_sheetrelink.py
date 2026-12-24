import csv
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import pypdfium2 as pdfium

from sheetrelink.__main__ import main
from sheetrelink.demo import example
from sheetrelink.documents import read_pdf
from sheetrelink.model import SIDE, match


class MapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as folder:
            a, b = example(Path(folder))
            cls.old, cls.new = read_pdf(a)[0], read_pdf(b)[0]
        cls.result = match(cls.old, cls.new)

    def test_reordered_and_rotated(self):
        links = [(r["page"], r.get("partner")) for r in self.result["before"]
                 if r["state"] == "paired"]
        self.assertEqual(links, [(1, 3), (2, 4), (3, 1)])
        self.assertEqual(self.result["before"][2]["candidates"][0]["rotate_after_ccw"], 90)
        for a, b in links:
            self.assertEqual(self.result["after"][b - 1]["partner"], a)

    def test_duplicate_is_unresolved_in_both_directions(self):
        for r in (self.result["before"][4], *self.result["after"][4:6]):
            self.assertEqual(r["state"], "review")
            self.assertNotIn("partner", r)
        self.assertEqual(self.result["before"][4]["gap"], 0)

    def test_deleted_inserted_and_empty_pages(self):
        self.assertEqual(self.result["before"][3]["state"], "unpaired")
        self.assertEqual(self.result["after"][1]["state"], "unpaired")
        for side in ("before", "after"):
            self.assertEqual(self.result[side][-1]["state"], "blank")

    def test_new_set_with_no_usable_ink(self):
        result = match(self.old, [None])
        self.assertIsNone(result["model"])
        self.assertEqual(result["after"][0]["state"], "blank")
        self.assertFalse(any("partner" in r for r in result["before"]))

    def test_one_sheet_shift_and_half_turn(self):
        page = np.zeros((SIDE, SIDE), dtype=np.float32)
        page[20:65, 18:23] = 1
        page[60:65, 18:40] = 1
        new = np.rot90(np.roll(page, (2, -1), (0, 1)), 2)
        r = match([page], [new])["before"][0]
        self.assertEqual(r["partner"], 1)
        self.assertEqual(r["candidates"][0]["rotate_after_ccw"], 180)

    def test_exact_rotated_duplicate_is_not_accepted(self):
        page = np.zeros((SIDE, SIDE), dtype=np.float32)
        for y, x, h, w, value in (
            (80, 0, 7, 6, 174), (38, 23, 1, 8, 185),
            (67, 39, 5, 1, 90), (57, 76, 1, 2, 1), (62, 31, 7, 4, 3),
        ):
            page[y:y+h, x:x+w] = value
        original_score = match([page], [page])["before"][0]["candidates"][0]["score"]
        for k in (1, 2, 3):
            rotated = np.rot90(page, -k)
            solo = match([page], [rotated])["before"][0]["candidates"][0]
            self.assertEqual(solo["score"], original_score)
            self.assertEqual(solo["rotate_after_ccw"], 90*k)
            result = match([page], [page, rotated])
            self.assertEqual(result["before"][0]["state"], "review")
            self.assertEqual(result["before"][0]["gap"], 0)
            self.assertNotIn("partner", result["before"][0])
            self.assertEqual([r["state"] for r in result["after"]], ["review", "review"])

    def test_same_references_learn_same_parameters(self):
        shuffled = match(self.old, self.new[::-1])
        self.assertEqual(self.result["model"], shuffled["model"])
        self.assertEqual(shuffled["before"][0]["partner"], 5)


class CommandTests(unittest.TestCase):
    def test_reports_and_input_preservation(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            base = Path(tmp)
            a, b = example(base)
            original = a.read_bytes(), b.read_bytes()
            folder = base / "out"
            main(["match", str(a), str(b), "--out", str(folder)])
            self.assertEqual((a.read_bytes(), b.read_bytes()), original)
            with pdfium.PdfDocument(folder / "review.pdf") as doc:
                self.assertEqual(len(doc), 2)
            with (folder / "pairs.csv").open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 13)
            self.assertEqual(rows[4]["partner"], "")
            data = json.loads((folder / "pairs.json").read_text(encoding="utf-8"))
            self.assertEqual(data["before"][2]["partner"], 1)

    def test_refuse_existing_files_and_invalid_thresholds(self):
        with TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            original = Path(tmp, "before.pdf")
            original.write_bytes(b"keep")
            for args in ([], ["--min-score", "nan"], ["--min-gap", "0"]):
                destination = str(Path(tmp, "empty")) if args else tmp
                with self.assertRaises(SystemExit) as exc:
                    main(["demo", "--out", destination, *args])
                self.assertEqual(exc.exception.code, 2)
            self.assertEqual(original.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
