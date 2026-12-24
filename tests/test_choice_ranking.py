from itertools import product
import unittest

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
