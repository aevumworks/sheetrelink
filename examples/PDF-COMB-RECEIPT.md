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
