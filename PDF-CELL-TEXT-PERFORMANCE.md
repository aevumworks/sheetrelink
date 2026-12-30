# Reuse a native text page for consecutive approved numeric cells

The existing dual-reader numeric-cell receipt keeps the exact literal
text extraction calls and same geometry admission. Consecutive cells
on one approved page share a PyMuPDF text page and a PDFium text page.
The original plan order is retained; returning to a previously visited
page starts a new group. Only one page group is held at a time. Neither
reader's clip/bounds decisions are replaced by inferred character boxes.

A locally generated fictional 20 x 20 numeric grid, 400 approved cells
on one unrotated 810 x 810 point PDF page, produced identical full
receipt reports (400 matched cells) on PyMuPDF 1.26.6 and pypdfium2 5.13.0.
Three alternating Python 3.12 trials gave median 10.837 s before and
8.425 s after (22.3% less time). This is a local native extraction
measurement, not a claim about arbitrary PDFs or either reader's
accuracy. The plan's non-overlap and page-extent validation still runs.

The interleaved three-page test verifies original approved ordinals,
a deliberate literal mismatch, and late out-of-page refusal.
Both existing pinned pypdf 6.21.4 and 7.4.2 CJK table replays remain
identical to their recorded observations.

```sh
python -B -m unittest discover -s tests -p test_pdf_cell_text_receipt.py -v
python -B -m examples.pdf_cell_text_replay
```
