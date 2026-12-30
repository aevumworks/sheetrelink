# PDF copy acceptance: initial viewer layout and mode

A booklet or presentation PDF can retain every page pixel and text string
yet lose the catalog's requested initial layout and display mode.

In a local experiment on pypdf 6.21.4 and PyMuPDF 1.26.6, three synthetic
PDFs declare different pairs of PageLayout and PageMode. Each is copied via
full-document clone, page-only add, and page-only insert. All nine copies
have identical page text and rendered pixel bytes in PyMuPDF. The three
full clones preserve both declarations; all six page-only copies omit both.
This is a difference in delivery intent, not a claim that page-only copying
is defective: catalog behavior is separate from page content.

The independent receipt reads the two catalog fields from approved and
delivered bytes, requires the exact approved SHA-256, and distinguishes
changed, missing, added and unchanged explicit declarations. Explicit
defaults are not silently equated to absence. Unknown or non-name values
are unavailable (exit 2). No PDF is modified, and no desktop viewer is
launched. This does not predict reader-specific behavior, navigation,
bookmarks, actual accessibility, or presentation playback.

Run from the repository root with pypdf installed:

```sh
python -B -m examples.pdf_view_layout_review approved.pdf delivered.pdf --require-approved-sha256 APPROVED_DIGEST
```

Exit 0 means both explicit declarations match, 1 means a discrepancy,
2 means unavailable. Use the original independently approved digest, not
a digest chosen from delivered bytes.

Replay with both pinned libraries:
```sh
python -B -m examples.pdf_view_layout_replay
python -B -m unittest discover -s tests -p test_pdf_view_layout_review.py -v
```
The [frozen native observation](pdf-view-layout-observed.json) excludes
non-deterministic PDF file IDs, timestamps and paths.
