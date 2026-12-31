# PDF choice field flags: a value is not its stored type

[pypdf issue 4747](https://github.com/py-pdf/pypdf/issues/4747) reports
that a plain Python integer zero can leave a real-valued `/Ff` which
breaks subsequent form filling. We tested 19 synthetic cases for each
of pypdf 7.1.0 and 7.4.2, using PyMuPDF 1.26.6 to independently inspect
the stored PDF type. For **each version**, 12 in-memory updates failed
with TypeError (plain int and float), while only two failed after
reopening (both plain/float zero). Six explicit NumberObject controls
and one omitted-default control filled successfully in both stages.
For nonzero values the writer happened to serialize an integer even
when its in-memory object was a float. MuPDF reported the expected
numeric flag value for every sample, including the two stored reals.
A saved-file receipt therefore cannot predict all in-memory failures.

Upstream status (2026-12-31): VineetLoyer's [writer fix #4748](https://github.com/py-pdf/pypdf/pull/4748) merged to main as `ad35880` on Dec 30. The [current PyPI release, 7.4.2](https://pypi.org/project/pypdf/7.4.2/), predates that merge. The fix preserves plain Python integers when writing new annotation dictionaries; it does not change deliberate floating-point inputs or repair saved PDFs already containing `/Ff 0.0`. The reviewer explicitly confirmed that the latter still fail when filled. The historical tests below therefore remain applicable to their pinned versions, and saved-file acceptance remains a separate check.

## Review saved evidence

Create an independently approved JSON field-name map (e.g.
`{"Option":0}`), pin its SHA-256 and run with PyMuPDF and pypdf installed:

```sh
python -m examples.pdf_choice_flag_review received.pdf approved.json --require-contract-sha256 APPROVED_HEX
```

This **read-only** command checks direct, standalone choice widgets
with the exact approved names and explicit integer flags. An omitted
flag is reported as `absent_default` (a legal PDF default, but not an
explicit declaration required by this particular receipt). Real flags,
out-of-range integers, different values and missing fields are distinct results.
The selected widget must have matching page/object identity in both parsers.
The strict integer comparison reads the original pypdf NumberObject rather
than the coerced numeric result from MuPDF. In a synthetic boundary control
MuPDF reported 2^32 as zero and 2^31 as a negative integer. The receipt
checks the declared unsigned 32-bit profile; it does not certify legal
flag combinations or viewer behavior.
Inherited or ambiguous fields are refused rather than guessed. Exit 0
means matched, 1 means differing declarations, 2 means unavailable.
It does not certify form behavior, filling, rendering, flag semantics,
or arbitrary/hostile PDF conformance. No form values are printed.

Native replay: `python -B -m examples.pdf_choice_flag_replay` with either
pinned pypdf version and PyMuPDF 1.26.6. The captured JSON records the
two fill stages, the independent stored type and receipt result.

## Prevent the in-memory failure before saving

For a freshly constructed plain dictionary representing a standalone
choice widget, call the narrow preparation helper with the independently
approved field name and numeric flags:

```python
from examples.pdf_choice_flag_prepare import prepare
annotation = prepare(annotation, expected_name="Option", expected_flags=0)
writer.add_annotation(page, annotation)
```

A new shallow dictionary explicitly carries a pypdf NumberObject for
the approved integer flag; boolean, real, string, missing, changed, or
out-of-range values are not coerced. Other objects are preserved by
reference, not sanitized; the caller owns them. This is not a generic
annotation validator and does not modify an existing PDF. In the paired
native replay, all six prepared controls filled correctly both before
and after saving on each version; the independent saved-file receipt
matched all six. The six ordinary-input controls failed in memory on
each tested version (and zero also failed after reopening).

Run `python -B -m examples.pdf_choice_flag_prepare_replay` for the
paired experiment and retain the saved-file receipt as a separate check.
