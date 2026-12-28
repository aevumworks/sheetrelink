# Replacement text declarations can differ with identical PDF pixels

Original one-page fixtures all paint `VISIBLE TOKEN`, and rendered
samples are byte-identical across each comparison. A direct-page marked
content property `/ActualText` is absent, states APPROVED, states WRONG,
uses a named page property dictionary, or states a CJK replacement.
Actual PyMuPDF 1.26.6 and 1.28.2 extract the replacement text; pypdf 7.4.2
extracts the visible-token text in every control. This is an observed
reader distinction, not a claim that either implementation violates
the PDF specification or a screen-reader conformance result.

The independent declaration receipt compares only direct page BMC/BDC/EMC
sequences with parsed ActualText, on each page and by marking ordinal,
depth and tag. Inline versus named property representations compare equal
when the selected text and sequence agree. Absent, changed and different
Unicode declarations fail even when pixels and a particular reader's
text agree. Malformed/unbalanced marked content and unresolved named
properties are unavailable, not passing.

```sh
python -B -m examples.pdf_actualtext_receipt approved.pdf received.pdf --require-approved-sha256 APPROVED_PDF_SHA256
```

Exit 0 scoped match, 1 scoped difference, 2 unavailable. The output
contains text hashes and character counts, not replacement strings.
Use independently retained approved PDF bytes and hash; inspect only
trusted bounded PDF files. This is not complete PDF text extraction,
PDF/UA certification, accessible reading order or markup correctness.
Form XObjects, structure-tree /ActualText, reader accessibility mapping,
rendering, and nested resource graphs outside page contents are not
checked. The approved comparison must define the intended scope.

[PyMuPDF 1.26.6 results](pdf-actualtext-observed-1266.json) ·
[PyMuPDF 1.28.2 results](pdf-actualtext-observed.json).

```sh
python -B -m examples.pdf_actualtext_replay
python -B -m unittest discover -s tests -p test_pdf_actualtext_receipt.py
```
