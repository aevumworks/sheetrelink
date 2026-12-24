# Independent-publisher drawing replay: City of Sparks

The city's [public bid detail](https://portal.sparksnv.gov/bids/bid/detail/253)
lists separate original and revised plan sets for a dog park (2023). The
original and Addendum 1 plan sets are each 17 pages. Download the two
documents from the public listing; no drawings are bundled here.

- [Original](https://portal.sparksnv.gov/bids/docs/download/1369)
- [Revised](https://portal.sparksnv.gov/bids/docs/download/1376)

The replay refuses other digests. Both published PDFs retain ordinal
order; we also permute the revised raster maps with a fixed 17-position
order. The matcher is unchanged and uses default score/gap thresholds.
The separate literal sheet-label heuristic only accepts one distinct
matching standalone text label per page and unique labels across each
document. Seven labels are comparable; the other ten links are not
independently established by this heuristic.

```sh
OPENBLAS_NUM_THREADS=1 python examples/sparks_revision_replay.py original.pdf revised.pdf
```

Observed on Linux from commit `3f598ab`: 17 accepted links, all agree
with original ordinals; seven independently comparable labels match,
zero mismatches or abstentions among those seven. In the controlled
permutation all 17 physical links are preserved. This is a second
separately issued procurement drawing publisher, not a universal
accuracy claim. The ten other accepted links are ordinal comparisons
only, not independent ground truth. No dimensions, drawing content,
engineering compliance or construction readiness are assessed.

## Follow-up: manually read numbered title blocks

The original text extraction was conservative because much of the drawing
text is not available as literal PDF characters. Separately, we rendered
the lower-right 20% of width by 15% of height of every page in each pinned edition and manually
read the drawing number (after the first experiment, not a blind review).
The two separately transcribed series both contain L1–L6, N-1, G-1, S-1,
D-1, W-1, W-2 and E1–E4 on pages 2–17. The cover on page 1 has no numbered
title block and is excluded from this check. This expands—not adds to—the
original seven automated comparable labels.

```sh
OPENBLAS_NUM_THREADS=1 python examples/sparks_visual_id_review.py original.pdf revised.pdf
```

Observed: all 16 numbered sheets match their manually read IDs in the
natural and controlled reordered runs; one accepted cover remains outside
the numbered-ID check. No title-block crops or drawings are redistributed.
This establishes alignment of these particular labels, not the correctness
of any drawing or universal model accuracy.
