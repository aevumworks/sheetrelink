# Three checks for one drawing-delivery workflow

A batch succeeds, its drawing report looks complete, and the recipient receives a folder. Those are separate acceptance questions. This closed fictional replay combines three complementary tools, not a production pipeline or a guarantee of drawing correctness.

Use trusted source checkouts of all three repositories as siblings. The tested revisions are [BatchReceipt 60b9dbe](https://github.com/aevumworks/batchreceipt/tree/60b9dbe952e4c4d0e3dbb76f527c6782d7a19c28), [PackReceipt cab9acb](https://github.com/aevumworks/packreceipt/tree/cab9acb3821cc8e67303f6b680101456cbde6468), and SheetRelink's source (base `61640d550eb287da00f00c0ff5307adea16bf56a` plus this example). Install SheetRelink dependencies normally, then from its checkout:

```sh
python -m examples.three_receipts_replay ../batchreceipt ../packreceipt
```

It produces two sets of fictional revision reports in a temporary directory, and independently checks declared batch artifacts, source/report byte binding, and the received package. No real drawings, external service, or publication. Actual Python 3.12 execution gave:

| Case | Producer exit | BatchReceipt | SheetRelink pair receipt | PackReceipt received folder |
| --- | ---: | --- | --- | --- |
| Omit job B | 0 | Reject; `b` | Not attempted | Not attempted |
| Replace B's revision after generating its report | 0 | Pass | Reject B | Pass (manifest created later) |
| Correct control | 0 | Pass | Pass both | Pass |
| Remove B's note after folder manifest | 0 | Pass | Pass both | Reject |

For the stale case the test deliberately creates a folder manifest despite the prior pair failure, to show why a successful byte-for-byte transfer cannot establish that a report describes the right source revision. Do not do that in an actual delivery. A failed earlier check should stop approval until a human reviews it. No automatic retry, source amendment or transfer occurs. A matching pair receipt is not a certification that a visual link is correct; a folder manifest is not proof of provenance, authenticity or semantic correctness. The example's results are assertions, not a customer case or measured production failure rate.
