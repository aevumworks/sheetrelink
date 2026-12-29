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
