# Review old PDF highlights after pages move

A change in page order can disconnect a highlight from its original text.
[One reported PDF workflow](https://github.com/storytold/pdfcraft/issues/1599)
involves carrying review notes across document versions. Text-quote anchoring
is established practice; see the [W3C Text Quote Selector](https://www.w3.org/TR/annotation-model/#text-quote-selector).
This source-tree experiment combines a receipted SheetRelink page match
with a **read-only** quote lookup. It never transfers or approves annotations.

Install the existing SheetRelink dependencies and optional pypdf
(tested with pypdf 6.21.4 and pypdfium2 5.13.0):

```sh
python -m pip install . pypdf==6.21.4
python examples/pair_receipt.py run old.pdf new.pdf review
python examples/annotation_review.py old.pdf new.pdf review > annotation-review.json
```

The match folder must have a valid `receipt.json`; the review verifies the
exact PDF and report bytes before and after reading. The receipt is not
a signature and assumes files remain stable during a run. The source
annotation index counts entries in the original PDF page's annotation
array (one-based); form widgets are excluded. A candidate includes the
matched page, PDFium text index and length and candidate rectangles in
PDF page coordinates (left, bottom, right, top), not screen pixels.
The report omits selected text and comment bodies. Keep it private if
page locations or other metadata are sensitive.

Exit 1 means there are annotations requiring human review, including
unique review candidates; exit 0 means no non-widget annotation was found;
exit 2 means the comparison could not be completed. The tool makes no
changes to either PDF.

Only single-quad, axis-aligned highlights in the native PDF page coordinate
system on an uncropped source page with zero origin and default user unit
are supported. Metadata rotations that are multiples of 90 degrees are
allowed; arbitrary transforms, crop changes and nondefault units are not.
The selected quote must be printable ASCII, no leading/trailing
whitespace, up to 512 characters, and occur exactly once in the
source page. A target must be an accepted reciprocal page match and
contain just one exact, case-sensitive whole-word occurrence. Repeated or
missing quotes, unavailable target geometry, and unmatched or ambiguous
pages are left for review. Scans, OCR, ink, sticky notes, multi-line
source highlights, arbitrary rotations and semantic reanchoring are
outside the supported subset. A unique occurrence can still refer to
the wrong thing after an edit; inspect each candidate before taking action.

## Reproducible control

```sh
python -m unittest discover -s tests -p test_annotation_review.py -v
```

The test creates fictional before/after drawings using the original
SheetRelink demo, adds six text highlights and one unsupported note,
and runs the actual matching and review CLIs with default thresholds.
The three uniquely paired pages still match 1→3, 2→4 and 3→1. The
first annotated source page is rotated 90 degrees after highlights are
written; two correct review candidates and the original abstentions remain. The quote-only and ordinal controls
were checked separately on the six-highlight fixture: global unique
quote gives one correct candidate; ordinal lookup proposes one unsafe
candidate on the duplicated sheet. The combined method gives two
correct review candidates and four abstentions (missing quote, repeated
quote, unmatched sheet, duplicate sheet). The additional note is marked
unsupported. These are chosen synthetic cases, not estimated field
accuracy. Tests also reject a changed PDF after receipt creation,
unsupported geometry and a nonreciprocal page link.

## Independently provided text-heavy fixture (negative control)

We also ran the unchanged default SheetRelink and this review CLI on the
[public synthetic 10→12 page example supplied by the PdfCraft issue reporter](https://github.com/storytold/pdfcraft/issues/1599#issuecomment-6133008176).
The ZIP SHA-256 was `3035be9370aaf6ea2d1599a0d5304162986deca0b5d5b3ac0a4cb5b3848f293a`.
No fixture documents are redistributed here. Both input hashes matched
after the check.

- The visual matcher accepted **0 of 10** old pages; all scores were below
  the default threshold. All five highlights were consequently marked
  `page_not_paired`. No candidate was proposed or migrated.
- As a separate diagnostic, exact whitespace-normalized extracted page text
  with Python's sequence-similarity score ranked the reported counterpart
  first in all 10 cases. That diagnostic is not part of this tool.
- Even with the stated page correspondence, the strict quote lookup was
  unsuitable: three extracted highlight quotes included outer whitespace
  and two had no exact whole-word occurrence on their own source page.
  No quote or geometry was modified to force a result.

This is an independent example where the drawing-oriented visual method
and simple highlight restrictions do **not** solve the annotation task.
Text-heavy document migration is outside the supported scope; do not
lower thresholds to treat these results as successful migration.

## Source-page quarter-turn coordinate control

The raw highlight QuadPoints remain in PDF native page coordinates
when only page rotation metadata changes. Actual pypdf 6.21.4 and
pypdfium2 5.13.0 on a fictional 300 × 200 PDF with a TARGET label
and an independent distractor give the following exact readback:

| Page rotation | PDFium page size | Text read from original QuadPoints box |
| --- | --- | --- |
| 0 | 300 × 200 | TARGET |
| 90 | 200 × 300 | TARGET |
| 180 | 300 × 200 | TARGET |
| 270 | 200 × 300 | TARGET |

The text bounds remain native coordinates even as the reported page
dimensions swap. Do not apply display rotation to the raw QuadPoints
before passing them to PDFium in this subset. The actual paired-PDF
CLI regression now also rotates an annotated source page; the
same expected candidate/abstention inventory is retained, with
both input PDFs unchanged. Unsupported crop, nondefault units,
non-quarter-turn rotations and arbitrary quads still abstain.

## Text field default on reset

A filled-in form can preserve its current text and rendered pixels but lose
its original reset default. Use the existing text widget review with
both PyMuPDF and pypdf installed:

```sh
python -m examples.text_widget_review approved.pdf received.pdf --field quantity --compare-defaults
```

This compares the current parser-reported value and exact directly stored
text `/DV` in the selected standalone text field. It requires explicit
text defaults in the reference, not inherited fields or indirect objects.
An absent default, explicit empty default and different nonempty default
are separate declaration states. It reports only field names and status;
never default values. No reset or file update is performed by the receiver.
It can be combined with the existing `--compare-flags` and
`--compare-stored-flags` options.

Actual pypdf 6.21.4 and PyMuPDF 1.26.6 tests created four fictional
PDF candidates, all with identical current value and rendered pixels.
Only the unchanged explicit default matched. A separate in-memory reset
of the synthetic controls yielded 10, 99, empty, empty respectively.
The test also verifies ordinary PyMuPDF page insertion/current-value edit
and pypdf append preserve the declaration on this fixture; those operations
are not described as defective. Reset is never applied to real files.

```sh
python -B -m unittest discover -s tests -p test_text_widget_defaults.py -v
```
