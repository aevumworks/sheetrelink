# Field metadata case: unchanged drawing titles can hide listed revisions

The [catalog-order case](CALTRANS-CATALOG-ORDER.md) shows that a catalog
position is not a stable sheet identity. This follow-up checks a separate
question: can an unchanged catalog title establish that a standard plan
was not revised?

## Public publisher source

- [2025 standard plans contents](https://dot.ca.gov/programs/design/2025-ccs-standard-plans-and-standard-specifications/2025-standard-plans-toc)
- [2026 standard plans contents](https://dot.ca.gov/programs/design/2026-ccs-standard-plans-and-standard-specifications/2026-standard-plans-toc)
- [2026 standard plans digest (7-page PDF)](https://dot.ca.gov/-/media/dot-media/programs/design/documents/2026-standard-plans-digest-a11y.pdf)

Retrieved 2026-12-24 UTC. SHA-256 of downloaded files:

| Snapshot | SHA-256 |
|---|---|
| 2025 HTML | `48228c63e811a80b67b0f89dfa7b25d6e150c1b3a10b6498ce9a4a6c98d3b757` |
| 2026 HTML | `da50962dc3e5faa25565a7800e5b07f2699ae230573238f8d58f3341c34a2d33` |
| 2026 digest | `b53d4e72acb45fd2e76ff1bb21add783f669379b53fc393f455df3fd401304f9` |

The digest describes additional plan-specific revisions incorporated into
the 2026 edition following earlier errata. It is not an exhaustive
independent annotation of every changed drawing between the two complete
books.

## Observed comparison

Catalog codes were extracted from two-cell rows using the method in the
earlier case. Both lists had unique codes. The 2025 catalog contained
615, the 2026 catalog 626, and 614 codes were common.

From the digest, two independent extraction methods agreed on the exact
ordered list of 78 distinct plan-code candidates:

1. Poppler `pdftotext -layout`: match a leading code containing at least
   one digit, with zero to five leading spaces and at least two spaces
   before the descriptive column.
2. pdfplumber: match plan-code words at the observed first-column
   x positions 74.2 or 61.1 points (within 0.25 point).

All 78 codes were present in at least one catalog; 68 were in both.
For those 68, normalized title strings (collapsed whitespace, otherwise
exact) were compared.

| Common codes listed in digest | Count |
| --- | ---: |
| Same title in both catalogs | 57 |
| Different title | 11 |
| Total | 68 |

Thus 57 of 68 common listed plan codes retain identical catalog titles.
A process that treats unchanged titles as proof of unchanged plans
would overlook these publisher-listed entries. This is a count of
documented revision-list membership, **not** a false-negative rate for
a visual model or validation that every listed revision changed its
rendered pixels. Unlisted codes cannot be assumed unchanged.

## Product implication

Use independent titles and plan IDs as identity clues during page
matching, not as permission to skip a content or change review.
Publisher revision notes can help prioritize manual review where
available. The correct next validation would align actual authorized
pages and use independently checked content-change annotations.
This study does not download or redistribute either complete drawing
book, give operational engineering advice, or modify the visual matcher.
Only aggregate counts and source metadata are reported.
