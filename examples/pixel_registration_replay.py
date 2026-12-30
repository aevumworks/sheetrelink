"""Controlled PDF pixel registration replay; candidate translation, not change detection."""
import json
from contextlib import closing
from pathlib import Path
import sys
import tempfile

import numpy as np
import pypdfium2 as pdfium
from scipy.fft import rfft2, irfft2, next_fast_len

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sheetrelink.demo import write_set


def ink(path):
    with pdfium.PdfDocument(path) as doc, closing(doc[0]) as page:
        with closing(page.render(scale=2, grayscale=True, draw_annots=False)) as bitmap:
            return np.array(bitmap.to_pil().convert("L")) < 170


def overlap_slices(h, w, dy, dx):
    return (slice(max(0, dy), min(h, h + dy)), slice(max(0, dx), min(w, w + dx))), (
        slice(max(0, -dy), min(h, h - dy)), slice(max(0, -dx), min(w, w - dx)))


def _candidate_scores(before,after,radius):
    h,w=before.shape
    # Only lags in [-radius,radius] are needed. Padding each dimension
    # to at least length+radius prevents any circular alias in that
    # window: every wrap would require a lag >= the original length.
    shape=(next_fast_len(h+radius),next_fast_len(w+radius,real=True))
    left=rfft2(before.astype(np.float64),s=shape)
    right=rfft2(after.astype(np.float64),s=shape)
    np.conjugate(right,out=right)
    left*=right
    del right
    correlation=irfft2(left,s=shape)
    offsets=np.arange(-radius,radius+1)
    candidate_scores=correlation[np.ix_(offsets%shape[0],offsets%shape[1])]
    scores=np.rint(candidate_scores).astype(np.int64)
    if np.max(np.abs(candidate_scores-scores))>0.01:
        raise ValueError("FFT did not reproduce near-integer overlap scores")
    return scores


def register(before, after, radius=12):
    """Return observed integer-grid candidate, excluding non-overlapping borders."""
    if (before.ndim != 2 or before.shape != after.shape or before.size > 2_000_000
            or before.dtype != np.bool_ or after.dtype != np.bool_
            or type(radius) is not int or not 1 <= radius <= 32
            or radius >= min(before.shape) or not before.any() or not after.any()):
        raise ValueError("need two nonblank, equal-size bounded Boolean ink masks")
    h, w = before.shape
    # Correlation counts shared ink, not similarity probability.
    scores = _candidate_scores(before,after,radius)
    high = int(scores.max())
    best = np.argwhere(scores == high)
    result = {"raw_different_pixels": int(np.count_nonzero(before != after)),
              "total_pixels": before.size, "best_shared_ink_pixels": high,
              "best_candidate_count": len(best), "alignment": None}
    if len(best) != 1:
        return result
    iy, ix = map(int, best[0])
    dy, dx = iy-radius, ix-radius
    if abs(dy) == radius or abs(dx) == radius:
        return result
    left, right = overlap_slices(h, w, dy, dx)
    a, b = before[left], after[right]
    if high != np.count_nonzero(a & b):
        raise ValueError("candidate overlap score disagrees with direct count")
    scores[iy, ix] = -1
    result["alignment"] = {"dy": dy, "dx": dx, "runner_up_gap": high-int(scores.max()),
                           "overlap_pixels": a.size, "excluded_border_pixels": before.size-a.size,
                           "aligned_different_pixels": int(np.count_nonzero(a != b))}
    return result


def replay(root):
    for name, kw in [("base", {}), ("same", {}), ("shift", {"offsets": [(3, 2)]}),
                     ("rotated", {"rotations": {0: -90}}), ("edited", {"revision": True}),
                     ("shifted_edit", {"revision": True, "offsets": [(3, 2)]})]:
        write_set(root / (name + ".pdf"), [1], **kw)
    base = ink(root / "base.pdf")
    results = {}
    for name in ("same", "shift", "rotated", "edited", "shifted_edit"):
        after = ink(root / (name + ".pdf"))
        if name == "rotated":
            after = np.rot90(after, 1)  # known control orientation, not inferred
        results[name] = register(base, after)
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(replay(Path(temp)), indent=2))
