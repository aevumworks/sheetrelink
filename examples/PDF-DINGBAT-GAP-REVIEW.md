# PDF dingbat markers: geometry, Unicode and word boundaries differ

[pypdf #4756](https://github.com/py-pdf/pypdf/issues/4756) describes the
fallback metrics of a Standard 14 ZapfDingbats font when no explicit
`/Widths` entry is present.

We generated 144 one-page, fictional PDFs: twelve distinct dingbat codes,
two font sizes (10 and 18 pt), known zero/6/12 pt gaps before a Helvetica
word, with and without the exact width declared for the marker. The
independent metrics come from ReportLab's built-in encoding/width tables
and MuPDF's native glyph advance. MuPDF text trace separately recovers
the glyph ID, its width and the exact next-word origin in all 144 files.

| pypdf version | No declared width, incorrect spacing | Exact declared width, incorrect spacing |
| --- | ---: | ---: |
| 6.21.4 | 38 / 72 | 0 / 72 |
| 7.4.2 | 37 / 72 | 0 / 72 |

Both versions get all 24 bare 6 pt-gap cases wrong, and all zero-gap
controls right. In the 12 pt controls the result depends on glyph width
and font size. This is not a universal rule for inferring word boundaries.

The second reader's text is not a substitute for approved Unicode:
MuPDF 1.26.6 resolves the expected native marker glyph and its advance but
returns different character mappings on these bare Standard 14 fixtures
with no Unicode mapping table. For the 10 pt marker code 0x46 and gap 6,
the intended text is `✦ Violet`; pypdf without widths returns
`✦Violet`, with widths returns `✦ Violet`, and MuPDF returns
`! Violet` with the correct positions. All 144 dual-reader text receipts
reject because at least one reader disagrees with the approved text.
No automatic document repair or general preference between readers is
implied.

Run both reviewed versions in separate environments:

```sh
python -m pip install pypdf==7.4.2 pymupdf==1.26.6 reportlab==4.4.10
python -B -m examples.pdf_dingbat_gap_replay
```

The existing [PDF text receipt](PDF-EXTRACTED-TEXT-REVIEW.md) checks the
independently approved raw PDF and exact intended text. This replay
illustrates why geometry, Unicode mapping and spacing are separate
acceptance dimensions. The two captured reports and native CI reproduce
the measured counts and each checked reader's results.

## Factorial controls: same pixels, different semantic extraction

We separately varied exact widths and a one-code, explicit ToUnicode mapping,
then added a fifth variant with authored literal space at nonzero gaps.
For the latter, the starting pen is adjusted by Helvetica's space advance
so the visible word does not move. This is a synthetic authoring control,
not a recommendation to rewrite existing PDFs.

Across each reader-version run there are 72 source arrangements and five
variants (360 PDFs). **All 360 geometry checks and all 360 render-pixel
hash comparisons match the arrangement's original.** Yet the dual-reader
approved text receipt rejects:

| Authored declarations | Rejected / 72 (each version) |
| --- | ---: |
| Neither | 72 |
| Unicode mapping only | 56 |
| Correct width only | 72 |
| Correct width + Unicode | 48 |
| Correct width + Unicode + literal space at nonzero gap | 36 |

The 10 pt star, 6 pt gap control is illustrative: declaring width and
Unicode gives pypdf `✦ Violet` but MuPDF `✦Violet`; explicitly authoring
space gives MuPDF `✦ Violet` but pypdf `✦  Violet`. The visible
page never changes. A single repair flag or blind whitespace normalization
is therefore not a sufficient acceptance policy.

```sh
python -B -m examples.pdf_dingbat_unicode_replay
```

The [6.21.4](pdf-dingbat-unicode-6214.json) and [7.4.2](pdf-dingbat-unicode-742.json)
reports retain exact counts and selected text for the controlled fixture.
