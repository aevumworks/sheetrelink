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
