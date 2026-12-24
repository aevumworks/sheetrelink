# Manual review of already accepted pairs

The visual matcher can accept a pair even when one independently supplied
sheet ID occurs twice. The ordinary title review helper only prioritizes
unresolved visual rows. This optional audit checks the *accepted* rows,
including labels belonging to other pages in both documents.

Supply the exact one-based lists of independently checked sheet IDs
(`null` for unknown), in the same order as the original input PDFs:

```json
{"before":["A-101","S-201",null],"after":["S-201","A-101","A-101"]}
```

```sh
python -m examples.accepted_label_audit results/pairs.json labels.json
```

The output lists accepted reciprocal pairs, observed label occurrence
counts, and independent review flags:

- `different_observed_labels`: the two recorded IDs disagree.
- `repeated_before_label` or `repeated_after_label`: that ID occurs on
  multiple pages of its own PDF, including pages without an accepted pair.
- `missing_partner_label`: one or both accepted pages lack a recorded ID.
- `incomplete_nonblank_metadata`: at least one nonblank page on either
  side lacks a label, so even a single observed occurrence cannot establish
  global uniqueness. This is reported on all accepted pairs in that run.

The command rejects malformed or nonreciprocal accepted records.
It prints no raw sheet labels or drawing contents, though page numbers
and counts may still be sensitive. It does not alter the report, approve
or reject a pair, repair page IDs, or establish the source of the labels.
No flags means no discrepancy in the supplied evidence, not certified
identity. Exit 0 means the report was generated, not that no warnings exist.

## Observed control

On the original-order 80-sheet fictional-plan experiment described in
[BEFORE-ORDER.md](BEFORE-ORDER.md), using generator identities as independent
metadata and null only for the blank page, the actual matcher accepted
69 pairs. This audit flagged exactly one pair, before page 4 to after
page 2, with two occurrences of the revised label. The other 68 had
no flags. The report and input PDF bytes were unchanged. This is
synthetic evidence, not a measured error rate on construction drawings.

The explicit PDF label helper can supply candidate labels, provided
they are independently reviewed before relying on them. PDF label metadata
alone does not prove printed sheet identity.
