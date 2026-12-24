# Explicit PDF page labels as manual-review evidence

A page number displayed by a PDF reader is not necessarily a sheet ID.
For example, the [pypdf](https://pypdf.readthedocs.io/en/stable/modules/PdfReader.html)
`page_labels` property returns ordinal labels even when the document has
no explicit `/PageLabels`. If pages were reordered, equal labels from
that fallback can silently associate different drawings.

```sh
python -m pip install pypdf==6.21.4
python -m examples.pdf_explicit_labels old.pdf revised.pdf > labels.json
python -m examples.sheet_id_review results/pairs.json labels.json
```

Use the same two PDFs that produced `pairs.json`; this optional export
prioritizes review of unresolved pages, never replaces the visual matcher.
The helper accepts only an explicitly stored, flat `/PageLabels /Nums`
entry with a literal nonblank prefix `/P` applying to exactly one page,
without `/S` or `/St` generated numbering. Missing labels, prefix ranges,
numbering style ranges, complex trees, and malformed trees produce `null`
for unsupported pages. A duplicate explicit label stays duplicate;
the existing review helper rejects ambiguous leads. These are conservative
support restrictions, not a comprehensive PDF page-label implementation.
The export does not authenticate the label, check a drawing's title block,
or prove that the labels were updated after a page was moved. Inspect the
actual sheet and verify the report belongs to this pair of PDFs before
making any decision. Keep labels private if they contain project data.
Neither PDF is modified.

## Actual local negative and positive controls

On pypdf 6.21.4 / ReportLab 4.4.10, we generated three fictional PDF
pages with distinct printed sheet IDs, then created a reordered copy.
Independent extracted page text identified the reorder:

| Control | What label evidence suggests |
| --- | --- |
| No explicit `/PageLabels` | `PdfReader.page_labels` yields `1,2,3` in both PDFs; equal-ordinal association would be wrong on all 3 pages |
| Conservative extractor, same PDFs | All labels unknown; no ordinal-based matches are proposed |
| Explicit per-page labels matching the fictional printed IDs | Three manual review leads correspond to the known physical reorder (1→2, 2→3, 3→1) |
| Generated prefix and decimal sequence | No explicit per-page literal evidence is exported |
| Two pages with the same explicit prefix | The duplicate remains ambiguous in the existing manual-review helper |

The visual state for the three-page review control is a deliberately
supplied all-review fixture; this is not a new visual-matcher performance
benchmark. No real project drawings or public-field corpus assumptions
were made. Complex and malformed label-tree negative controls are also
tested.

```sh
python -m unittest discover -s tests -p test_pdf_explicit_labels.py -v
```
