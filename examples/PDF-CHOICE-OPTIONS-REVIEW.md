# Same current PDF choice and pixels, different future selections

The ordered choice-field `/Opt` entries can pair an exported value with its
display label. Existing selected values and closed-combo rendering do not
establish that all options remain intact. In a local pypdf 6.21.4 and
PyMuPDF 1.26.6 experiment, five synthetic combo widgets all kept current
export `001` and identical rendered page pixels. Four changed the
unselected export value, order, display label, or option count; independently
approved option pairs reject all four.

This is an explicit delivery difference, not a claim that either authoring
library promises to preserve options after intentional editing or that a
viewer will submit a particular value.

```sh
python -m examples.pdf_choice_options_review received.pdf approved.json --require-contract-sha256 APPROVED_SHA256
python -O -B -m unittest discover -s tests -p test_pdf_choice_options_review.py
```

The independently retained plan maps explicitly selected field names to
`{"options":[["001","Alpha"],["002","Beta"]],"value":"001"}`. The receipt
matches direct standalone choice widgets by page/object identity across
both parsers, preserving exact pair order and current export value.
Only bounded direct text-pair arrays with unique export values, explicit
single selected value and matching native parser output are supported.
No fields are filled or modified, no actual submission is made, and
values or option text are not printed. It does not check inherited fields,
multi-select state, editable arbitrary text, visual dropdown interaction
or arbitrary/hostile PDF conformance. Exit 0 means selected declarations
match; 1 means a known difference; 2 means unsupported or unavailable
evidence. Use only trusted local input.
