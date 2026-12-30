from contextlib import redirect_stdout
import io
from itertools import product
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from sheetrelink.model import _choices


def reference(scores):
    order = np.argsort(-scores, axis=1, kind="stable")[:, :2]
    ranked = np.take_along_axis(scores, order, axis=1)
    return order, ranked[:, 0] - (ranked[:, 1] if ranked.shape[1] == 2 else 0)


class ChoiceRankingTests(unittest.TestCase):
    def compare(self, matrix):
        original = matrix.copy()
        expected = reference(matrix)
        actual = _choices(matrix)
        for got, want in zip(actual, expected):
            np.testing.assert_array_equal(got, want)
        np.testing.assert_array_equal(matrix, original)

    def test_exhaustive_ties_and_single_candidate(self):
        for width in range(1, 7):
            matrix = np.array(list(product((0., .25, .5, 1.), repeat=width)))
            self.compare(matrix)

    def test_both_directions_and_fallback(self):
        rng = np.random.default_rng(457)
        matrix = rng.integers(0, 101, (111, 114)).astype(np.float32) / 100
        self.compare(matrix)
        self.compare(matrix.T)
        self.compare(np.array([[1, 1, 2], [0, 0, 0]]))
        self.compare(np.array([[np.nan, 1., np.inf], [-np.inf, -np.inf, 0.]]))


    def test_large_blocks_preserve_reverse_and_nonfinite_ties(self):
        rng = np.random.default_rng(92)
        matrix = rng.integers(0, 17, (1101, 1103)).astype(np.float32)
        for view in (matrix, matrix.T, matrix[:, ::-1], matrix[:0]):
            self.compare(view)
        matrix[-1, :3] = [np.nan, -np.inf, np.inf]
        self.compare(matrix)
        self.compare(matrix.T)

    def test_actual_pdf_report_bytes(self):
        from sheetrelink import model
        from sheetrelink.__main__ import main
        from sheetrelink.demo import AFTER, BEFORE, write_set

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            before, after = folder / "before.pdf", folder / "after.pdf"
            write_set(before, BEFORE)
            write_set(after, AFTER, revision=True, rotations={0: -90})
            args = ["match", str(before), str(after), "--out"]
            old, new = folder / "old", folder / "new"
            with redirect_stdout(io.StringIO()):
                with patch.object(model, "_choices", reference):
                    main(args + [str(old)])
                main(args + [str(new)])
            for filename in ("pairs.json", "pairs.csv", "review.pdf"):
                with self.subTest(artifact=filename):
                    self.assertEqual((old / filename).read_bytes(),
                                     (new / filename).read_bytes())
