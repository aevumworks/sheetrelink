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
plain Flate and explicit predictor parameters, verifies both decoders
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
