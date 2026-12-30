import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
import io

import numpy as np

from sheetrelink.model import SIDE, _training_features, _training_feature_stream, _training_pairs, describe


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


    def test_stream_matches_materialized_training_and_report(self):
        from sheetrelink import model
        from sheetrelink.__main__ import main
        from sheetrelink.demo import example

        def materialized(sample, pairs, count):
            members = list(pairs)
            self.assertEqual(len(members), count)
            indices = np.array([i for i, _ in members])
            # Reference independently computes descriptors on repeated anchors.
            a = describe(sample[indices])
            b = describe(np.stack([page for _, page in members]))
            return np.column_stack([(u * v).sum(1) for u, v in zip(a,b)]).astype(float)

        rng = np.random.default_rng(1555)
        for n in (1, 7, 64):
            pages = rng.random((n, SIDE, SIDE), dtype=np.float32)
            with patch.object(model, "_training_feature_stream", materialized):
                expected = model.fit(pages)
            np.testing.assert_array_equal(model.fit(pages), expected)
        with TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            root = Path(d)
            before, after = example(root)
            with patch.object(model, "_training_feature_stream", materialized):
                main(["match", str(before), str(after), "--out", str(root/"old")])
            main(["match", str(before), str(after), "--out", str(root/"new")])
            for name in ("pairs.json", "pairs.csv", "review.pdf"):
                self.assertEqual((root/"old"/name).read_bytes(), (root/"new"/name).read_bytes())

    def test_exact_stream_length(self):
        sample = np.ones((1,SIDE,SIDE), dtype=np.float32)
        with self.assertRaises(ValueError):
            _training_feature_stream(sample, [], 1)
        with self.assertRaises(ValueError):
            _training_feature_stream(sample, _training_pairs(sample), 15)
