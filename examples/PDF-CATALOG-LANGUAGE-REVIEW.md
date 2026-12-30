# Retain the explicit default PDF language through page transfers

A page transfer may retain visible content and extracted text while losing
catalog-level declarations. The [W3C PDF16 technique](https://www.w3.org/WAI/WCAG22/Techniques/pdf/PDF16.html)
identifies the `/Lang` entry in the PDF document catalog as one way of
specifying the default language. This metadata comparison does not prove
accessibility, content language, tagged structure or reader behavior.

For a small trusted PDF (up to 32 MiB, 1,000 pages), compare a separately
approved original with the received PDF. Install `pypdf` and run from the
extracted development source:

```sh
python -B -m examples.pdf_catalog_language_review approved.pdf received.pdf --require-approved-sha256 APPROVED_SHA256
```

The source must declare a supported language. The checker compares the
explicit literal catalog tag case-insensitively, reports `same`, `missing`
or `changed`, and records both PDF digests. It supports bounded ordinary
language-tag spellings, not a full BCP 47 registry or alias validator. It
does not infer the language from text, inspect per-structure or per-content
language overrides, alter files or claim compliance with WCAG. Exit 0 means
matching declaration, 1 means missing or changed, 2 means unavailable or
unsupported evidence.

## Native controlled comparison

The same fictional one-page report was generated with three deliberately
chosen catalog language declarations, `en-US`, `fr-FR`, and `zh-CN`.
The short page text is identical in all cases; this experiment checks the
declaration, not the true language of that text. Actual pypdf 6.21.4 and
7.4.2 and PyMuPDF 1.26.6 independently inspected all variants; in each
version all 15 page pixel hashes and extracted text values were equal.

| Page transfer | Declaration matches | Pixel/text matches |
| --- | ---: | ---: |
| pypdf complete-document clone | 3/3 | 3/3 |
| pypdf append to a new document | 0/3 (missing) | 3/3 |
| PyMuPDF insert_pdf into a new document | 0/3 (missing) | 3/3 |
| Explicitly set the approved tag after append | 3/3 | 3/3 |
| Explicitly set a different tag after append | 0/3 (changed) | 3/3 |

The matching positive controls demonstrate the declaration check, not a
universal prescription to assign a source document's language to a mixed
or altered delivery. The owner must approve the intended document-level
language. This is a scoped page-transfer acceptance observation, not a
claim of a new bug in the library.

Reproduce the actual native comparison (no external PDFs required):

```sh
python -m pip install pypdf==6.21.4 pymupdf==1.26.6 reportlab==4.4.10
python -B -m examples.pdf_catalog_language_replay
python -B -m unittest discover -s tests -p test_pdf_catalog_language_review.py
```

Repeat with pypdf 7.4.2 separately. [Recorded observations](pdf-catalog-language-observed.json)
contain the declaration outcomes and pixel/text equivalence booleans.
