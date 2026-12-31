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

## Review a trusted file rather than an in-memory fixture

Create an independently approved JSON plan with the SHA-256 of the exact PDF,
a one-based page number, crop coordinates in pdfplumber's page coordinate frame
(left, top, right, bottom), and literal expected rectangular rows. For example:

```json
{"pdf_sha256":"<64 lowercase hex digits>","page":1,"crop":[50,100,160,140],"rows":[["R0C0","R0C1"]]}
```

Record the SHA-256 of the approved JSON through a separate approval step, then run:

```sh
python -B -m examples.pdf_crop_grid_file_review trusted.pdf approved.json --require-approved-sha256 <approved-json-sha256>
```

The reader extracts the real file's selected grid; the expected cells must not
come from that same extractor. The source and plan remain unchanged. Exit
status 0 means the exact grid and edge-containment checks passed; 1 means a
discrepancy; 2 means no usable evidence (including stale source/plan identity).
Use only trusted PDFs and whole-cell crops; this is not a generic PDF validator,
a sandbox, or a table reconstruction tool. The native tests exercise 18 actual
files (14 matches, 4 connected-path discrepancies), Chinese/space paths,
changed source and plan, missing pages, and same-shape text mismatches.
