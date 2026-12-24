import unittest

import numpy as np

from sheetrelink.model import SIDE, _training_features, describe


class TrainingFeatureTests(unittest.TestCase):
    def test_chunk_boundaries_match_original_repeated_descriptors(self):
        rng = np.random.default_rng(713)
        sample = rng.random((7, SIDE, SIDE), dtype=np.float32)
        # An irregular sequence of examples crosses two chunk boundaries.
        indices = rng.integers(0, len(sample), 129).tolist()
        examples = rng.random((len(indices), SIDE, SIDE), dtype=np.float32)
        a, b = describe(sample[indices]), describe(examples)
        expected = np.column_stack([(u * v).sum(1) for u, v in zip(a, b)]).astype(float)
        for length in (1, 63, 64, 65, 129):
            with self.subTest(length=length):
                actual = _training_features(sample, indices[:length], examples[:length])
                np.testing.assert_array_equal(actual, expected[:length])
