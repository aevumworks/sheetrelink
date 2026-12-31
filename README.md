# SheetRelink

**Find the same drawing in two PDFs, even when the sheet order changes.**

An architect sends back a revision. Sheet 3 moved to the front and turned sideways. Two other pages look identical. Before running a visual diff, you need to know which sheets belong together.

SheetRelink learns a small visual matching model from the earlier PDF on your CPU. It searches the entire revision in four orientations and sets uncertain matches aside for review. It works with raster scans and vector PDFs without page labels, OCR, model downloads or cloud calls.

[中文说明](README.zh-CN.md) · [Download a release](https://github.com/aevumworks/sheetrelink/releases) · [Reproduce the checks](docs/validation.md)

![First page of the generated report. Before 3 matches After 1 after a quarter turn. Before 5 has two equally strong candidates and stays unresolved.](docs/review.png)

**PDF positioning QA:** [Reproduce rotated crop-local rectangle placement](examples/PDF-CROP-RECT-REVIEW.md) with independent saved path and raster checks.

**PDF extraction QA:** [Whole-cell crop grid receipt](docs/PDF-CROP-GRID-RECEIPT.md) checks escaped edges and phantom cells; [four-corner containment](docs/QUAD-CONTAINMENT-REPLAY.md) verifies rotated convex-region membership. Both use synthetic controls.

## Try it on six fictional drawings

Use Python 3.10+ in a clean environment. From the extracted source directory, run

```sh
python -m pip install .
python -m sheetrelink demo --out demo
```

Open `demo/review.pdf`. Look at row 5 first. Both proposed pages score about **0.97**. The model leaves the partner empty because the two candidates are indistinguishable.

| Before | After | What to check |
| --- | --- | --- |
| 1, 2, 3 | 3, 4, 1 | The third pair needs a 90° counterclockwise correction |
| 4 | — | Removed from the revision |
| 5 | 5 or 6 | A duplicate blocks automatic pairing |
| 6 | — | Blank |
| — | 2, 7 | One new drawing and a blank page |

## Validation on separately published revisions

The current source includes a reproducible study of three separately issued
111-page public drawing sets from one county procurement. It uses the
unchanged default matcher and independent, publisher-specific candidate
sheet-ID extraction. No drawings are bundled.

| Comparison | Automatic pairs | Review / unpaired | Accepted pairs with a comparable matching sheet ID |
| --- | ---: | ---: | ---: |
| Original → Addendum 2 | 91/111 | 15 / 5 | 81/81 checked |
| Addendum 2 → Addendum 4 (frozen-method holdout) | 97/111 | 14 / 0 | 86/86 checked |

Ten and eleven accepted pairs, respectively, lack independently comparable
IDs. Both naturally issued revisions retain the same page order. In a
**controlled 17-position permutation of the latter revision's raster
maps**, all 97 accepted physical links remained the same. On the common
81 positions with comparable candidate IDs, the visual matcher returned
77 matching IDs and abstained four times; equal-ordinal matching returned
81 nonmatching IDs.

This is a same-publisher holdout and a controlled order test, not a
field-wide accuracy estimate or proof of every pair.
A separate [training-order sensitivity replay](examples/BEFORE-ORDER.md)
shows why reordering the older set is a different experiment. The review and
delivery examples are available in the source tree; the v0.1.1 release
contains the core matcher, not these later examples.
[Reproduce the field-data experiments](examples/README.md#field-data-replay-separately-issued-original-and-revised-drawing-sets)
· [Holdout and reorder results](examples/README.md#holdout-a-later-111-page-published-drawing-set-and-a-controlled-reordering).

A [separate City of Sparks replay](examples/SPARKS-REVISION-REPLAY.md) uses two 17-page publicly issued versions from another publisher. All 17 accepted physical links survive a controlled reorder; seven comparable literal labels agree. A separate unblinded manual title-block check confirms all 16 numbered sheet IDs (the cover is excluded).

## Match your own drawings

```sh
python -m sheetrelink match old.pdf revised.pdf --out results
```

Choose a new or empty output directory. The inputs stay unchanged. Once dependencies are installed the program runs offline. The report contains thumbnails of your drawings, so treat it with the same care as the originals.

- **review.pdf** shows each old page and its accepted partner, then unresolved new pages. The preview rotates accepted new sheets into the old orientation.
- **pairs.csv** contains a row for each page in both directions. To get one row per accepted pair, filter to `source=before` and `status=paired`. Use `partner` for downstream comparisons. `best_candidate` may be rejected.
- **pairs.json** records top candidates, both margins, decision reasons, thresholds and the learned weights. Page numbers start at 1. `rotate_after_ccw` always applies to the newer page.

### Ignore PDF annotations when they are not drawing identity

For PDF drawings whose comments or review marks are separate annotations,
try `--ignore-pdf-annotations` on a new output directory. PDFium excludes
annotations from both the matching input and review thumbnails. The report
records the render option and marks the thumbnails accordingly. By default
annotations remain enabled. Flattened marks baked into page content are not
removed, and this is not a general layer or form-content filter.

In a synthetic two-page experiment with duplicate underlying drawings,
large separate red rectangle annotations made two unique automatic links
possible with default rendering. With annotations disabled both links
correctly remained ambiguous. This is a deliberately strong control, not
an estimate of error rates on field drawings. Verify against original PDFs.

A second actual control uses [PyMuPDF's Document.bake](https://pymupdf.readthedocs.io/en/latest/document.html)
(1.26.6) to make the two sets of red rectangles permanent content in
temporary copies. All underlying drawings are deliberately identical.
Both original sets contain one annotation per page; baked copies
contain none. pypdfium2 5.13.0 renders the baked marks identically to the
visible live marks in this fixture, even with annotations disabled:

| Inputs, annotations disabled | Match decisions |
| --- | --- |
| Separate live annotations | Both pages remain in review |
| Baked rectangles | 1→2 and 2→1 paired |

The latter are visual pairs, not established drawing identities.
A zero annotation count and the ignore-annotations option cannot recover
information lost by flattening. Prefer original unflattened drawings
or independently verified sheet identifiers when review provenance
matters. The optional `python -m unittest discover -s tests -p test_annotation_render_option.py -v`
replay uses the pinned PyMuPDF version only; the matcher never bakes
or modifies the user's PDFs.

For a small project (up to 32 pages per edition), the [one-command revision review packet](examples/PAIR-PIXEL-OVERLAY.md#one-command-for-a-bounded-revision-review-packet) is a source-only pilot that combines matching receipts, unshifted overlay previews, a review PDF and an explicit unresolved-page inventory. It is not design-change approval.

## Optional: title metadata to help manual review

When two sheets look nearly identical or were substantially redesigned, an
independently checked title and unit system can help narrow the candidates.
The experimental [title review helper](examples/README.md) reads your page
metadata and the existing report. It never accepts a match or changes the
visual results.

The optional [explicit PDF label helper](examples/PDF-EXPLICIT-LABELS.md)
exports conservative literal page-label candidates and abstains on
reader-generated page numbers; these are manual review clues only.
The optional [accepted-link label audit](examples/ACCEPTED-LABEL-AUDIT.md)
flags repeated, inconsistent or incomplete labels even on accepted pairs.
The [font Unicode mapping and paint-mode replay](examples/TEXT-PAINT-REVIEW.md#painted-glyphs-and-extracted-unicode-are-also-different-evidence) demonstrates that three extractors can agree on a changed logical label while two renderers still produce identical pixels. Treat visible and searchable labels as separate review evidence.

A separate [PDF redaction and saved-revision replay](examples/PDF-REDACTION-REVISION-REPLAY.md) demonstrates why even two agreeing text extractors and two pixel-identical renders cannot establish removal of prior bytes: a fictional applied redaction saved incrementally retains the entire original PDF prefix, and a full rewrite without garbage collection retains the known synthetic marker spelling. The bounded fixture is not a redaction validator or a confidentiality guarantee.

The optional [full-page scan placed-PPI check](examples/FULLPAGE-SCAN-PPI.md)
measures one raster image's exact effective resolution in a narrowly
supported PDF. It reports unmeasured pages rather than guessing. No
official submission, signature or scan-quality approval is implied.

The optional [annotation review experiment](examples/ANNOTATION-REVIEW.md)
finds candidate locations for simple old text highlights on accepted
matching pages. It produces a read-only review queue, not migrated comments.

## How a page earns a match

1. Render each page in grayscale. Center the middle 99% of ink mass on a 96 × 96 map and reduce the influence of the outer frame.
2. Sample up to 64 nonblank old sheets. Make positive training pairs with small shifts, partial erasures and blur. Use different sheets and shuffled layout patches as negatives. Fit a nonnegative, regularized logistic regression to cosine similarities across five descriptors. No human labels or pretrained weights are required.
3. Score every old/new combination at 0°, 90°, 180° and 270°. Keep the best orientation. A pair must rank first in both directions, clear `--min-score 0.65` and beat the second candidate on each side by at least `--min-gap 0.08`. Increase either threshold to accept fewer automatic links.

The [stable top-two selection check](examples/TOP-TWO-RANKING.md) measures the ranking stage separately from PDF rendering and pair scoring. The [training memory replay](examples/TRAINING-MEMORY.md) measures anchor reuse and bounded descriptor batches separately from the full pipeline.

**Review** signals a close alternative or a conflicting reverse match. **Unpaired** means the score was too low or the other set had no usable pages. **Blank** means the image had very little measurable ink. Scores rank candidates within one run. They are not calibrated probabilities of correctness.

## Limits

Designed for light-background drawing sets with roughly consistent scales and margins. Repeated floor plates, faint scans, dominant title blocks, skew, substantial cropping and major redesigns can cause misses or false links. The model assumes most distinct old sheets are useful negative examples. Compare costs grow with the product of the two page counts. Start with a small set and verify proposed links before making decisions. SheetRelink maps pages and leaves change detection to your existing diff tool. A separate [synthetic pixel-registration replay](examples/PIXEL-REGISTRATION-REPLAY.md) illustrates why a small translation must be controlled before comparing rendered changes; it does not perform production change detection. A separate [receipted pair overlay pilot](examples/PAIR-PIXEL-OVERLAY.md) supports manual inspection of one accepted pair, with explicit translation and unexamined borders.

Separately, [verify stored numeric form fields against their rendered cell positions](examples/PDF-COMB-RECEIPT.md), including clipped text with correct stored values.

## Development

From the current source checkout, install the core and the optional PDF review dependency before running the full test suite:

```sh
python -m pip install . pypdf==6.21.4
python -m unittest discover -s tests -v
python bench.py
```

Without `pypdf`, the annotation, explicit-label and declared-paper-size tests can be skipped even when the suite reports success. The regular core installation deliberately does not require `pypdf`. These review helpers remain source-tree examples, not installed commands.

The [validation notes](docs/validation.md) separate the synthetic stress run from a public archive replay. To report a problem, include the thresholds, page numbers and a minimal example you are allowed to share. Please keep confidential drawings out of public issues.

[MIT](LICENSE) for the original code and generated demo. Runtime dependencies are installed separately and keep their own licenses, including [pypdfium2 and PDFium](https://pypdfium2.readthedocs.io/en/stable/readme.html#licensing).

### Default-render equality does not establish equality of optional PDF layers

A source-only [optional-content catalog review](examples/optional_content_review.py)
flags the presence of `/OCProperties` and counts explicit entries in the
catalog's declared group and default ON/OFF arrays. It does **not** infer
which layers are effectively visible, or which pages or objects use them.

```sh
python -m examples.optional_content_review approved.pdf delivered.pdf
```

Exit 1 requests manual layer review when either catalog declares optional
content; 0 means no catalog `/OCProperties` was observed, not proof of
complete PDF content equality or absence of hidden content. Exit 2
means the metadata review is unavailable. The command reads trusted local
PDFs, never modifies them, and returns only counts and declared base state
(not layer names or drawing content).

Actual PyMuPDF 1.26.6 authored four tiny PDFs with identical visible
base drawing and a distinct red rectangle in one optional-content group.
Using PDFium 5.13.0 through SheetRelink's actual `read_pdf` and independent
PyMuPDF rasterization, the two default-OFF drawings produce identical
rendered pixels despite different intended layer geometry. Independently
authored default-ON controls reveal the changed rectangles in both
renderers. Each catalog declares one group; pypdf 6.21.4 reports ON/OFF
entry counts (0/1 for OFF, 1/0 for ON). Originals are unchanged. This is
not a claim about arbitrary OCG/OCMD configurations or layer-aware
engineering comparison, and does not change the main match workflow.

### Visible drawing equality does not establish document attachment equality

For **trusted, small local PDFs** with document-level embedded files
(such as a supplementary data file), the optional source-tree review
compares the embedded entry name, filename fields and decoded byte digest.
It does not open or execute the attached file, write it to disk, or change
either PDF.

```sh
python -m pip install pymupdf==1.26.6
python -m examples.catalog_attachment_review approved.pdf received.pdf
```

In a synthetic native test, both PDFium 5.13.0 through SheetRelink's
actual matcher input path and PyMuPDF 1.26.6 rendered five PDFs identically.
Independent pypdf 6.21.4 read the original and changed embedded payloads
(`{}` versus `[]`, both two bytes). The review returned 0 for an unchanged
attachment, 1 for changed bytes, changed filename, or removed attachment,
and 2 for an unreadable PDF. Source bytes remained unchanged.

This checks only PyMuPDF's document-level embedded-file inventory; it
does not enumerate every PDF associated-file reference, annotation
attachment, portfolio property, link, signature or hidden drawing
object. Empty inventories are not proof of absence elsewhere in the
PDF. The helper refuses ambiguous names, more than 32 entries, PDFs
larger than 32 MiB and declared/observed totals exceeding 16 MiB.
These are acceptance bounds, not a hard decompression memory cap:
do not use this pilot for hostile PDFs. The visual matcher remains
unchanged, and no certified measurement or document approval is implied.

### A PDF page attachment can change without changing its icon or drawing

A file attachment annotation is separate from the document-level embedded
file catalog. Review the stored filename reported by PyMuPDF, decoded
payload digest, page ordinal, exact annotation rectangle and multiplicity
for trusted small local PDFs:

```sh
python -m examples.page_attachment_review approved.pdf received.pdf
```

A native two-page fixture with PyMuPDF 1.26.6 and independent pypdf 6.21.4
shows that replacing the attached two bytes `{}` with `[]` preserves both
page pixels and the rendered attachment icon. Moving the same bytes to
page 2, removing the annotation or adding a second identical annotation
also preserves all annotation-free page pixels. All six document-level
catalog inventories were empty. The page-attachment receipt matched the
unchanged control and detected every changed case, including duplicates
and the move with the same payload digest. Source bytes remained unchanged.

Exit 0 matches this explicit scope; 1 differs; 2 is unavailable. Reports
contain filenames, page positions and hashes, not attachment content.
This is a multiset of observed annotations, not a general PDF associated
file or portfolio audit, not a visual approval, and not a page-realignment
algorithm. The reader compares exact page-coordinate rectangles as
reported by PyMuPDF, not annotation appearance or access behavior.
Limits: 32 MiB input, 256 pages, 32 file attachments and 16 MiB total
declared/decoded bytes; these are review bounds, not a hard parser memory
cap. Do not use with hostile PDFs. Attachments are never written to disk
or executed.

### Check document-level and page-level attachments on the same PDF snapshots

For a trusted evidence package, the two attachment locations are distinct
requirements. Use one receipt to compare both against the same captured
local bytes:

```sh
python -m examples.attachment_delivery_review approved.pdf received.pdf --check catalog --check page
```

Each scope must be selected explicitly, and the JSON lists unchecked scopes.
The two input snapshot SHA-256 values identify the reviewed versions.
In an actual PyMuPDF 1.26.6 / pypdf 6.21.4 fixture, the original has a
catalog JSON attachment and a page annotation JSON attachment. The first
two pages have identical annotation-free pixels in all candidates.

| Received candidate | Catalog | Page | Exit |
| --- | --- | --- | ---: |
| Unchanged control | match | match | 0 |
| Catalog bytes changed | different | match | 1 |
| Page attachment bytes changed | match | different | 1 |
| Catalog payload moved to a page annotation | different | different | 1 |
| Catalog changed, page count exceeds explicit bound | different | unavailable | 2 |

An unavailable scope does not hide a detected change in the other.
Running only the page check matches the catalog-only change, explicitly
reporting the catalog as unchecked. The combined helper copies at most
32 MiB per trusted, quiet PDF to private temporary files and does not
alter the source. Its scope is the existing two PyMuPDF inventories, not
every associated-file reference, attachment authenticity, page alignment,
PDF integrity or engineering approval. The component limits and
non-hostile input requirement still apply. Filenames and digests remain
local; no attachment payload is extracted to disk or executed.

Reproduce with the pinned optional PDF dependencies:

```sh
python -m unittest discover -s tests -p test_attachment_delivery_review.py -v
```

### PDF text-widget value and rendered appearance are separate evidence

The default SheetRelink raster matching path does not initialize the
PDFium form environment. It pairs drawing content, not form state.
Even a renderer that draws form widgets can show an unchanged appearance
when the PDF's stored text-widget value differs.

For trusted small local PDFs, the optional source helper compares the
reported text value of an explicitly named widget without printing the
value or modifying either document:

```sh
python -m examples.text_widget_review approved.pdf received.pdf --field note
```

Native PyMuPDF 1.26.6 produced an invented text widget with an initial
value OLD, a variant changing only its stored /V to NEW, and a variant
regenerating the widget appearance for NEW. pypdf 6.21.4 independently
observed the field values. The actual SheetRelink PDFium 5.13.0 input
maps and previews matched all three. Explicitly initializing PDFium's
form environment, and independently using PyMuPDF's page pixmap,
both showed this distinction:

| Invented variant | Stored text | Form-rendered pixels versus original | Text-widget receipt |
| --- | --- | --- | --- |
| Original | OLD | identical | 0 |
| Changed /V only | NEW | identical | 1 |
| Updated appearance | NEW | different | 1 |

An additionally removed widget returns 1; a requested reference widget
that cannot be found returns 2. Comparisons are scoped to explicitly
selected unique text-widget names (up to 32), and return just field names
and statuses. Other field types, duplicates, unavailable values and
unreadable input are not accepted; unselected fields are not reviewed.
The trusted local pilot caps source bytes, pages and widget count but
does not promise resource limits for hostile PDFs. It is not a form
appearance validation or proof every field is represented, does not
evaluate XFA/JavaScript or validate digital signatures, and is not a
document approval or measurement service. No PDF is edited.

### PDF text-widget declarations can change without changing value or appearance

An optional extension to the text-widget receipt checks the parser-reported
field flags independently of the text value:

```sh
python -m examples.text_widget_review approved.pdf received.pdf --field note --compare-flags
```

A native PyMuPDF 1.26.6 fixture changed only the invented text widget's
`/Ff` declaration. In five variants (0, ReadOnly=1, Required=2,
NoExport=4, and all three=7), the text and PyMuPDF page pixels were
identical; pypdf 6.21.4 independently observed all five flag values.
The original value-only receipt accepted all five. The opt-in receipt
accepted only the unchanged control; the four changed declarations
returned 1. A combined value and flags change was identified separately.
This checks reported flags, not actual viewer enforcement, validation,
security restrictions or export behavior. It never edits either PDF.

For an explicitly stored integer declaration, use the stricter opt-in:

```sh
python -m examples.text_widget_review approved.pdf received.pdf --field note --compare-stored-flags
```

The stricter mode additionally needs pypdf. The selected reference and
received text widgets must be direct, standalone fields. The reference must contain an explicit nonnegative 32-bit integer
`/Ff`. The result distinguishes `not_integer`, `invalid_integer`,
`absent_default`, `changed` and `missing` from `same`. An omitted flag
can be a legal PDF default; it is not the explicit declaration sought here.
The numeric comparison above continues to accept equal parser-reported
flags. In a synthetic cross-parser test, real zero and an omitted flag both
had the same value and pixels as integer zero, but the stricter receipt
detected the declaration differences. It also refuses out-of-range stored
integers without relying on the parser-reported numeric value. This does not repair a file or
certify its form behavior; inherited fields are outside this profile.

### Same visible sheet, different internal cross-reference

A printed index or drawing callout may link to a different PDF page while
all rendered pages remain byte-identical. This source-only, read-only
example compares ordinary explicit local PDF page destinations at the
reported link rectangles on one independently selected source page:

```sh
python -m examples.internal_link_review approved.pdf received.pdf --source-page 1
```

In a synthetic three-page index, with PyMuPDF 1.26.6 and pypdf 6.21.4,
we created four variants without changing any page content: a link to
page 2, a link to page 3, no link, and an unsupported URI link. All four
had identical default SheetRelink/PDFium and independent PyMuPDF pixel
outputs; native PyMuPDF reported the different page destinations. The
pypdf review resolved each indirect destination page object independently:

| Variant | Pixel equality | Target-page review |
| --- | --- | --- |
| Approved page 2 link | Same | 0, match |
| Page 3 link in same rectangle | Same | 1, changed target page |
| Link removed | Same | 1, missing |
| URI instead of local page link | Same | 2, review unavailable |

The source page and target pages are **one-based ordinals**, not
persistent sheet identities; reorderings may legitimately change them.
Review only when the accepted page order is independently established.
The checker matches unique `Rect` coordinates as reported by pypdf in
PDF user space, not physical dimensions; it reports extra, missing or
changed ordinal links. It supports explicit internal destination arrays
in `/Dest` or `/A /GoTo` only, refuses ambiguous or unsupported link types
on the selected page and requires at least one approved link. It does
not compare destination zoom/location by default, validate other actions, follow
links, judge engineering content, or certify navigation behavior in an
arbitrary viewer. The example accepts trusted local bounded PDFs and
never writes either file. Run the native replay with:

```sh
python -m unittest discover -s tests -p test_internal_link_review.py -v
```

For a reordered delivery, compare navigation under a separately approved
one-to-one page correspondence instead of assuming ordinal equality.
Supply a JSON array whose entry `i-1` gives the received page ordinal
corresponding to reference page `i`, for example `[2,3,1]`:

```sh
python -m examples.internal_link_review approved.pdf reordered.pdf --source-page 1 --page-map approved-map.json
```

The optional quadrilateral declaration comparison is separate from view
parameters and target-page ordinals:

```sh
python -m examples.internal_link_review approved.pdf received.pdf --source-page 1 --compare-quad-points
```

In four original two-page PDFs, every link has the same enclosing Rect,
target page and rendered pixels. pypdf 6.21.4 writes a left-side group
of eight QuadPoints coordinates, a right-side group, no QuadPoints, or
two groups. Native PDFium 5.13.0 reports these respective groups exactly;
its `FPDFLink_GetLinkAtPoint` query nevertheless gives the **same**
results at all five sampled positions (outside/left/gap/right/outside).
The ordinary target-only check matches all four, while this opt-in
declaration check matches only the left-side approved control.

Use `--compare-view --compare-quad-points` to check both independently:
if both differ at the same unchanged target, the report says
`changed_destination_view_and_quad_points`. The check preserves missing
QuadPoints versus present groups and their literal parsed coordinate
order. Malformed/nonfinite arrays, or arrays exceeding 2,048 coordinates,
are unavailable, not presumed equivalent. It neither validates
quadrilateral geometry nor guarantees click-region behavior in any
viewer. It does not follow or execute links or compare all actions.
See the actual native fixture:

```sh
python -m unittest discover -s tests -p test_internal_link_quad_points.py -v
```

For document-level bookmark trees, the [bookmark destination review](examples/BOOKMARK-DESTINATION-REVIEW.md) checks ordered title, hierarchy level and local target pages, including an explicitly approved reorder map. Identical pages and bookmark titles alone can hide changed target pages. The [explicit bookmark view receipt](examples/BOOKMARK-DESTINATION-REVIEW.md#optional-explicit-view-operands-same-target-page-different-view) separately checks parsed local fit/XYZ operands even when titles, hierarchy, physical destination pages and rendered pages match.


The map must be an independently established complete permutation covering
both documents (up to 1,000 pages). The checker uses it for the source
page and each approved destination, so an equal raw target ordinal is
not automatically a match. It refuses incomplete, duplicate or invalid
maps; it does **not** infer or certify that the supplied correspondence
is correct. Reordered pages must preserve the link rectangle coordinate
system for this check; transformed rectangles are reported as missing
or extra, not automatically aligned.

Actual independent PyMuPDF and PDFium replay: reference pages INDEX/A/B,
received B/INDEX/A, with approved map `[2,3,1]`. The corresponding rendered
pages were pixel-identical. Reference INDEX page 1 links to A page 2.
The correct reordered INDEX page 2 links to A page 3; a stale target
ordinal 2 instead links back to INDEX. Native PyMuPDF reports those
actual destinations; the pypdf review matches the correct reordered link
and detects the stale target. Without the map, the correct file's
reordered source page would be judged missing. All three PDF inputs
and the map remain unchanged. This is a synthetic digital-document
comparison, not engineering verification, a viewer navigation guarantee,
or automatic approval of SheetRelink's page-matching suggestions.

### Same target page, different explicit destination view

Use the optional view check when the destination coordinates are also part
of the independently approved handoff:

```sh
python -m examples.internal_link_review approved.pdf received.pdf --source-page 1 --compare-view
```

A separate native PyMuPDF 1.26.6 / pypdf 6.21.4 fixture holds source link
rectangle, target page and both page rasters constant. Actual stored
PDF `/XYZ` values (PDF user space) differ:

| Candidate | Actual stored x, y, zoom | Page-only exit | With view check |
| --- | --- | ---: | ---: |
| Approved | 10, 130, 1.5 | 0 | 0 |
| Changed location | 30, 110, 1.5 | 0 | 1 |
| Changed zoom only | 10, 130, 2 | 0 | 1 |

PyMuPDF's resolved target points agree with the authored locations
(the fixture uses top-origin points 10,20 and 30,40); its high-level
`get_links()` reported zoom 0.0 in the actual initial replay despite the
stored pypdf destination values 1.5 and 2. The new option compares the
parsed destination array's mode and finite numeric/null parameters, not
a viewer's effective zoom, actual click, or a physical measurement.
The supported explicit modes are XYZ, Fit/FitB, FitH/FitBH, FitV/FitBV,
and FitR with the expected operand count. Unknown modes or unsupported
parameters make the view review unavailable. Page mapping only remaps
page ordinals; the destination coordinate frame must be independently
consistent. The old default output and behavior remain unchanged.

### Screen and PDFium printing-flag rasters are separate evidence

A PDF annotation may be visible on screen but omitted from the
printing-flag raster, or vice versa. The read-only companion compares
one explicitly selected physical page from each file under both native
PDFium rendering modes:

```sh
python -m examples.pdf_annotation_print_review approved.pdf received.pdf \
  --reference-page 1 --delivered-page 1 --scope both
```

Use `--scope screen` or `--scope printing` when the intended evidence
is that mode alone. The receipt independently reports all four
pair comparisons (screen/printing, annotations enabled/disabled)
and each file's annotation-enabled versus annotation-disabled
pixel difference within the same mode. Exit 0 means selected raster
scope matches, 1 differs, 2 unavailable. Annotations-disabled
comparisons are diagnostics, not mandatory input validation.

Actual PDFium 5.13.0 (engine 153.0.7999.0), one 100×100 synthetic page
with an identical red rectangle annotation; four PDFs written by
PyMuPDF 1.26.6 differ only in the selected annotation flag controls.
pypdf independently reads those flags and identical decoded page
content streams. Native PDFium's screen and `FPDF_PRINTING` rasters
at the same nominal 72 DPI gave:

| Stored annotation flags | Screen red rectangle | Printing-flag red rectangle |
| --- | --- | --- |
| 0 | Yes | No |
| Print (4) | Yes | Yes |
| NoView (32) | No | No |
| Print + NoView (36) | No | Yes |

All four annotation-disabled controls match within each render mode.
For instance, flags 0→4 preserve the screen raster but change
the printing-flag raster; flags 4→36 do the opposite.
Original bytes remain unchanged.

```sh
python -m unittest discover -s tests -p test_pdf_annotation_print_review.py -v
```

Trusted PDF inputs ≤32 MiB, up to 1,000 pages per document, selected
page dimensions ≤2048 PDFium units, disabled form rendering, one
nominal 72-DPI RGB snapshot in each mode, report only pixel counts.
This does not print, sign, verify legal signature validity, establish
physical scale, determine real printer output, infer which annotation
caused a raster difference, or certify a drawing. PDF page contents
and viewer/engine behavior beyond the tested modes may differ.

### Physical PDF pages and declared logical numbering are separate evidence

[Page label review](examples/page_label_review.py) independently reads
declared page labels with PyMuPDF and pypdf. It compares the approved
reference at the same physical page positions, without inferring
drawing identity or extracting layout. Seven fictional five-page
PDF variants have identical native page raster samples in all 35
observations, but their navigation labels differ.

Actual PyMuPDF 1.26.6 / pypdf 6.21.4:

| Delivery control | Receipt |
| --- | --- |
| Same effective Roman/decimal/prefixed labels, split declaration ranges | matches |
| Shift the middle two logical labels | different, physical pages 3 and 4 |
| Remove explicit decimal declaration | different, even when default numbers match |
| Duplicate logical labels | same-label comparison matches; optional uniqueness fails |
| UTF-16BE encoded Chinese prefix 附- | unavailable due to native reader disagreement |

For the last control pypdf's native writer stores an explicit
UTF-16BE PDF string, and pypdf reads the label as `附-1`.
PyMuPDF's observed page label string is `<FEFF9644002D>1`.
The receiver refuses to guess which projection is authoritative.
For a missing declaration pypdf reports physical decimal defaults
while PyMuPDF returns empty labels. Label presence is therefore
checked independently, not inferred from displayed strings.
See [pypdf's page label API](https://pypdf.readthedocs.io/en/6.21.1/modules/PdfWriter.html)
and [PyMuPDF's document API](https://pymupdf.readthedocs.io/en/2.0/document.html).
This is a version-specific observation, not a general PDF-reader
defect claim.

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4
python -B -m examples.page_label_review approved.pdf received.pdf --require-unique
python -B -m unittest discover -s tests -p test_page_label_review.py -v
```

Exit 0 means explicit labels match at the same physical positions
(and, with the optional flag, are nonempty and unique); 1 means
a difference; 2 means evidence unavailable, including absent
approved declarations or disagreement on explicit labels.
The JSON report lists positions and counts, not label values.
Read-only, trusted local PDFs up to 64 MiB and 2,000 pages each.
No reordering inference, PDF repair, printable page-number detection,
surveying, signing, or general PDF conformance claim.

#### Opt into an explicitly qualified third reader for Unicode labels

The strict default remains `pypdf-pymupdf`. A further native
replay with [pypdfium2 5.13.0's native PDFium reader](https://pypdfium2.readthedocs.io/en/stable/python_api.html) establishes a useful explicit
alternative for the tested Unicode prefixes:

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4 pypdfium2==5.13.0
python -B -m examples.page_label_review approved.pdf received.pdf --reader-pair pypdf-pdfium
python -B -m unittest discover -s tests -p test_page_label_pdfium.py -v
```

Five three-page synthetic label prefixes produce fifteen agreeing
pypdf/PDFium observations: Chinese `附-`, astral whale emoji,
accented Latin, literal angle-bracket text, and ordinary ASCII.
The original PyMuPDF projection disagrees for three Unicode prefixes.
In particular a genuine Unicode string and the **literal ASCII**
prefix `<FEFF9644002D>` produce the same PyMuPDF label string in
this version, while their actual PDF text strings and both other
readers distinguish them. Blindly decoding every hex-looking label
would corrupt the literal control. The explicit alternative pair
accepts the real Unicode self-control and rejects the literal,
changed numbering, and missing declaration controls.

This option does not silently outvote PyMuPDF. The report names
the selected pair and retains PyMuPDF's disagreement ordinals,
while the existing two-parser declaration presence check remains
required. All three readers consume one bounded in-memory byte
snapshot per PDF, eliminating a separate-file-reopen discrepancy
within this receipt. Recheck if the file later changes. These are
version-specific observations over authored controls, not an
assurance about every PDF string encoding or viewer; no labels are
rewritten, repaired, or silently normalized.

For whole-document concatenation, the [PDF merge navigation receipt](examples/PDF-MERGE-NAVIGATION-REVIEW.md)
checks original source order, page-render equality and resolved local
bookmark/link targets independently. Native pypdf and MuPDF reproduce a
collision where identical merged page images hide links to the wrong
source document. [Try the native synthetic merge trial](examples/PDF-MERGE-NAVIGATION-REVIEW.md#one-command-native-trial): `python -B -m examples.pdf_merge_trial` (pypdf and PyMuPDF).

[Independent PDF image sample receipt](examples/PDF-IMAGE-SAMPLE-REVIEW.md):
for a pinned original grayscale/RGB PNG and explicitly selected plain
PDF image object, compare pypdf and PyMuPDF decoded samples separately.
Six of 16 original packed-sample fixtures reproduce the reported
low-bit TIFF predictor extraction discrepancy; all 16 native PyMuPDF
arrays match. Read-only, not a visual or geometry guarantee, no
upstream fix claimed.

For the same bounded plain-image scope, [independently checked PNG export](examples/PDF-IMAGE-SAMPLE-REVIEW.md#export-the-selected-samples-even-when-the-original-png-is-unavailable)
reconstructs the packed TIFF predictor stream directly and requires exact
PyMuPDF agreement before exclusive output creation. All 16 native PDF
fixtures restore the original synthetic pixels, plus 384 arithmetic
controls. The trusted PDF source hash is required; no input is changed.

[Find image-object candidates before extraction](examples/PDF-IMAGE-SAMPLE-REVIEW.md#find-candidate-image-objects-before-extracting)
using `python -B -m examples.pdf_image_inventory received.pdf`.
Nine exact public sample PDFs yield 22 referenced objects, nine plain
Flate candidates and nine independently verified exports; no low-bit
TIFF predictor declarations in this selected corpus. References are
not painted-image counts; other declarations remain unqualified.

[Actual adaptive PNG predictor pairs](examples/PDF-IMAGE-SAMPLE-REVIEW.md#actual-public-adaptive-png-predictor-pairs-expose-a-separate-discrepancy):
four pinned public image pairs compare identical unpredicted samples
against explicit Predictor 15. Three low-bit pypdf arrays disagree
by 104,035 samples in aggregate; independent packed-byte reconstruction,
PyMuPDF and exported PNG all match each unpredicted array. The extractor
now supports the narrow plain-Flate adaptive PNG subset.

**Version boundary:** [actual released versus upstream pypdf replay](examples/PDF-IMAGE-SAMPLE-REVIEW.md#upstream-status-the-png-discrepancy-is-already-corrected-on-the-checked-main-revision)
shows that main at 94bc845 has already corrected all public PNG sample
differences, while the six synthetic TIFF predictor mismatches persist.
Both readers report 7.4.2; the exact decoder source, not merely its
reported package version, identifies the observation.

### Numeric PDF cells: text extraction is not cell membership

[pypdf #4720](https://github.com/py-pdf/pypdf/issues/4720) reports a
whole-page extraction change for non-embedded CJK fonts. A synthetic
three-cell ReportLab table with `HeiseiMin-W3` independently reproduces it:
pypdf 6.21.4 emits three lines, while 7.4.2 emits `8,80011,0001`.
The Helvetica control keeps separators in both versions.

The [selected numeric-cell receipt](examples/pdf_cell_text_receipt.py)
reads **explicitly approved rectangles** with PyMuPDF 1.26.6 and PDFium
5.13.0, comparing both readers to the expected numeric string. The
actual CJK fixture agrees in all three cells, despite ambiguous
whole-page text. Changed or absent cell content fails; reader
disagreement remains unavailable rather than silently guessing.

An independently prepared JSON plan uses top-left PDF points on an
unrotated full media/crop page (page numbers are one-based):

```json
{"schema":"sheetrelink.numeric-cell-text.v1","cells":[{"id":"amount-A","page":1,"box":[80,80,108.5,100],"expected":"8,800"}]}
```

```sh
python -B -m examples.pdf_cell_text_receipt received.pdf approved.json --require-plan-sha256 PIN
```

Exit 0 = both readers match every selected cell, 1 = agreed difference,
2 = unverified/disagreement or unsupported geometry. Leading/trailing
ASCII whitespace is ignored, not internal separators or numeric punctuation.
No extracted values are printed. This is selected text-extraction evidence,
not OCR, layout inference, authoritative measurement, table detection,
visible-pixel equivalence, or general PDF validity.

[Independent replay](examples/pdf_cell_text_replay.py) ·
[pypdf 6.21.4 observations](examples/pdf-cell-text-6214.json) ·
[pypdf 7.4.2 observations](examples/pdf-cell-text-742.json).

[PDF tab order and viewer direction](examples/PDF-TAB-ORDER-REVIEW.md): 24 actual page transfers with equal pixels, text and widget counts; only 8 retain the selected declarations.

[Page-level font resource review](examples/PDF-PAGE-FONT-SCOPE.md):
two real PyMuPDF versions silently save a stamp that references a font
registered only in a nested form. Independent MuPDF/PDFium text reads
miss the footer; a direct-page declaration check identifies the resource
failure even though PDF save returned success.

[Direct-page ActualText declaration receipt](examples/PDF-ACTUALTEXT-REVIEW.md):
identical rendered pixels and one reader's identical text do not prove
the same replacement-text declaration. Five native controls across two
PyMuPDF versions and pypdf, with independently pinned approved PDF
comparison and hash-only output (not PDF/UA certification).

### Explicit PDF default-language delivery receipt

[PDF catalog language review](examples/PDF-CATALOG-LANGUAGE-REVIEW.md) checks the selected default language declaration independently of page pixel/text equivalence. It is not accessibility certification.

### Explicit PDF print-preference delivery receipt

Two PDFs may have identical page text and raster output yet differ in catalog
print declarations. Compare selected explicit fields:

```sh
python -m examples.pdf_print_preference_review approved.pdf received.pdf \
  --field /PrintScaling --field /Duplex --field /PickTrayByPDFSize \
  --field /NumCopies --field /PrintPageRange
```

A two-page fictional PDF (text and rectangle on each page) emitted five
explicit declarations. With native pypdf 6.21.4, appending those pages to a
fresh writer dropped all five; cloning the document retained all five.
Independent MuPDF 1.26.6 catalog reads confirmed the declarations and both
page rasters and extracted texts were identical across the three files.
Native controls additionally change each individual declaration, and reject
unsupported selected values. Assertions run in ordinary and optimized Python.

The receipt distinguishes a missing declaration from an explicitly declared
value, even when a reader might choose a matching default. It compares only
approved, selected catalog preferences and does not predict actual printer
settings, output, scale or compliance. Page range is checked only as a bounded
explicit index array, not page identity after document reordering. A match
does not establish other document properties. Trusted local PDFs only.

Run `python -m unittest discover -s tests -p test_pdf_print_preference_review.py -v`.

[PDF presentation review](examples/PDF-PRESENTATION-REVIEW.md): 10 native page transfers, static text/pixels identical, four omit explicit presentation declarations. [Initial viewer layout review](examples/PDF-VIEW-LAYOUT-REVIEW.md): nine native booklet copies, six lose both explicit catalog declarations despite equal text/pixels.

[PDF choice options review](examples/PDF-CHOICE-OPTIONS-REVIEW.md): closed-combo pixels and selected values do not prove full export/display options.

[PDF extracted text review](examples/PDF-EXTRACTED-TEXT-REVIEW.md): 120 native extraction calls; a fixed-width glyph-origin control identifies 11 spacing differences on one version.
