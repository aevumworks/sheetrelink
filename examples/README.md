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

To use a different matching policy and still bind the actual reports:

```sh
python examples/pair_receipt.py run old.pdf new.pdf alternate --min-score .72 --min-gap .1 --ignore-pdf-annotations
python examples/pair_receipt.py verify old.pdf new.pdf alternate
```

The optional matching flags are forwarded only by `run`; `verify` checks
the exact saved bytes, including the recorded thresholds and render option
in pairs.json. It rejects matching flags instead of silently ignoring them.
It does not establish that an independently chosen matching policy is correct.

The wrapper runs the normal matcher in a new or empty output directory.
It compares SHA-256 checksums of both input roles before and after the
run and writes `receipt.json` only after a successful run with matching
checksums. Verification checks both inputs and all three report files.
Renaming or moving a byte-identical input does not invalidate the receipt.
Receipts containing duplicate JSON object members are rejected rather
than choosing the first or last digest for an ambiguous role.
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

## Page geometry review: matching identity is not geometric fidelity

A page matcher can be correct about identity even when a page has been
stretched. For example, we transformed the pinned nine-page LOC public
scan in [validation.md](../docs/validation.md) using pypdf 6.21.4
(`page.scale(sx, sy)`), matched it with default thresholds, then
measured the displayed PDF page dimensions. These are controlled
changes to one scan, not independent revisions.

| Transform | Correct pairs | Lowest accepted score | Page-shape warnings |
| --- | ---: | ---: | ---: |
| Uniform 0.8 × 0.8 | 9/9 | 0.984476 | 0/9 |
| Horizontal 1.3 × 1 | 9/9 | 0.984478 | 9/9 |
| Vertical 1 × 0.7 | 9/9 | 0.984177 | 9/9 |
| Nonuniform 1.75 × 0.8 | 9/9 | 0.814420 | 9/9 |
| Quarter turns, no scaling | 9/9 | 0.984677 | 0/9 |

To reproduce the stretch, use the pinned source file and pypdf:

```python
from pypdf import PdfReader, PdfWriter

reader = PdfReader("ma0255data.pdf")
writer = PdfWriter()
for page in reader.pages:
    writer.add_page(page).scale(1.3, 1)
writer.write("stretched.pdf")
```

```sh
python -m sheetrelink match ma0255data.pdf stretched.pdf --out stretched
python examples/page_geometry_review.py ma0255data.pdf stretched.pdf stretched/pairs.json
```

This optional read-only helper reports the two displayed-page dimension
ratios for each accepted pair after its reported quarter-turn. It flags
a ratio difference above 5% (configurable) as a manual review prompt.
Uniform resizing is reported but does not trigger that shape warning.
Crop boxes, margins, paper changes, or an ambiguous orientation can
also trigger it; unchanged dimensions can conceal stretched content.
This is neither an engineering scale check nor validation of the
drawing geometry. It does not relink pages or alter their scores.
Use exact original files for the report (see the receipt helper above).

## Handoff acceptance: a complete delivery can still contain the wrong drawing version

For a drawing-review delivery, two independent checks answer different
questions:

- The pair receipt binds the exact before/after files to their three
  generated reports. It does not inventory additional deliverables.
- [PackReceipt](https://github.com/aevumworks/packreceipt) verifies the
  relative file paths and bytes of the whole folder against the sender's
  manifest. It does not establish that a match report belongs to the
  drawings inside that manifest.

Download [PackReceipt v0.1.0's zipapp](https://github.com/aevumworks/packreceipt/releases/download/v0.1.0/packreceipt-0.1.0.pyz)
and run this replay from the SheetRelink source directory. It checks
the pinned asset's SHA-256 and creates all fixtures in a new temporary
directory; no customer drawings or network calls are used by the replay.

```sh
python -m examples.delivery_replay /path/to/packreceipt-0.1.0.pyz
```

On the fictional six-page-before/seven-page-after SheetRelink demo,
with a separately added reviewer-notes file, the actual two programs
produce the following exit codes:

| Scenario | Pair receipt | PackReceipt |
| --- | ---: | ---: |
| Correct input/report package copied to receiver | 0 | 0 |
| One extra required notes file missing after manifest | 0 | 1 |
| Different seven-page PDF packed **before** sender manifest, stale matching report | 1 | 0 |
| PDF changes **after** approved manifest | 1 | 1 |

The altered PDF swaps after pages 1 and 3 and preserves the page
count. Neither check on its own can establish both intended report
binding and full delivery completeness. Together they cover these
four byte-level controls, not the correctness of the visual match,
engineering review, authenticity or malicious modification of trusted
receipts. In a real workflow, keep the original run receipt and
approve the full-folder manifest independently, then send the
manifest through a trusted channel. Both checks are read-only at
verification. Use fresh output folders and inspect the result before
releasing any drawing package.

## Field-data replay: separately issued original and revised drawing sets

Unlike the earlier synthetic and re-rasterized controls, this experiment
uses two separately published sets from the [Monterey County public
procurement document list](https://apps.countyofmonterey.gov/solicitationportal/Home/ViewRFPDoc/?Rfpid=bad480e4-0a7c-4e7d-8510-1ceed169c449).
The original and Addendum 2 drawing attachments each contain 111 pages.
The addendum's written list explicitly identifies 57 revised sheets.
No plan images, content, signatures, or time-limited download URLs
are redistributed here.

Download the three attachments through their official document listing
and save them under the following local names. The replay verifies the
exact snapshot bytes:

| Listing attachment | Local name | SHA-256 |
| --- | --- | --- |
| Approved Plans and Specifications | original.pdf | aa5f4077a9c49e9aca0069f8e5be1a8841baadf9a0935d9f9c91eadf177c8375 |
| EGL Addendum 2 drawing set | revised.pdf | f26151030b8cd848fa83a59cb4d99c834d9d9dc6000c1ffd340c816dbb215fde |
| EGL Addendum #2 | addendum.pdf | b7aed4887b9899356bfa9d2b6fcfce15dcaba28f8ab6a96a419d233f69906c75 |

```sh
python -m examples.monterey_revision_replay original.pdf revised.pdf addendum.pdf | diff -u examples/monterey-observed.json -
```

Requires SheetRelink's usual dependencies and Poppler's `pdftotext`.
The two input drawing files are about 65 MB and 131 MB. Run locally;
the script prints only aggregate evidence. It applies the unchanged
matcher at default thresholds. Separately, it extracts candidate sheet
identifiers from the displayed title corner using page rotation,
retaining only single-token regions and excluding duplicate identifiers
from comparisons. This is a fixed-layout, publisher-specific check
against independently obtained text, **not** a manually annotated
ground-truth dataset or a general title-block recognizer.

Observed on Linux, NumPy 2.3.5 / SciPy 1.17.0:

| Metric | Count |
| --- | ---: |
| Before pages paired / review / unpaired | 91 / 15 / 5 |
| Accepted matches at the same page ordinal | 91 |
| Unique candidate sheet IDs present in both sets | 96 |
| Accepted matches with unique candidate IDs at both ends | 81 |
| Of these, identical candidate ID | 81 |
| Accepted matches without comparable independent candidate IDs | 10 |
| Listed revisions among the 96 uniquely labeled sheets | 50 |
| Listed revisions with matching accepted candidate ID | 43/50 |
| Not listed as revisions, with matching accepted candidate ID | 38/46 |

Fifteen pages in each set lack a comparable unique identifier (13
regions returned zero or multiple candidates, two pages shared a
duplicate). Thus zero disagreement among 81 checked accepted pairs
is **not** proof that every accepted pair is correct. All 91 accepted
pairs also have the same ordinal, so this study does not establish
an advantage over ordinal matching on these two same-order sets.
Five listed revisions in the labeled subset were unpaired and two
review; this is a missed-link limitation, not evidence of drawing
removal. The script only checks matching identity, not what changed
within each drawing, engineering compliance, construction approval,
or survey accuracy.

### Prioritize the real replay's unresolved sheets without accepting false matches

The independent candidate sheet numbers can narrow a human's review queue.
In this study, 20 before pages were unresolved by the visual matcher. The
new sidecar reuses the manual metadata decision rules, including the
incomplete-coverage guard. It does not lower the match threshold, pair
a sheet automatically or overwrite any report.

For your own matching report and independently supplied sheet numbers,
use a JSON object of two page-ordered label arrays (one entry per page,
`null` for unknown, exact case-sensitive strings otherwise):

```json
{"before":["A001",null,"A003"],"after":["A003","A001",null]}
```

```sh
python -m examples.sheet_id_review results/pairs.json labels.json
```

For the pinned public dataset, get aggregate results from the same
replay by adding `--review`:

```sh
python -m examples.monterey_revision_replay original.pdf revised.pdf addendum.pdf --review
```

The actual review of the first run's stored match results and independent
candidate labels found:

| Outcome across the 20 unresolved drawings | Count |
| --- | ---: |
| One observed non-conflicting sheet-ID candidate | 15 |
| No such single observed lead | 5 |
| Lead is the first reported visual candidate | 12 |
| Lead is the second reported visual candidate | 2 |
| Lead outside both reported visual candidates | 1 |

All 15 leads remain explicitly **incomplete_metadata** because some
nonblank pages in the drawings lack comparable labels. The candidate
can be useful to a reviewer, but it is not globally proven unique.
No lead collides with a previously paired page. Do not substitute
equal PDF page ordinals or a metadata lead for checking both drawing
versions. Missing/ambiguous labels, duplicate identifiers and conflicts
are preserved rather than force-matched. This is a review-prioritization
example, not measured human-review time savings.

### Reconcile the written revision notice, not just the page count

A drawing reviewer may need to account for every sheet listed in the
revision notice even if an automated matcher accepts most of the full
package. The optional queue produces exactly one row per **listed sheet
ID** with independently observed before/after PDF page ordinals,
the visual state, reason and partner, and candidate rank when known.
It is sorted with visual exceptions and ambiguous/missing identifier
coverage first. A consistent observed visual/ID link is not a human
review or approval.

For the Monterey Addendum 2 notice, the actual saved match and label
observations produced all 57 queue entries:

| Status | Listed sheets |
| --- | ---: |
| Accepted, reciprocal visual link and same singly observed ID | 43 |
| Singly observed ID on both sides but visual exception | 7 |
| Incomplete or ambiguous identifier evidence on either side | 7 |

The 14 exceptional rows are a review queue, not fourteen missing
drawings. Seven are visual exceptions (two review, five unpaired)
and seven are coverage gaps. The 43 other links still require an
appropriate reviewer. Sheets not in the notice are **not** presumed
unchanged.

Generate the notice-specific table directly from pinned source PDFs:

```sh
python -m examples.monterey_revision_replay original.pdf revised.pdf addendum.pdf --revision-queue csv > revision-queue.csv
```

Or use an already stored visual report and independently supplied
candidate label arrays (same format as above) plus a JSON array of
distinct exact sheet IDs copied from the applicable written notice:

```sh
python -m examples.revision_queue results/pairs.json labels.json listed.json --notice "Addendum 2" --csv > revision-queue.csv
```

Omit `--csv` for JSON. The notice reference is a user-supplied
identifier, not an automatically verified contractual decision.
The queue never changes the visual report or publishes any file.
Review the output before sharing: page numbers and sheet IDs may
be private in a customer's project. This is workflow evidence,
not a construction or engineering determination.

## Holdout: a later 111-page published drawing set and a controlled reordering

After fixing the matching thresholds and statement of the title-region
method on Addendum 2, we downloaded a later, separately issued
111-page Addendum 4 drawing set from the same [official document
listing](https://apps.countyofmonterey.gov/solicitationportal/Home/ViewRFPDoc/?Rfpid=bad480e4-0a7c-4e7d-8510-1ceed169c449).
Its written Addendum 4 specifies six revised sheet IDs in three
groups. This is a same-publisher holdout, not an independent
publisher test. It does not establish what changed between each
intervening notice or contractual document precedence.

Save the Addendum 2 drawing file from the earlier replay (same pin)
and the two later attachments:

| Listing attachment | Local name | SHA-256 |
| --- | --- | --- |
| EGL Addendum 4 drawing set | revised4.pdf | 7655ba365f4fa1a5795b706f933edb02f06198e456a0b3f45b7f8625a970b5fc |
| EGL Addendum #4 | addendum4.pdf | 9981ee89afba761d955b707105edd2de228a0d645815ac64a1056e35862518f4 |

```sh
python -m examples.monterey_holdout4 revised.pdf revised4.pdf addendum4.pdf | diff -u examples/monterey-holdout4-observed.json -
```

The actual frozen-method run used the earlier Addendum 2 title labels,
the same extraction method on Addendum 4, and default visual matching
on both 111-page raster arrays (no threshold tuning). Results:

| Evidence | Natural Addendum 2 → 4 |
| --- | ---: |
| Paired / review / unpaired | 97 / 14 / 0 |
| Accepted with comparable unique extracted IDs | 86 |
| Of the 86, same candidate ID | 86 |
| Accepted without comparable IDs | 11 |
| Unique shared title ID candidates | 96 |
| Six revisions listed in the later notice | 5 consistent observed links, 1 visual exception |

All 97 automatic links originally had the same page ordinal. Thus we
also ran a **controlled permutation of the real raster maps**:
the first 17 revised pages were moved to the end, without rewriting
or re-rendering either PDF or changing the old maps. The actual matching
run preserved all 97 physical accepted links, including 86 with
agreeing unique candidate IDs. The unpaired or review status was never
promoted just because of the permutation. It is not evidence that
the publisher actually rearranged its drawings.

For a direct comparison, restrict to the 81 old-page positions where
both the ordinal baseline and the permuted revised page at that ordinal
have comparable unique candidate IDs. On that same subset:

| Method | Matching candidate ID | Contradiction | Abstain |
| --- | ---: | ---: | ---: |
| Pair same ordinal | 0 | 81 | 0 |
| Visual matcher | 77 | 0 | 4 |

The other 30 positions are unjudged for this ordinal control, and 11
automatic links lack independent comparable IDs across the full set.
The common-subset visual count is derived from the confirmed physical
link equivalence of the real permuted run. This is a controlled order
stress test, not a production accuracy estimate. The public results
contain aggregate metadata only, not the drawings or signed download URLs.

- [Text paint-mode review](TEXT-PAINT-REVIEW.md): actual dual-renderer controls distinguish extractable sheet text from proof of final visual appearance, including font Unicode mapping that changes extraction without changing pixels.

- [Explicit TrimBox margin review](TRIM-BOX-REVIEW.md): identical default previews and paper size can hide changed declared trim margins.

- [PDF presentation review](PDF-PRESENTATION-REVIEW.md): native page copies preserve static pixels and text but may omit presentation duration or transition declarations.
- [PDF initial viewer layout review](PDF-VIEW-LAYOUT-REVIEW.md): distinguishes explicit page-layout and display-mode declarations from page content.
