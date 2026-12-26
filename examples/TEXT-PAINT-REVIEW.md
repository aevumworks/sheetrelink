# Extractable sheet text does not prove a visible sheet label

PDF text extraction may include explicitly nonpainting text such as OCR
text layers. It can also include text that was painted but later covered.
A sheet number extracted from text is therefore a manual-review lead, not
proof of what a reader sees. [PyMuPDF's text tracing reference](https://pymupdf.readthedocs.io/en/latest/functions.html#Page.get_texttrace)
exposes the text operation type and opacity, but those properties alone
cannot establish visibility after the whole page has rendered.

## Native synthetic comparison

ReportLab generated three fictional 240×160 point pages. All contain
the painted label S-101. One also contains a nonpainting S-999 (text
render mode 3); one paints S-999 and later covers it with a white
rectangle over an otherwise blank area. The PDFium and MuPDF renderers
each produced exactly identical RGB bytes across their own three
renders. Both native text extractors returned S-999 in the two extra-text
controls, and not in the baseline.

| Variant | S-999 extracted | Explicit ignore-text span | Positive paint-mode candidate |
| --- | --- | --- | --- |
| Baseline | no | 0 | 0 |
| Nonpainting text | yes | 1 | 0 |
| Covered painted text | yes | 0 | 1 |

The covered-text control is particularly important: a drawing operation
is not proof of final visual appearance. This is a fixture about the
limits of metadata/text evidence, not a claim about a real drawing
database or a method for changing an approved document.

## Read-only manual-review helper

```sh
python -m pip install pymupdf==1.26.6
python -m examples.text_paint_review example.pdf --page 1 --label S-101
```

For one explicit whole text span, classify exact ASCII text into
ignore-text operation, zero opacity, positive fill/stroke paint-mode
candidate, or unknown. It reports only counts and page number, not raw
extracted text. It always returns visibility_certified false. It does
not resolve page display layers, text segmentation, bounding boxes,
occlusion, raster OCR, inherited clipping, annotations, or actual
title-block meaning. A label split across multiple spans is not
reconstructed. Results should not automatically accept a match.
Trusted local PDF up to 64 MiB only; keep private sheet IDs local.
The command does not edit or publish the PDF.

```sh
python -m unittest discover -s tests -p test_text_paint_review.py -v
```

The native test uses PyMuPDF 1.26.6 and PDFium, verifies each renderer's
bytes independently, checks the two extractors, and verifies that the
review command leaves the inputs unchanged.

## Painted glyphs and extracted Unicode are also different evidence

Even when a text operation has positive fill opacity, its extracted
Unicode depends on font character mapping. An independent native synthetic
comparison used one invented Helvetica label S-101. Two controls added
explicit font Unicode maps, one retaining the label and the other reporting
a different logical string. All three had identical decoded page content
streams; the two native renderers produced byte-identical pixels within
each renderer. The three text extractors (pypdf 6.21.4, MuPDF 1.26.6 and
PDFium 5.13.0) agreed on the following extracted labels:

| Synthetic variant | Visible glyphs (same raster as baseline) | Extracted text | Positive paint-mode candidate |
| --- | --- | --- | --- |
| Original | S-101 | S-101 | S-101 |
| Equivalent Unicode map | S-101 | S-101 | S-101 |
| Different Unicode map | S-101 | S-999 | S-999 |

The last control shows that independent extractors agreeing on a label,
and even a positive paint-mode trace, do not certify the visible glyph
identity. A raster match does not certify unchanged extractable text.
Use a human-verified visible label (or independent validated OCR evidence)
and an explicit receipt for the required searchable label separately.
The read-only helper remains a diagnostic; it changes no PDF and
does not resolve font glyph semantics. The native regression uses
fictional data only, not real plans or signed documents.
