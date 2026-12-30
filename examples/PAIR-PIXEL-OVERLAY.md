# Inspect one accepted pair as a rendered-ink overlay

This source-only pilot is intentionally narrow: create a matching receipt,
then select one accepted before-page for local review. It validates the
exact input and report bytes both before and after rendering, refuses a
nonreciprocal pair or unequal reported page dimensions after rotation,
and writes a new output directory. A receipt is not authentication.

```sh
python examples/pair_receipt.py run old.pdf revised.pdf pair-results
python examples/pair_pixel_overlay.py old.pdf revised.pdf pair-results --before-page 1 --out overlay-raw
```

The PNG shows shared dark ink in dark gray, old-only ink in red, new-only
ink in blue, white background, and unexamined border in light gray. It uses
one shared render resolution, up to 1200 pixels on the longer page side,
the recorded quarter-turn and annotation option, and a fixed grayscale
threshold. The JSON records counts and a bounded candidate translation.
The candidate is **not applied automatically**. Review the originals before
choosing a manual pixel shift, for example:

```sh
python examples/pair_pixel_overlay.py old.pdf revised.pdf pair-results --before-page 1 --out overlay-aligned --dy 4 --dx -6
```

The sign convention moves the newer rendered image in reference pixel
coordinates (positive y down, positive x right). An explicit shift compares
only the common area and marks excluded borders. This is not a drawing
change detector: antialiasing, redline colors, backgrounds, scale, skew,
repeated patterns and different PDF render settings can change pixels.
It does not measure dimensions or certify construction correctness.
The local output depicts the supplied documents; treat it as private
when the inputs are confidential. No uploads or original-file changes.

## Real public drawing replay: all 17 accepted pairs

With the [two pinned City of Sparks drawing editions](SPARKS-REVISION-REPLAY.md),
run the separate whole-set pilot from the repository root:

```sh
OPENBLAS_NUM_THREADS=1 python examples/sparks_overlay_replay.py original.pdf revised.pdf --out sparks-overlay-review
```

Observed on Linux at source commit `59f7f7d`: all 17 receipted pairs
produced overlays of 960,000 pixels; all PNG color counts independently
matched their JSON counts. All 17 whole-page translation candidates were
zero, and no candidate shift was applied. Sixteen pages had between 7
and 3,098 different binary ink pixels; page 3 had 133,959 (about 14%).
The outlier overlay shows local plan content differs broadly while the
title block and table still overlap. The experiment does **not** determine
whether differences arise from actual edits, local repositioning or
rendering changes. It flags a page warranting inspection, not 133,959
engineering changes. Even the seven-pixel page may contain a meaningful
small change. Do not use a pixel count as a correctness or approval rule.
The script saves all selected pages, not just the outlier; no source
drawings or generated real-project images are bundled.

## Collect selected overlays into a compact review PDF

```sh
python examples/overlay_review_report.py sparks-overlay-review/overlay-* --out selected-review.pdf
```

Supply 1–32 overlay directories explicitly. The notebook checks the actual
PNG colors against each JSON count, refuses duplicate page numbers and
never overwrites an existing output. A summary orders the supplied pairs
by the fraction of differing compared pixels, followed by one image and
legend per pair. It excludes unexamined borders from the denominator.
This is an ordering for inspection, not a severity ranking; the report
does not establish that every required pair was supplied, authenticate
the inputs or validate geometry. Keep the PDF private for private drawings.

## One command for a bounded revision review packet

```sh
python examples/revision_review_packet.py old.pdf revised.pdf --out review-packet
```

The optional source-only pilot accepts 1–32 pages per edition and creates
a new directory: the mapping PDF/CSV/JSON and input receipt, unshifted
overlay PNG/JSON for each accepted pair that can be rendered, the combined
overlay review PDF when available, and a final `packet.json` inventory
with SHA-256 digests of its listed artifacts. It lists every unresolved
old/new page and every refused accepted overlay. It never applies a
suggested translation or treats an unresolved page as unchanged.
Use `--ignore-pdf-annotations` if separate annotations should be excluded.

Exit 0 means all accepted overlay outputs were produced and at least one
exists, not that all pages matched or that design changes were approved.
Exit 1 means the overlay packet is incomplete or has no accepted pairs.
Exit 2 means invalid inputs or a failed run; a partially written directory
may remain without a final packet. All packets require manual review.
No output is uploaded; use approved local documents and keep them stable.

For an independently labeled CAD-to-PDF teaching exercise with a known
four-entity valve addition, see [the VJMAP replay](VJMAP-VALVE-REPLAY.md).
It validates local pixel location, not automatic entity or region detection.

The [flattened-hatching overlap control](HATCH-OVERLAP-REPLAY.md)
demonstrates why ignoring a large changed region is not equivalent to
verifying unchanged geometry.

## Explicit reviewer-declared page pair

When a reviewer independently knows the two page numbers, a low-score
automatic match need not prevent a separate visual review. The optional
manual route **never changes the automatic pairing or its thresholds**
and does not turn a low-score pair into an accepted model match.

```sh
python examples/manual_pair_overlay.py run old.pdf new.pdf --before-page 2 --after-page 4 --out manual-review
python examples/manual_pair_overlay.py verify old.pdf new.pdf --out manual-review
```

Both page numbers are required and one-based. Equal reported dimensions
after a caller-declared quarter-turn are required. Explicit options are
`--rotate-after-ccw`, `--ignore-pdf-annotations`, and bounded manual
`--dy` / `--dx` as in the existing overlay helper. The defaults use
zero rotation and shift; an alignment candidate is never auto-applied.

A new directory contains `manual-overlay.png`, `manual-overlay.json`
with `pair_origin: reviewer_declared`, and `receipt.json` binding the
two exact input PDFs and the two output files by SHA-256. Keep these
together. The receipt is not signed, does not verify the reviewer's
identity or the accuracy of the page declaration, and assumes stable
inputs during rendering. Verification returns 0 for matching bytes,
1 for changed bytes, or 2 for invalid/unreadable evidence. The manual
outputs are separate from the automatic review packet and do not claim
that any design change has been identified or approved.

The [flattened-hatch teaching control](HATCH-OVERLAP-REPLAY.md) has a
known pair which defaults to unpaired. The explicit 1-to-1 manual
command generated 25,403 changed ink pixels (993 old-only, 24,410
new-only), byte-identical to the independently generated fixture
overlay. Its input/output hashes passed; a changed metadata file and
swapped source roles were rejected. This restores a local visualization
for a declared page pair, **not** the occluded geometry information.

### Overlay composition performance

The binary ink classes use a two-bit index into the unchanged five-color
legend, including separate non-compared borders; this avoids four
full Boolean masks with scattered RGB writes. All output pixels and
counts remain exactly the same. A direct per-pixel oracle covers 100
small controls, various ink densities and positive/negative translations.

Local NumPy/CPython 3.12 control with two preallocated 950×1200 masks and
manual shift (-7,12), relative to 5b7870f, medians of five compositions
(excluding PDF rendering/registration/PNG encoding):

| Ink density | Before | After | Extra traced peak before | After |
|---:|---:|---:|---:|---:|
| 1% | 122.83 ms | 57.07 ms | 25,473,475 B | 7,970,788 B |
| 30% | 86.27 ms | 36.17 ms | 16,673,939 B | 7,970,788 B |
| 50% | 79.36 ms | 40.63 ms | 12,396,467 B | 7,970,788 B |
| 100% | 60.63 ms | 35.22 ms | 25,830,531 B | 7,970,788 B |

The complete RGB bytes and all five class counts agreed for every
control. This is composition performance, not a speed claim for the
whole drawing review or for the registration algorithm.
