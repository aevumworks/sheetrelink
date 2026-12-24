# Independent public teaching case: a known valve addition

[VJMAP's published exercise](https://vjmap.com/guide/drawing-cloud/review-change-case.html)
provides two small DXF files and describes a valve addition around V-04.
It names three review regions and four added entities. This experiment
uses the teaching files locally; it does **not** run or evaluate the
vendor's application, reproduce its region grouping, or claim equivalence
to entity-level CAD comparison.

Download the exercise from its official [ZIP link](https://vjmap.com/assets/drawing-cloud-valve-review.zip).
The archive is pinned by SHA-256
`aaff4471f822874cec8990f7a0c1a0658f611ed001275009e09dff51d2d48085`.
The original files, derived drawings and reports are not included in
this repository. The script accepts only the pinned archive, writes to
a new local directory, and requires additional plotting dependencies.

```sh
python -m pip install ezdxf==1.4.5 matplotlib==3.10.8
python -B examples/vjmap_valve_replay.py drawing-cloud-valve-review.zip --out local-valve-review
```

Independently comparing model-space signatures (including polyline
vertices and excluding bookkeeping handles) finds 28 unchanged,
0 removed and 4 added entities: two polylines, a circle and a label.
This is a narrow fixture-specific signature comparison, not a general
DXF comparator. Both files were plotted with ezdxf/Matplotlib at the
same physical page size, fixed world limits, black-on-white styling
and the identical verified world-to-page transform. We ran the
unchanged one-command SheetRelink packet on these two local PDFs.

The [observed aggregate report](vjmap-valve-observed.json) records:

- one accepted page pair, an unshifted 1200 × 624 overlay and seven
  generated artifact digests independently verified;
- 1,605 new-only ink pixels and zero old-only ink pixels;
- all 1,605 new-only pixels within the union of the independently
  derived added-entity bounds expanded by 0.2 drawing units for strokes
  and rasterization; every individual bound contains new ink.

Two independent fixed-template plots and packet runs produced byte-identical
source PDFs and overlay PNG. As a same-export negative control, comparing
the old plotted PDF to itself produced zero new-only and zero old-only pixels:

```sh
python examples/revision_review_packet.py local-valve-review/old.pdf local-valve-review/old.pdf --out local-valve-control
```

The overlay visually locates the added valve on the right-hand side.
Individual bounds overlap, so nonzero counts do **not** prove that
each entity was separately detected, nor are they additive. SheetRelink
still produces pixel overlays for a reviewer rather than CAD-entity
identification or automatic change-region assignments. Raster values
may vary with fonts and rendering versions; regenerate and inspect
the evidence in the local environment. No engineering decision,
measurement validation or approval follows from this exercise.
