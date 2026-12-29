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

## Review saved evidence

Create an independently approved JSON field-name map (e.g.
`{"Option":0}`), pin its SHA-256 and run with PyMuPDF installed:

```sh
python -m examples.pdf_choice_flag_review received.pdf approved.json --require-contract-sha256 APPROVED_HEX
```

This **read-only** command checks direct, standalone choice widgets
with the exact approved names and explicit integer flags. An omitted
flag is reported as `absent_default` (a legal PDF default, but not an
explicit declaration required by this particular receipt). Real flags,
different values and missing selected fields are distinct results.
Inherited or ambiguous fields are refused rather than guessed. Exit 0
means matched, 1 means differing declarations, 2 means unavailable.
It does not certify form behavior, filling, rendering, flag semantics,
or arbitrary/hostile PDF conformance. No form values are printed.

Native replay: `python -B -m examples.pdf_choice_flag_replay` with either
pinned pypdf version and PyMuPDF 1.26.6. The captured JSON records the
two fill stages, the independent stored type and receipt result.
