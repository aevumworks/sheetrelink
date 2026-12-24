# Field metadata case: order changes across Caltrans standard-plan catalogs

This is an independent publisher case supporting the **need** for sheet
identity rather than position alone. It is not a test of SheetRelink's visual
matcher, and the catalog is not a PDF page-number ground truth.

## Sources and reproducibility

Public publisher indexes, retrieved 2026-12-24 UTC:

- [2024 standard plans table of contents](https://dot.ca.gov/programs/design/2018-ccs-standard-plans-and-standard-specifications/2024-standard-plans-toc)
- [2026 standard plans table of contents](https://dot.ca.gov/programs/design/2026-ccs-standard-plans-and-standard-specifications/2026-standard-plans-toc)

| Snapshot | HTML bytes | SHA-256 |
|---|---:|---|
| 2024 | 267752 | `461efcd93db104b5ce2565de5165fc355d1c2788b135821208fabfa31b36ff97` |
| 2026 | 115039 | `da50962dc3e5faa25565a7800e5b07f2699ae230573238f8d58f3341c34a2d33` |

The first pass extracted the publisher's rendered index text. A separate pass
downloaded both complete HTML documents and used Python's standard-library
HTMLParser to inspect the single table in each document. Both independently
produced the same aggregate counts.

To reproduce on saved HTML snapshots:

1. Enumerate table rows in document order. Decode character references,
   concatenate text within each cell, and collapse whitespace.
2. Keep two-cell rows whose second cell fully matches
   `[A-Z][A-Z0-9.-]+`. Exclude category/header rows. Confirm each
   retained code is unique before computing ordinal comparisons.
3. Compare sets of codes, then compare zero-based ordinals in the filtered
   lists for their intersection. Compare normalized title strings separately.
4. Record the source hashes and interpret results only if source scope and
   schema are as expected. A later publisher edit may change the counts.

The raw HTML contained 718 and 723 table rows respectively. The only
nonempty second-cell text excluded by the code pattern in each two-cell
table was the column header. Both retained lists had zero duplicate codes.

## Observed results

| Measure | Count |
|---|---:|
| 2024 unique codes | 621 |
| 2026 unique codes | 626 |
| Codes present in both | 606 |
| Old-only codes | 15 |
| New-only codes | 20 |
| Common codes with the same filtered catalog ordinal | 11 |
| Common codes with different filtered catalog ordinals | 595 |
| Common codes with different normalized title strings | 110 |

A rule that pairs equal catalog ordinals would retain only 11 of the 606
common identities at their actual ordinal in these snapshots. Exact code
joining recovers those common identities *at the catalog level* and leaves
old-only/new-only codes separate.

## Scope and practical consequence

The observed 595 changes are **catalog ordinal changes**, not verified PDF
page movements. A changed title is not necessarily a changed drawing.
Stable plan numbers are not evidence that drawing content is identical,
nor do missing/new codes prove deletion/addition of a physical PDF page.
Both indexes come from one publisher and the raw HTML can change.

For drawing-revision review, independently verified metadata is useful when
present, while uncertain or repeated identifiers require human review.
The next evaluation would require separate authorized PDF editions,
independent page-to-code mapping, and a pinned visual-matching method.
No PDFs were downloaded in this case; no drawing, row-level title list,
or infrastructure layout is redistributed. The core matcher is unchanged.
