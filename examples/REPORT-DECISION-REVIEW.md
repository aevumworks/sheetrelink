# Check decisions across the three human/machine reports

A PDF preview, a spreadsheet and a JSON result can disagree even when their row counts look right. This read-only example checks the decision labels of SheetRelink 0.1.1's existing `pairs.json`, `pairs.csv` and `review.pdf`:

```sh
python -m sheetrelink demo --out ./fictional-report
python examples/report_decision_review.py ./fictional-report
```

The actual demo produces 13 machine-readable decisions and 10 PDF decisions (the 3 paired newer pages are already represented under their older partners). In the regression:

* The original reports agree.
* Reversing the order of CSV rows still agrees, because decisions are keyed by side and page.
* Swapping two reciprocal pairs in the CSV preserves every row count and reciprocal relationship, but disagrees with JSON in 4 rows.
* Reordering the two generated review PDF pages preserves both pages but disagrees with the expected decision slots.

Exit 0 means the compared decisions agree, 1 means differences, and 2 means the input or layout could not be reviewed. PDF slots are one-based across the pages (six slots per page). It compares only state and linked page number, not scores, candidate ordering, thumbnails, all visible text, or drawing correctness. The JSON report serves as the stated reference, not independent evidence that a pairing is correct. This is limited to the existing fixed review PDF layout and trusted local reports, capped at 32 MiB per report and 100 PDF pages. Verify the input/version provenance separately, for example with `pair_receipt.py`.

Reproduce the real-file control and negative cases: `python -m unittest discover -s tests -p test_report_decision_review.py -v`.
