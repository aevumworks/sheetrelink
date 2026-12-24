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

Only single-quad, axis-aligned highlights on an unrotated, uncropped
source page with a zero origin and default user unit are supported.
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
The three uniquely paired pages still match 1→3, 2→4 and 3→1 (the latter
needs a quarter-turn correction). The quote-only and ordinal controls
were checked separately on the six-highlight fixture: global unique
quote gives one correct candidate; ordinal lookup proposes one unsafe
candidate on the duplicated sheet. The combined method gives two
correct review candidates and four abstentions (missing quote, repeated
quote, unmatched sheet, duplicate sheet). The additional note is marked
unsupported. These are chosen synthetic cases, not estimated field
accuracy. Tests also reject a changed PDF after receipt creation,
unsupported geometry and a nonreciprocal page link.
