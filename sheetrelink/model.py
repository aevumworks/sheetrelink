"""A per-document binary classifier over rotation-aware page similarities."""

from itertools import islice

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.optimize import minimize
from scipy.special import expit

SIDE = 96
CHANNELS = ("ink", "blurred", "blocks", "profiles", "edges")
# A common drawing frame should not dominate the interior.
_ramp = np.clip(np.minimum(np.arange(SIDE), np.arange(SIDE)[::-1]) / 9, .1, 1)
_WINDOW = np.outer(_ramp, _ramp).astype(np.float32)


def _normalize(x):
    flat = x.reshape(len(x), -1)
    return flat / np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-8)


def describe(pages):
    """Compute unit-length descriptors for a batch of normalized ink maps."""
    x = pages * _WINDOW
    blurred = gaussian_filter(x, sigma=(0, 1.25, 1.25))
    blocks = x.reshape(len(x), 12, 8, 12, 8).mean(axis=(2, 4))
    profiles = np.concatenate((blurred.mean(1), blurred.mean(2)), axis=1)
    edges = np.abs(x - blurred)
    return tuple(map(_normalize, (x, blurred, blocks, profiles, edges)))


def _shift(x, dy, dx):
    y = np.zeros_like(x)
    h, w = x.shape
    y[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = \
        x[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
    return y


def center_ink(page):
    """Center the central 99% of ink mass, ignoring stray scan specks."""
    offsets = []
    for axis in (1, 0):
        mass = np.cumsum(page.sum(axis=axis))
        lo, hi = np.searchsorted(mass, mass[-1] * np.array([.005, .995]))
        offsets.append((SIDE - 1 - int(lo) - int(hi)) // 2)
    return _shift(page, *offsets)


def _training_feature_stream(sample, pairs, count):
    """Retain at most one ordered batch of synthetic maps at a time."""
    reference = describe(sample)
    features = np.empty((count, len(CHANNELS)), dtype=float)
    pairs = iter(pairs)
    for start in range(0, count, 64):
        batch = list(islice(pairs, min(64, count - start)))
        if len(batch) != min(64, count - start):
            raise ValueError("incomplete training pair stream")
        indices = np.asarray([i for i, _ in batch])
        candidate = describe(np.stack([page for _, page in batch]))
        stop = start + len(batch)
        for col, (u, v) in enumerate(zip(reference, candidate)):
            features[start:stop, col] = (u[indices] * v).sum(1)
        # Release maps before consuming the next batch.
        del batch, candidate
    sentinel = object()
    if next(pairs, sentinel) is not sentinel:
        raise ValueError("excess training pair stream")
    return features


def _training_features(sample, anchor_indices, examples):
    """Compatibility helper for an explicit finite collection of training maps."""
    return _training_feature_stream(sample, zip(anchor_indices, examples, strict=True), len(examples))


def _training_pairs(sample):
    """Yield the original deterministic positive/negative sequence."""
    rng = np.random.default_rng(713)
    for i, page in enumerate(sample):
        for trial in range(8):
            dx, dy = (0, 0) if trial < 4 else rng.integers(-1, 2, 2)
            edited = _shift(page, dy, dx)
            y, x = rng.integers(6, SIDE - 30, 2)
            edited[y:y + 24, x:x + 24] *= .1
            if rng.random() < .5:
                edited = gaussian_filter(edited, .7)
            j = (i + rng.integers(1, max(2, len(sample)))) % len(sample)
            other = sample[j]
            if np.array_equal(other, page) or rng.random() < .35:
                cells = edited.reshape(3, 32, 3, 32).transpose(0, 2, 1, 3)
                cells = cells.reshape(9, 32, 32)[rng.permutation(9)]
                other = cells.reshape(3, 3, 32, 32).transpose(0, 2, 1, 3).reshape(page.shape)
            yield i, edited
            yield i, other


def fit(pages):
    """Build balanced positive and negative pairs using only the old pages."""
    sample = pages[np.linspace(0, len(pages) - 1, min(len(pages), 64), dtype=int)]
    features = _training_feature_stream(sample, _training_pairs(sample), len(sample) * 16)
    target = np.tile([1, 0], len(sample) * 8)
    center = features.mean(axis=0)
    scale = np.maximum(features.std(axis=0), .05)
    features = (features - center) / scale

    def objective(params):
        weights = params[:-1]
        z = features @ weights + params[-1]
        loss = np.mean(np.logaddexp(0, z) - target * z) + .02 * weights @ weights
        residual = (expit(z) - target) / len(z)
        gradient = np.r_[features.T @ residual + .04 * weights, residual.sum()]
        return loss, gradient

    # Non-negative weights: a closer descriptor cannot hurt a pair.
    fitted = minimize(objective, np.zeros(len(CHANNELS) + 1), jac=True,
                      method="L-BFGS-B", bounds=[(0, None)] * len(CHANNELS) + [(None, None)])
    if not fitted.success:
        raise RuntimeError(f"Learning failed: {fitted.message}")
    weights = fitted.x[:-1] / scale
    return np.r_[weights, fitted.x[-1] - center @ weights]


def score_pairs(old, new, params):
    """Score centered old maps against raw new maps, centering in each orientation."""
    reference = describe(old)
    best = np.full((len(old), len(new)), -np.inf)
    angles = np.zeros(best.shape, dtype=int)
    for k in range(4):
        # Integer centering before rotation can differ by one pixel from
        # centering after rotation. Align in the orientation being compared.
        rotated = np.rot90(new, k, axes=(1, 2))
        candidate = describe(np.stack([center_ink(page) for page in rotated]))
        z = np.full(best.shape, params[-1])
        for w, a, b in zip(params[:-1], reference, candidate):
            z += w * (a @ b.T)
        improved = z > best
        angles[improved] = 90 * k
        best[improved] = z[improved]
    return expit(best), angles


def _choices(scores):
    """Stable best and second-best candidates, with zero as the null baseline."""
    # The matcher produces finite floating-point probabilities. Two stable
    # argmax selections avoid sorting every candidate when only two are used.
    # Keep the previous behavior for other arrays (including nonfinite values).
    if scores.shape[1] < 2 or scores.dtype.kind != "f":
        order = np.argsort(-scores, axis=1, kind="stable")[:, :2]
        ranked = np.take_along_axis(scores, order, axis=1)
        gaps = ranked[:, 0] - (ranked[:, 1] if ranked.shape[1] == 2 else 0)
        return order, gaps

    # Limit the scratch matrix to roughly one million entries. In particular,
    # matching in the reverse direction must not copy an entire transposed
    # score matrix. Row selections and their stable tie order are independent.
    order = np.empty((len(scores), 2), dtype=np.intp)
    gaps = np.empty(len(scores), dtype=scores.dtype)
    chunk = max(1, 1_048_576 // scores.shape[1])
    for start in range(0, len(scores), chunk):
        stop = min(start + chunk, len(scores))
        block = scores[start:stop]
        if not np.isfinite(block).all():
            ranked_order = np.argsort(-block, axis=1, kind="stable")[:, :2]
            ranked = np.take_along_axis(block, ranked_order, axis=1)
            order[start:stop] = ranked_order
            gaps[start:stop] = ranked[:, 0] - ranked[:, 1]
            continue
        work = block.copy(order="C")
        rows = np.arange(len(work))
        first = np.argmax(work, axis=1)
        largest = work[rows, first]
        work[rows, first] = -np.inf
        second = np.argmax(work, axis=1)
        order[start:stop, 0] = first
        order[start:stop, 1] = second
        gaps[start:stop] = largest - work[rows, second]
        del work
    return order, gaps


def match(old, new, min_score=.65, min_gap=.08):
    """Accept only reciprocal, well-separated pairs. None marks a blank page."""
    left = [i for i, p in enumerate(old) if p is not None]
    right = [i for i, p in enumerate(new) if p is not None]

    def initial(pages):
        return [dict(page=i, state="blank" if p is None else "unpaired", candidates=[])
                for i, p in enumerate(pages, 1)]

    result = dict(before=initial(old), after=initial(new), model=None,
                  thresholds={"score": min_score, "gap": min_gap})
    if not left or not right:
        return result
    refs = np.stack([center_ink(old[i]) for i in left])
    queries = np.stack([new[i] for i in right])
    params = fit(refs)
    result["model"] = dict(weights=dict(zip(CHANNELS, params[:-1].tolist())),
                           intercept=float(params[-1]), training_pairs=min(len(refs), 64) * 16)
    scores, angles = score_pairs(refs, queries, params)
    forward, left_gap = _choices(scores)
    reverse, right_gap = _choices(scores.T)

    def decide(rows, indices, others, values, turns, top, back, gaps, opposite_gaps):
        for i, index in enumerate(indices):
            j = top[i, 0]
            record = rows[index]
            record["candidates"] = [
                dict(page=others[k] + 1, score=round(float(values[i, k]), 6),
                     rotate_after_ccw=int(turns[i, k])) for k in top[i]
            ]
            record["gap"] = round(float(gaps[i]), 6)
            record["reverse_gap"] = round(float(opposite_gaps[j]), 6)
            if values[i, j] < min_score:
                record.update(state="unpaired", reason="low score")
            elif back[j, 0] != i:
                record.update(state="review", reason="not reciprocal")
            elif gaps[i] < min_gap:
                record.update(state="review", reason="close scores")
            elif opposite_gaps[j] < min_gap:
                record.update(state="review", reason="reverse tie")
            else:
                record.update(state="paired", partner=others[j] + 1)

    decide(result["before"], left, right, scores, angles, forward, reverse, left_gap, right_gap)
    decide(result["after"], right, left, scores.T, angles.T, reverse, forward, right_gap, left_gap)
    return result
