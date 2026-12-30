# Preserve PDF annotation navigation declarations through page transfer

The [Adobe PDF reference §8.4](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.7old.pdf#page=605)
describes explicit page annotation tab order, including row and column
order and the viewer's reading direction. The
[W3C PDF3 technique](https://www.w3.org/WAI/WCAG22/Techniques/pdf/PDF3.html)
explains why keyboard navigation matters. Equal rendered pixels, text and
widget counts do not establish that these declarations survived.

Compare an independently approved PDF page to the delivered page:

```sh
python -B -m examples.pdf_tab_order_review approved.pdf delivery.pdf --approved-page 0 --delivered-page 0 --require-approved-sha256 APPROVED_SHA256
```

The read-only checker compares an explicit approved row/column `/Tabs`
entry, literal catalog `/ViewerPreferences /Direction` presence/value, and
annotation count. Omitted direction is not treated as an explicit value,
even if a particular viewer's default would agree. Zero-based page
positions are caller-selected; a matching count is not widget identity.
Exit 0 means these declarations agree, 1 means changed or missing, 2
means unavailable or unsupported evidence.

## Native page transfer

Four fictional form pages cross explicit row/column order with left-to-right
and right-to-left direction. Each contains four visible form widgets.
Actual pypdf 6.21.4 and 7.4.2 and PyMuPDF 1.26.6 produce identical
classification across 24 page transfers:

| Transfer (four each) | Matching declarations | Observation |
| --- | ---: | --- |
| Complete-document clone | 4 | both retained |
| pypdf append to empty writer | 0 | page Tabs retained, catalog Direction absent |
| PyMuPDF insert_pdf into new document | 0 | both declarations absent |
| Explicitly restore approved declarations after append | 4 | both retained |
| Other Tabs value | 0 | changed page declaration |
| Other Direction value | 0 | changed catalog declaration |

Across all 24, native pixels, extracted text and widget count match the
source. Both pypdf and PyMuPDF independently read the explicit page and
catalog names. The controlled fixtures do not assert that every document
should copy the original direction, nor establish actual tab traversal
in any viewer. Mixed-source deliveries require an independently chosen
catalog direction.

```sh
python -m pip install pypdf==6.21.4 pymupdf==1.26.6 reportlab==4.4.10
python -B -m examples.pdf_tab_order_replay
python -B -m unittest discover -s tests -p test_pdf_tab_order_review.py
```

[Native observations](pdf-tab-order-observed.json) are replayed on both
pypdf versions. This is a bounded trusted-local-PDF declaration check,
not a PDF/UA or accessibility certification, reading-order verifier,
actual keyboard navigation test, or proof of retained form ownership.
