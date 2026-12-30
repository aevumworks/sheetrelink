# A correct stored form value can render incorrectly

[pypdf #4743](https://github.com/py-pdf/pypdf/issues/4743) reports
clipping in auto-font-size numeric comb fields. We tested actual pypdf
6.21.4 and 7.4.2, ReportLab 4.4.10 and independent PyMuPDF 1.26.6:
3/5/8 cells × 80/120/150pt widths × auto/12pt font × two versions =
36 saved PDFs. All stored values, widget definitions and rectangles
matched. All 18 automatic cases failed appearance acceptance;
all 18 fixed-size cases matched. In the reported 5-cell, 150pt case,
the stored 12345 extracted as 2345, and only two cells had dark
interior pixels. The fixed-size control extracted all five digits
at the designated cell centers and all five cells had dark pixels.

`sheetrelink.pdf_comb_receipt.review` is a narrow independent receipt
for an explicitly approved single unrotated page, one named numeric
fully occupied comb field and approved rectangle in PyMuPDF coordinates.
It compares field value and declarations to the expected values and
uses extracted glyph positions (per-cell center/containment) plus
dark interior raster coverage as corroboration. It is not OCR,
a general accessibility/visual quality certificate, a security check,
or proof for other fonts/renderers. In particular, choose a fixed
font size only after verifying the actual width and height.

```sh
python -m pip install pypdf==7.4.2 pymupdf==1.26.6 reportlab==4.4.10
python -B examples/pdf-comb-replay.py
```

The report contains synthetic digits only. No user documents were used.

## Verify a delivered PDF from an independently approved field policy

`approved.json` specifies a single named field, expected full numeric
value, approved rectangle in unrotated PyMuPDF page coordinates, and cell
count, for example:

```json
{"name":"code","expected":"12345","rect":[40,74,190,92],"cells":5}
```

```sh
python -m sheetrelink.pdf_comb_receipt delivered.pdf approved.json --require-approved-sha256 APPROVED_SHA256
```

Pin the policy independently. Exit 0 matches, 1 differs, 2 invalid or
unavailable evidence. Neither file is written; the CLI reports counts,
not the user's field digits.

The raster check now compares the same crop with annotations enabled
and disabled. Only newly dark interior pixels count toward a cell.
Overlapping widgets/annotations are refused. A constructed control
stores 12345, has all five page-content digits at the correct
positions, but contains an empty widget appearance stream. Text
extraction alone reports five correct cells. The independent
annotation-on/off raster check detects zero newly dark cells and
rejects this control in both tested pypdf versions. This does not
establish exact glyph identity or complete rendering fidelity for
arbitrary overlapping page content, fonts, or hidden text.

## Optional alphanumeric geometry-only profile

Use this independent policy when a field contains mixed printable ASCII,
or when the selected field is on a particular unrotated page of a
multi-page PDF. The original numeric profile above is unchanged and
continues to require raster corroboration.

```json
{"profile":"isolated-ascii-geometry-v1","name":"code","expected":"WM0a7","rect":[40,102,190,120],"cells":5,"page":1}
```

The page is zero-based, and the rectangle must be approved independently
in unrotated PyMuPDF coordinates. The same pinned-policy CLI accepts this
profile. It requires a unique direct standalone, fully occupied text comb
widget with a normal appearance stream. An in-memory clone isolates that
widget from siblings and page text. The report compares stored value,
glyph identity, glyph-box containment and center error (12% of a cell).
**This is geometry evidence only, not proof of visibility** in the original
page. The report always sets `visibility_verified: false`; it does not
replace numeric raster acceptance. No PDF is written or uploaded.

```sh
python -B examples/pdf-comb-geometry-replay.py
```

Actual synthetic replay with pypdf 6.21.4, 7.1.0 and 7.4.2,
PyMuPDF 1.26.6 and ReportLab 4.4.10: 216 saved PDFs; all had the
expected stored value and full isolated glyph identity. Each version
accepted 36 fixed-size controls and rejected 36 auto-size cases
(108/108 and 108/108 total). The fixture covers 3/5/8 cells,
72/150/240pt widths, 18/30pt heights and digits or mixed ASCII.
These results do not generalize to arbitrary glyph shaping, rotation,
partial fields, or a different renderer.

### Avoid rescanning identical raster rows

The numeric acceptance uses the same foreground threshold and exact
column-to-cell mapping, but skips raster rows that are byte-identical
with and without annotations. Once a cell has qualifying dark ink it
cannot become unpopulated; the routine can stop once all cells are true.
No threshold approximation or raster sampling is introduced.

A generated 1,200 × 250 pt numeric widget with eight digits and a fixed
12 pt font on a 1,500 × 600 pt page was checked using PyMuPDF 1.26.6,
pypdf 6.21.4 and ReportLab 4.4.10. Three alternating runs against
`af4a9e7` gave median complete receipt time 2.612 s before and
0.190 s after (about 13.7x in this large, predominantly blank fixture).
The full report matched: all eight cells contained qualifying ink
and correct extracted glyphs. The independent pixel oracle covers
equal, sparse and dense changes, threshold boundaries, offset/edge
cases and RGB/RGBA layouts. Smaller or densely marked fields need
not exhibit this speedup. The 18 existing native captured cases
remain byte-equivalent.

```sh
python -B -m unittest discover -s tests -p 'test_pdf_comb*.py'
```
