# Declared paper size is a separate contract

SheetRelink's visual matching and aspect-ratio review are not checks of physical paper size or drawing scale. A PDF page can declare a different `UserUnit` while preserving all its content coordinates and MediaBox numbers. The PDF 1.6 reference defines the default user-space unit in multiples of 1/72 inch ([Adobe PDF Reference, page dictionary](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf#page=144)).

In a fictional one-page PDF 1.6 fixture (600 × 360 coordinate units), we preserved the decoded content stream and wrote `/UserUnit` values 1, 2 and 3. ReportLab 4.4.10, pypdf 6.21.4 and pypdfium2 5.13.0 were used. All three normalized maps and preview pixels were identical, all paired, and the existing aspect-ratio review correctly reported zero aspect warnings. The explicitly declared MediaBox sizes nevertheless differed:

| UserUnit | Declared MediaBox dimensions (pt) | Paper-size review |
| --- | --- | --- |
| 1 | 600 × 360 | same |
| 2 | 1200 × 720 | changed |
| 3 | 1800 × 1080 | changed |

Use the optional read-only helper on trusted local files:

```sh
python -m pip install pypdf==6.21.4
python examples/declared_paper_review.py before.pdf after.pdf out/pairs.json
```

It checks reciprocal accepted pairs only, reports sorted dimensions (orientation-independent) and returns 1 if any declared size changed or is unavailable. It does not change a pairing, infer print scaling, compare CropBox/TrimBox, measure objects, certify drawing dimensions or assess whether a physical size change is intentional. Invalid or unusually large numeric coordinates are out of scope; compare the original PDF with its explicit scale and known dimensions before relying on it. The example is capped at 32 MiB and 200 pages per input. No external drawings are included.

Test: `python -m unittest discover -s tests -p test_declared_paper_review.py -v`.
