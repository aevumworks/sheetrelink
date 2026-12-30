# What v0.1.0 was tested on

All counts below refer to runs on Windows with Python 3.13.9, NumPy 2.4.4, SciPy 1.18.1, Pillow 12.2.0, pypdfium2 5.15.2 and ReportLab 5.1.0. PDF rasterizers and floating-point libraries can shift scores slightly. Both tests used the default thresholds.

## Synthetic stress set

From the source root, run `python bench.py`. The script creates 41 before pages and 43 after pages in a temporary directory. The layout seeds 1001–1040 are separate from the demo and development examples. Each retained drawing has an edited partition and revision mark, a random quarter turn and a shift of up to seven PDF points per axis. The pages are shuffled. Two of the revisions appear twice. Each document also contains a blank page.

| Observation | Result |
| --- | ---: |
| Unique retained sheets linked to the correct page | 34 / 34 |
| Correct rotations among those links | 34 / 34 |
| Incorrect links or accepted duplicate groups | 0 |
| Old sheets flagged for review | 2 |
| New sheets flagged for review | 4 |
| Unpaired nonblank sheets on each side | 4 |
| Unique links found by pairing the same page numbers | 0 / 34 |

The page-number comparison illustrates this particular permutation. It does not measure an advantage over other visual matchers. All these plans come from one generator. This test checks expected behavior under controlled changes, not field accuracy.

## Replay a public scan

The [US Library of Congress scan of HABS MA-1033](https://tile.loc.gov/storage-services/master/pnp/habshaer/ma/ma0200/ma0255/data/ma0255data.pdf) contains nine pages of historical material on the Mary Fiske Stoughton House, including text and a plan. The scan is not bundled. The file used here had SHA-256 `375a98ecafdb245bd828a1b23285bf153ee731c75de06dda78253d183f72131c`.

To recreate this check, download the file as `ma0255data.pdf` in a scratch directory. Install the optional test dependency with `python -m pip install pypdf==7.3.1`. Run the following Python in that directory.

```python
from pypdf import PdfReader, PdfWriter

source = PdfReader("ma0255data.pdf")
out = PdfWriter()
for i, number in enumerate([9, 3, 5, 1, 7, 4, 2, 8, 6]):
    out.add_page(source.pages[number - 1]).rotate((i % 4) * 90)
out.write("turned.pdf")
```

Run `python -m sheetrelink match ma0255data.pdf turned.pdf --out replay`. The observed partners in before-page order were `4, 7, 2, 6, 3, 9, 5, 8, 1`. All nine partners and corrective rotations agreed with the transformation. This is a reorder and rotation check on the same scan. It does not test two independent revisions.

## Known failure modes

The development trial exposed a sensitivity to translation. With an artificial one-pixel shift on the 96 × 96 maps, only 16 of 30 known links survived the thresholds. Centering the ink before feature extraction recovered those 30 links. That trial informed development and is separate from the stress set.

The small classifier learns within each job. Its synthetic training edits cover modest changes. Repeated templates can dominate the visual descriptors, and different old pages may actually be near-identical negatives. Review possible missed links as well as automatic links. Never use a score as construction approval.

## Later stress replay: the same scan, re-rasterized and recompressed

Separate from the v0.1.0 Windows results, we tested the pinned nine-page
LOC scan above on Linux with Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0,
Pillow 13.0.0, pypdfium2 5.13.0 and ReportLab 4.4.10. The source bytes
matched the recorded SHA-256. Run from the source root:

```sh
python examples/rescan_replay.py ma0255data.pdf --out rescan
```

This creates three new image-only PDFs from the same source, reorders pages
using the fixed order above, applies quarter-turns, and runs the unchanged
matcher at its default thresholds. It writes normal pair reports and a
`summary.json` comparing accepted pairs against the known transformation.
It refuses an unexpected source hash or nonempty output directory.
No PDF bytes are bundled.

| Transformation | Correct automatic pairs | Wrong automatic pairs | Unresolved old pages | Correct quarter-turns among accepted correct pairs |
| --- | ---: | ---: | ---: | ---: |
| 150 DPI, grayscale JPEG quality 70 | 8/9 | 0 | 1 | 8/8 |
| 72 DPI, JPEG quality 35, asymmetric edge crop | 5/9 | 0 | 4 | 5/5 |
| Same low-resolution crop with +1.5° skew before quarter-turn | 6/9 | 0 | 3 | 6/6 |

The asymmetric crop removes 1% left, 2% top, 3% right and 1% bottom,
rounded to whole pixels. The JPEG quality values are Pillow encoder
settings, not measured scanner quality. As in the original replay, this
is a controlled alteration of the same nine pages rather than independent
drawing revisions. The conditions change more than one variable at once;
the results do not isolate the effect of DPI, crop or compression.
The quarter-turn check excludes the 1.5° skew (the matcher does not deskew).

Even the higher-resolution transform left original page 9 unresolved,
despite its true partner ranking first (score 0.545206, below 0.65).
The low-resolution crop also left page 7 unresolved with the wrong page
ranking first. The conservative thresholds prevented incorrect automatic
links in these runs, but zero wrong links on these three transformations is
not a statistical guarantee. Do not lower thresholds solely to increase the
number of automatic pairs. Check unresolved sheets against the originals.
The observed increase from five to six matches under skew is not evidence
that skew improves matching in general.

## Fix: center ink after applying each candidate rotation

A later check exposed that integer centering and quarter-turn rotation
did not commute. On a seeded set of 1,000 synthetic asymmetric ink maps,
the previous center-then-rotate order disagreed with the reference's
centered map in 505 cases at 90°, 766 at 180° and 515 at 270°.
Rotating first and then centering in the candidate orientation gave exact
map equality in all 4,000 comparisons (including 0°). This is an invariant
for exact raw-map rotations, not for separately rasterized pages.

This can matter for duplicate detection: one synthetic asymmetric map
and its exact rotated copy previously scored 0.928570 and 0.814129
against the same source. The 0.114442 gap was enough to accept one
of the otherwise indistinguishable copies. The corrected order ties
both scores and sends both candidates to review.

A separate replay treats each of the nine LOC scan's raw ink maps as an
original, and compares it with two candidates: itself and the same map
quarter-turned by 90°, 180° or 270°. That gives 27 cases, without
re-rasterizing the PDF or creating independent drawings.

```sh
python -m examples.rotation_center_replay ma0255data.pdf
```

| Exact-map duplicate replay | Unequal candidate scores | Incorrectly accepted a duplicate | Review |
| --- | ---: | ---: | ---: |
| Previous center-then-rotate (`ec9a290`) | 14/27 | 2/27 | 25/27 |
| Rotate then center | 0/27 | 0/27 | 27/27 |

The standard synthetic stress set still matched 34/34 unique retained
sheets with correct rotations and no wrong or ambiguous accepted pairs.
The three re-rasterized LOC runs above kept their 8/5/6 correct-pair
counts and zero wrong automatic pairs (one unresolved status changed from
review to unpaired). A second controlled re-rasterization replay of eight
[FP-24 FHWA section 157](https://highways.dot.gov/federal-lands/std-drawings/Std157.pdf)
pages (same 150/72 DPI transformations; order 8,3,5,1,7,4,2,6)
produced no automatic pairs in any of the three conditions before or after.
That negative holdout emphasizes that this is a targeted duplicate safety
correction, not a general recall improvement on repeated templates.
No thresholds were changed.

## Minimum supported Python installation

A fresh Linux x86-64 **CPython 3.10.22** virtual environment installed the
current source (commit `0897c0f`) and optional `pypdf==6.21.4`.
The resolver selected NumPy 2.2.6, SciPy 1.15.3, Pillow 12.3.0,
pypdfium2 5.16.0 and ReportLab 5.1.0. The dependency check passed.
The installed console command ran outside the checkout and reproduced
the fictional demo's 3 accepted pairs in both directions. All 62 local
tests passed, with the optional PDF review dependency present.
This is a Linux minimum-version compatibility check, not evidence of
Windows/macOS execution. The source workflow requests additional CI
coverage; that is separate from this observed result.

### Bounded synthetic training-map retention

The matcher uses up to 64 input maps and 1,024 synthetic training pairs.
It now generates the same deterministic positive/negative sequence in
64-pair batches rather than retaining all augmented maps until training.
The feature matrix, labels, optimization and matching thresholds are
unchanged. A test independently materializes the reference features,
compares fitted parameters for 1, 7 and 64 pages, and checks the full
generated JSON, CSV and PDF review files against the streaming path.

Run the optional CPU-only allocation replay from the extracted checkout:

```sh
python -B -m examples.training_memory_replay
```

On Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0, one direct
previous-source versus current-source comparison at 64 sample pages
measured `tracemalloc` peaks of 59,016,826 and 30,472,930 bytes
during fitting (about 48% lower), with bit-identical parameters.
The reproducible replay's retain-all control measured 54,208,866 bytes
versus 30,472,930 bytes for the streaming path, with identical outputs
at all three sizes. Single-page jobs show little difference. These
measurements track allocations during fitting, not whole-process RSS,
PDF rendering memory or cross-platform performance guarantees. Timing
and allocator values vary; equality of the fitted parameters is the
required invariant.
