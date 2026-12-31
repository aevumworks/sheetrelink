# Whole-cell crop grid receipt

A crop changes the page region, but a table extractor may still use edge
geometry associated with the original page. This can silently add empty cells.
Motivation: [pdfplumber #1449](https://github.com/jsvine/pdfplumber/issues/1449).

This example generates ordinary synthetic ruled tables with ReportLab 4.4.10.
The same grid is drawn with separate lines or as a connected orthogonal path.
It checks every contiguous rectangular selection with at least two cells in 3×3
and 3×4 grids, both with intentional empty cells and without. A separately
redrawn selected grid provides the third control, preserving original
row/column labels and coordinate frame. Every expected cell, including a
deliberate blank, is built from the synthetic source roster rather than the
extractor output.

Native pdfplumber 0.11.9 (pdfminer.six 20251230) and 0.11.11
(pdfminer.six 20260107) each produced:

| Route | Cases | Exact cell grid and no escaped edges | Cases with escaped edges |
|---|---:|---:|---:|
| Separate lines, crop | 150 | 150 | 0 |
| Connected path, crop | 150 | 4 | 146 |
| Independently redrawn selection | 150 | 150 | 0 |

The four successful connected-path cases were whole-table selections. Across
both versions, 900 extraction observations showed 292 connected-path crop
errors. The receipt independently checks exact grid position/text and whether
each observed edge bounding box stays inside the supplied crop. It is not an
edge-completeness proof, generic table recognition, clipping algorithm, or
certified geometric measurement. Curved boundaries, arbitrary crops, single
cells, and complex merged tables are outside the demonstrated scope.

Run `python -S -B -m unittest discover -s tests -p test_pdf_crop_grid_receipt.py`
for the independent receipt tests. In an isolated environment with one pinned
pdfplumber version and ReportLab 4.4.10, run
`python -B -m examples.pdf_crop_grid_replay` to regenerate the native evidence.
The expected results are the two JSON files in examples/.
