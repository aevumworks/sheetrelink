# Page font resource binding after PDF stamping

[PyMuPDF #5388](https://github.com/pymupdf/PyMuPDF/issues/5388) reports that
a previously inserted form font can be mistaken for a page resource.
The synthetic replay generates four PDFs with actual PyMuPDF 1.26.6
and 1.28.2. The collision file returns normally from writing, but its
page-level `Tf` selects a font name declared only in the embedded form.
Both MuPDF and PDFium text readers miss the newly stamped footer.
A distinct font name or explicit page registration in the synthetic
fixture restores the declaration and exact footer text in both readers.
An unstamped control has no page `Tf`; it is not evidence that a required
footer exists.

| Fixture | Missing page-level binding | MuPDF/PDFium find exact footer |
|---|---:|---|
| Collision | 1 | no/no |
| Distinct font name | 0 | yes/yes |
| Explicit page registration | 0 | yes/yes |
| Unstamped | 0 | no/no |

The [1.26.6 report](pdf-page-font-scope-1266.json) and
[1.28.2 report](pdf-page-font-scope-1282.json) preserve native versions and
exact results. The repair is fixture-specific, not a production PDF editor.

## Read-only page-level declaration check

With pypdf installed, run:

```sh
python -m examples.pdf_page_font_scope delivered.pdf
```

The check inspects direct page content `Tf` selections against effective
page-level `/Resources/Font`, including inherited page resources.
It reports missing or non-dictionary targets, first page/operator ordinal
and source bytes' digest. An exit 0 means the **page-level declarations**
exist; it says nothing about nested forms, actual font encoding/glyphs,
expected footer content, rendering, or certified validity. Exit 1 means
an absent/non-dictionary binding, exit 2 means unavailable/invalid input.
The tool reads small trusted local PDFs only (64 MiB, 2,000 pages and
one million parsed operators); these are workload bounds, not adversarial
decompression guarantees. No document is altered.
