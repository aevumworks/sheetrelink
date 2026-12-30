from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from pixel_registration_replay import register, replay, _candidate_scores, overlap_slices


class PixelRegistrationReplayTests(unittest.TestCase):
    def test_real_pdf_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = replay(Path(tmp))
        self.assertEqual(r["same"]["raw_different_pixels"], 0)
        self.assertEqual(r["shift"]["alignment"]["dy"], 4)
        self.assertEqual(r["shift"]["alignment"]["dx"], -6)
        self.assertEqual(r["shift"]["alignment"]["aligned_different_pixels"], 0)
        self.assertGreater(r["shift"]["raw_different_pixels"], 0)
        self.assertGreater(r["shift"]["alignment"]["excluded_border_pixels"], 0)
        self.assertGreater(r["edited"]["alignment"]["aligned_different_pixels"], 0)
        self.assertEqual(r["shifted_edit"]["alignment"]["aligned_different_pixels"],
                         r["edited"]["alignment"]["aligned_different_pixels"])

    def test_ties_and_boundary_abstain(self):
        a = np.zeros((20, 20), dtype=bool)
        b = a.copy()
        a[10,8] = a[10,12] = b[10,10] = True
        r = register(a, b, radius=4)
        self.assertEqual(r["best_candidate_count"], 2)
        self.assertIsNone(r["alignment"])
        a[:] = b[:] = False
        a[5,5] = b[5,9] = True
        self.assertIsNone(register(a, b, radius=4)["alignment"])
        with self.assertRaises(ValueError):
            register(a, np.zeros_like(a))

    def test_every_lag_against_exact_direct_overlap(self):
        rng=np.random.default_rng(913)
        for h,w in [(4,5),(9,13),(23,18),(33,37),(67,71)]:
            for radius in (1,min(7,h-1,w-1),min(32,h-1,w-1)):
                before=rng.random((h,w))<.28
                after=rng.random((h,w))<.41
                # Far edges must not leak into requested small lags.
                before[0,0]=after[-1,-1]=True
                actual=_candidate_scores(before,after,radius)
                expected=np.empty_like(actual)
                for i,dy in enumerate(range(-radius,radius+1)):
                    for j,dx in enumerate(range(-radius,radius+1)):
                        a,b=overlap_slices(h,w,dy,dx)
                        expected[i,j]=np.count_nonzero(before[a]&after[b])
                np.testing.assert_array_equal(actual,expected)
