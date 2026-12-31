# PDF extraction: correct glyph spacing does not guarantee correct plain text

[pypdf #4755](https://github.com/py-pdf/pypdf/issues/4755) describes a
plain-text extraction setting that can change the measured advance of literal
spaces. We independently generated twelve one-page PDFs with Standard Type 1
Courier at 10 pt. The first text run has 0, 1, 3 or 7 literal spaces; the pen for
the next letter is placed at the end of the fixed six-point glyph advances,
plus a gap of 0, 4 or 8 pt. MuPDF raw glyph origins independently recover all
twelve exact distances. We deliberately choose separated controls, not
universal word-boundary heuristics.

Each file is read with five `space_width` settings (default, 250, 400, 600,
800). Across the two actual pypdf versions and MuPDF 1.26.6:

| Reader | Tested calls | Expected word boundaries |
| --- | ---: | ---: |
| pypdf 6.21.4 | 60 | 60 |
| pypdf 7.4.2 | 60 | 49 |
| MuPDF 1.26.6, same files | 12 | 12 |

Of the 11 new-version differences, six insert a space at a known zero gap,
five remove a space at a known 4 or 8 pt gap. The input PDF SHA is identical
for the five settings and between both versions. These selected synthetic
controls do not establish a general ranking of PDF extraction engines.

```sh
python -m pip install pypdf==7.4.2 pymupdf==1.26.6
python -B -m examples.pdf_space_width_replay
```

## One-command CLI trial

Run `python -B -m examples.pdf_extracted_text_trial` with either pinned reader
version. Seven real CLI invocations use temporary Unicode/space filenames:
zero-gap and real-gap controls, a wrong expected text, and incorrect PDF/plan
pins. The older version yields 0,0,0,0,1,2,2; the newer version yields
0,1,0,1,1,2,2. Each receipt includes both reader versions and an explicit
reader-agreement flag; both inputs remain byte-identical. This is a native
reader trial, not a dependency-free or full document acceptance guarantee.

## Apply the receipt to a pinned local PDF

Create a reviewed JSON contract with the PDF digest, selected 1-based pages,
literal expected text and extraction setting. A whole-page plain text example:

```json
{"pdf_sha256":"PDF_HEX","pages":[{"page":1,"space_width":250,"expected":"A B C DZ"}]}
```

Compute each digest from your actual PDF and independently approved plan.
Run:

```sh
python -B -m examples.pdf_extracted_text_review received.pdf approved.json --require-plan-sha256 PLAN_HEX
```

Report flags separately for each reader and their agreement. Exit 0 means both
match approved text, 1 means at least one differs, 2 means unavailable or
invalid evidence. Only CRLF and a single terminal LF are normalized; literal
internal spaces, trailing spaces and newlines otherwise remain meaningful.
The receipt does not include page text in its report or modify either file.

Scope: selected page text in plain reader order and chosen settings, not
OCR, PDF viewer rendering, language correctness, arbitrary reading order,
font repair or an automatic substitute for human-approved text.

Related: [Standard 14 dingbat markers and spacing](PDF-DINGBAT-GAP-REVIEW.md) demonstrate correct native geometry with separate Unicode and whitespace mismatches.
