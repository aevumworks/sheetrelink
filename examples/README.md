# Manual title review (experimental)

After running the normal matcher, supply one CSV for each PDF. Use actual
one-based PDF page numbers, independently checked titles, and consistent unit
labels. For example:

```csv
page,title,units
1,Ground floor,mm
2,Ground floor,in
```

The inputs are read-only. From the repository source directory:

```sh
python examples/title_review.py results/pairs.json old.csv new.csv > title-review.json
```

The command uses Python's standard library only. It compares exact labels
(whitespace is collapsed; case is significant). It does not perform OCR,
invent missing labels or modify pair decisions. A unique candidate is only
a suggestion for a human to verify. Duplicate titles and unit combinations,
conflicting existing visual states, and incomplete metadata are reported.
A no-match result does not establish that a drawing was removed. Inspect
the original drawings and the visual report before acting on any candidate.

## Reproduce with public FHWA PDFs

Optional `fhwa_title_metadata.py` needs Poppler's `pdftotext` on PATH.
It is a fixed-layout example for these specific landscape title blocks,
not a general PDF title detector. It uses the observed FHWA M-prefix to
distinguish metric from US customary sheet identifiers. Check extracted
data before using it; it intentionally skips unsupported pages.

Download section 157 for [FP-14](https://highways.dot.gov/federal-lands/std-drawings/Std157fp14.pdf)
and [FP-24](https://highways.dot.gov/federal-lands/std-drawings/Std157.pdf)
as `old.pdf` and `new.pdf`. Sources: the official
[FP-14 index](https://highways.dot.gov/federal-lands/std-drawings/fp-14) and
[FP-24 index](https://highways.dot.gov/federal-lands/std-drawings).

SHA-256 of the files tested:

- FP-14: `9c7d33e2186459f6d9660e3448ca741e1216c20223704cffa0d998f7d52ea9a2`
- FP-24: `89b71707217a55324f80784f9d39b6f7f911c1a0281f411921d770331cad22e5`

```sh
python -m sheetrelink match old.pdf new.pdf --out results
python examples/fhwa_title_metadata.py old.pdf > old.csv
python examples/fhwa_title_metadata.py new.pdf > new.csv
python examples/title_review.py results/pairs.json old.csv new.csv > title-review.json
```

On these files the unchanged visual matcher reported eight old pages for
review and two unpaired. The sidecar helper produced eight unique manual
candidates (old 1–4 to new 1–4, old 7–10 to new 5–8) and no metadata match
for old 5–6, consistent with the published section lists. The extraction
layout was previously developed on a different FHWA section. This is
a held-out test of the same publisher's layout, not evidence of general
recognition accuracy or engineering equivalence between standards.

## Bind a matching report to the exact input versions (experimental)

Page counts and the number of accepted links are not enough to identify
which files a report belongs to. On the six-page-before/seven-page-after
fictional demo, swapping after pages 1 and 3 preserves all decision counts,
but two of the three accepted links in the original report now refer to
different drawings. Do not reuse a mapping based on filenames alone.

With SheetRelink installed, run:

```sh
python examples/pair_receipt.py run old.pdf new.pdf results
python examples/pair_receipt.py verify old.pdf new.pdf results
```

The wrapper runs the normal matcher in a new or empty output directory.
It compares SHA-256 checksums of both input roles before and after the
run and writes `receipt.json` only after a successful run with matching
checksums. Verification checks both inputs and all three report files.
Renaming or moving a byte-identical input does not invalidate the receipt.
Exit status 0 means exact file bytes agree, 1 means a digest differs,
and 2 means verification could not be completed (e.g., a missing file).
If the run fails or the input changes, discard the incomplete output
and run again in a new folder.

This assumes stable files during matching and a trusted original receipt.
It does not establish drawing equivalence, accuracy, authorship, or
protection from deliberate edits of both the artifacts and their receipt.
It cannot rule out a transient change reverted during matching.
The helper is local, does not upload files, and does not include source
paths in the receipt. This is an optional source example, not a change
to the installed v0.1.1 CLI.
