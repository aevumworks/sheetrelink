# PDF presentation delivery: page timing and transition metadata

The [PDF reference](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.7old.pdf#page=598)
describes the page-level display duration (/Dur) and the transition
dictionary (/Trans). Static page comparison does not evaluate either.

Five original PDF page fixtures contain identical static text and
pixels: no timing, advance only, dissolve only, both, and directional
wipe. Transfer each through pypdf append (6.21.4) and PyMuPDF insert_pdf
(1.26.6). All ten copied pages retain identical rendered pixels
and extracted text. All five pypdf copies and the no-metadata PyMuPDF
control retain the literal declarations; the other four PyMuPDF
copies omit the explicit timing or transition entries.
This characterizes the tested transfer routes, not an allegation of
general PDF rendering failure or a test of actual viewer playback.

```sh
python -B -m examples.pdf_presentation_replay
python -B -m unittest discover -s tests -p test_pdf_presentation_review.py
python -B -m examples.pdf_presentation_review approved.pdf received.pdf --approved-page 0 --delivered-page 0 --require-approved-sha256 SHA256
```

Read only, explicit selected pages, independently pinned approved bytes.
Supports literal duration and a deliberately small transition profile
(Dissolve, Wipe, R; explicit wipe direction only). Distinguishes
absent declarations from explicit values; does not simulate timing,
infer general PDF semantics or expose document text.
