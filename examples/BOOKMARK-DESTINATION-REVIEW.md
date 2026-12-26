# Review PDF bookmark destinations independently of the rendered sheets

When a PDF's sheets are reordered or an outline is regenerated, the bookmark
titles and indentation can stay the same while the actual selected page
changes. Pixel comparisons alone do not capture this navigation decision.

In a native PyMuPDF 1.26.6 fixture of three labelled pages, two entries have
the same title ("Detail"). Original and candidate page pixels match
exactly, as do all outline titles and hierarchy levels. An independent
pypdf 6.21.4 reader confirms the original destination ordinals are
`[1,2,3]` while the changed candidate is `[1,3,2]`. The ordered receipt
finds two changed entries. A missing bookmark is separately detected.
Changing only the outline hierarchy changes two entries even when their
titles and target page ordinals match.

For the reordered three-page control, reference INDEX/A/B is delivered as
B/INDEX/A. The independently declared map `[2,3,1]` describes the new
one-based position of each original page; mapped rendering is identical.
The correct outline targeting `[2,3,1]` passes, the stale `[1,2,3]` fails.

```sh
python -m pip install pymupdf
python -m examples.bookmark_destination_review approved.pdf candidate.pdf
python -m examples.bookmark_destination_review approved.pdf reordered.pdf --page-map approved-order.json
```

The optional map is a JSON array of one-based integers covering both
documents exactly, not a guess made from the candidate. Review output
uses outline ordinal, title, hierarchy level, and target page; duplicate
titles remain separate. Exit 0 means all selected entries matched,
1 means changed/missing/extra entries, and 2 means unsupported or
unavailable.

The check is scoped to accessible trusted PDFs up to 32 MiB with equal
page counts, a nonempty approved table of contents, at most 1,000 pages,
and local GOTO destinations that PyMuPDF resolves consistently.
It refuses external/action destinations instead of following them.
The test fixture uses two independent native readers and exact pixel
comparison; its source PDFs were not modified by review. It checks
ordered local target-page ordinals, **not** destination zoom/location,
expand/collapse state, accessibility reading order, real viewer
navigation or the engineering correctness of any page. Inserting an
entry may shift later ordinal comparisons; it does not infer identity
from duplicate titles.

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4
python -m unittest discover -s tests -p test_bookmark_destination_review.py -v
```
