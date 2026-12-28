# PDF extraction can change image samples while a native viewer is correct

[pypdf issue #4703](https://github.com/py-pdf/pypdf/issues/4703) reports
incorrect decoding for packed low-bit TIFF predictor streams. We
independently generated 16 tiny original PDF image XObjects, with
13 × 7 odd-width images, 1/2/4/8 bits per component, one or three
channels and predictor 1 or 2. Expected samples come from a seeded
array before encoding, not either decoder. The predictor stores the
per-component modular difference to the preceding pixel; row padding
is packed independently.

With pypdf 7.4.2 and PyMuPDF 1.26.6, all 16 native PyMuPDF sample
arrays match the independently generated original. pypdf matches ten
and differs on the six low-bit predictor-2 controls (794 wrong
individual color samples across those six cases). Controls for
predictor 1 and 8-bit predictor 2 match both. No page-level image
display, OCR, PDF repair, or third-party source files are required.

```sh
python -B -m examples.pdf_image_sample_receipt approved.png received.pdf --xref 4 --require-approved-sha256 HEX
python -B -m examples.pdf_sample_predictor_replay
```

The approved PNG must be a single ordinary 8-bit grayscale or RGB
image with an independently obtained byte SHA-256. Supply the
generation-zero PDF image object reference explicitly, not a guessed
page sequence. The reviewer reads the same PDF bytes into both
decoders, checks exact dimensions, grayscale/RGB channel declaration,
plain Flate and explicit predictor parameters (or absent DecodeParms,
which means no predictor), verifies both decoders
reference the same raw compressed stream, and bounds the expanded
packed sample length. It does not replace, export, or repair any
content. Compare exact normalized 8-bit raw samples; there is no color
management, screen render, page membership, transform, OCR, transparency
or PDF-conformance certification. Masks, decode maps, other filters,
encrypted PDFs, ambiguous declarations and unsupported shapes are
outside this subset. Use trusted ordinary local PDFs; this is not
a malicious-PDF sandbox. The sample receipt needs pypdf, PyMuPDF
and Pillow; the reproducible study pins pypdf 7.4.2 and PyMuPDF 1.26.6.

Exit 0 means both arrays match the original; 1 means one or both
differ; 2 means the evidence is unavailable. The result separates both
decoder mismatch counts, so a decoder disagreement is not falsely
reported as proof of producer corruption. The fixture is independent
evidence of a documented upstream issue, not a submitted fix.

[Exact recorded native outcomes](pdf-sample-predictor-observed.json).

## Export the selected samples even when the original PNG is unavailable

For a trusted, exact PDF snapshot and the same narrow plain-image subset,
a separate extractor can restore TIFF horizontal differences directly
from the bounded packed sample stream. It does not call pypdf's image
decoder. For TIFF predictor 2 it reconstructs per-component samples with modular arithmetic,
resets the history independently per row and channel, and expands
the 1/2/4/8-bit sample values to 8-bit. An independently decoded
PyMuPDF array must agree exactly before export. The PNG is encoded
in memory, reopened and verified against the sample array, then written
using exclusive creation to a new output filename.

```sh
python -B -m examples.pdf_image_sample_extract received.pdf --xref 4 --require-source-sha256 HEX --out recovered.png
python -B -m examples.pdf_image_extract_trial
```

The input is the SHA-256 of the original PDF, not the approved PNG.
A match means two decoding methods agree for the selected raw sample
stream; without a separately approved original it is not proof of
producer fidelity. If the two methods disagree, the extractor returns
1 without writing. Wrong source pin, unsupported structure or existing
output returns 2 without replacement. Like the read-only receipt, the
extractor is not a hostile-PDF sandbox or a page renderer.

All 16 actual PDF exports reopen with their original synthetic samples,
including the six known pypdf failures. An additional 384 independently
generated bit-depth, component, width, height and predictor combinations
verify the reconstruction arithmetic, including partial-byte rows.
A one-sample disagreement control writes nothing; incorrect source
pin and existing output are also refused. [Recorded outcomes](pdf-image-extract-observed.json).

## Find candidate image objects before extracting

```sh
python -B -m examples.pdf_image_inventory received.pdf
```

The scanner reports the input SHA-256 and distinct page-referenced
image xrefs, referencing page numbers, filter, declared bit depth and
predictor, and whether the declaration qualifies for the strict
extractor subset. Repeated references are not distinct images.
A declaration candidate is not yet verified or necessarily painted;
unused resources can occur and inline images are excluded. This is
not an exhaustive PDF object scan. Bounds: 16 MiB PDF, 1,000 pages,
128 image objects and 4,096 resource references. It does not render,
decompress image streams or write output files.

Plain Flate images with no DecodeParms now use the default predictor 1;
an explicit dictionary still must match the exact supported fields.
Palette, CMYK, compound filters, PNG predictors 10–14, masks and other
unsupported declarations do not qualify.

In a bounded, deliberately selected set of nine existing
[pypdf public sample PDFs](https://github.com/py-pdf/sample-files/tree/ef81aaf7595f8662f063375a9cd5cb6671ffb295)
(906,668 bytes), the native inventory found 22 distinct referenced
objects across 26 page resource references. Initially four plain Flate objects qualified. With explicit Predictor 15
support, nine objects qualify and all nine independent exports agree.
Six objects declare PNG predictors (one Brotli object remains excluded), and **none** declare the
reported low-bit TIFF predictor boundary. These are a selected test
corpus, not a random estimate of prevalence, and no public TIFF
counterexample was found here. Public PDF bytes are not redistributed.

Place the exact files identified by the [pinned source roster](public-pdf-image-inventory-pins.json)
in a local directory, then run:

```sh
python -B -m examples.public_pdf_image_inventory_replay downloaded-pdfs
```

The replay checks their byte SHA-256, inventories each and validates
the nine independently checked exports in disposable space.
[Recorded outcomes](public-pdf-image-inventory-observed.json).

## Actual public adaptive PNG predictor pairs expose a separate discrepancy

Two of the pinned public PDFs contain an unpredicted image and the same
image with explicit PNG Predictor 15 on each tested page. Unlike TIFF
horizontal differences, PNG filtering is defined on packed **bytes**:
the distance to a prior pixel is rounded up to a complete byte, even
for 1/2/4-bit samples. A row's filter byte chooses None, Sub, Up,
Average or Paeth. We reconstruct each filtered row independently and
only then unpack and expand samples.

```sh
python -B -m examples.public_png_predictor_replay downloaded-pdfs
```

All four paired unpredicted sample arrays agree with native PyMuPDF
1.26.6, the new independent predictor reconstruction, and the exported
PNG. In pypdf 7.4.2, the 8-bit RGB pair matches, while three low-bit
grayscale pairs have 20,395, 36,156 and 47,484 differing samples out
of 64,000 each. This is an observed discrepancy on existing public
test PDFs, not a real-world prevalence estimate or an upstream fix.
The pinned artifact replay uses the unpredicted raw samples as an
independent reference. It does not redistribute the PDF files.

The ordinary extractor now admits explicit Predictor 15 when the
complete Flate declaration and bounds qualify. Each filtered row
must have exactly its byte prefix plus packed image bytes, with filter
type 0–4. Predictors 10–14, Brotli, palette/masks and other declarations
remain excluded. 192 additional generated width/bit-depth/color/filter
combinations, eight native PDF exports with mixed filters, and a
malformed row/no-output control check reconstruction. [Exact public
results](public-png-predictor-observed.json).

### Upstream status: the PNG discrepancy is already corrected on the checked main revision

The published 7.4.2 reader and a fresh, clean upstream
[pypdf main checkout at 94bc845](https://github.com/py-pdf/pypdf/tree/94bc845ca04d1cf417a27fecad2a6352a4d71d2a)
both report version 7.4.2, but their decoder source hashes differ.
The actual main checkout corrects all four public PNG image pairs:

| Reader | PNG public pairs with differences | PNG wrong samples | TIFF synthetic cases with differences | TIFF wrong samples |
| --- | ---: | ---: | ---: | ---: |
| Published 7.4.2 | 3 / 4 | 104,035 | 6 / 16 | 794 |
| Upstream 94bc845 | 0 / 4 | 0 | 6 / 16 | 794 |

The independent PyMuPDF and direct reconstruction controls remain
unchanged. The upstream [PNG implementation](https://github.com/py-pdf/pypdf/blob/94bc845ca04d1cf417a27fecad2a6352a4d71d2a/pypdf/_codecs/_predictors.py#L86-L90)
rounds the bytes-per-pixel distance upward. The known TIFF issue
#4703 remains a separate boundary on that checked snapshot.
No new upstream issue or PR was submitted; this table explicitly
distinguishes published behavior from already-corrected upstream code.

With the pinned public PDFs, the exact trusted released package in
a local import directory and an independently obtained clean
checkout of the pinned upstream source, run:

```sh
python -B -m examples.pdf_predictor_version_matrix --pdfs downloaded-pdfs --release-dir local-pypdf742 --upstream-dir local-upstream-checkout
```

This locally executes trusted source in isolated child processes,
checks import origin, source revision, clean checkout and decoder
hashes, and compares the original packed samples and public pairs.
No automatic network access. [Recorded matrix](pdf-predictor-version-matrix-observed.json).
