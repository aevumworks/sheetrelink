# Does reordering the training PDF change decisions?

Unlike a permutation of the newer sheets, a permutation of the older
sheets changes the sampling and augmentation order used to fit the
matcher. This distinction matters when comparing repeated QA runs.

Run from the source checkout (no external drawings or downloads):

```sh
PYTHONPATH=. python examples/before_order_replay.py
```

This replay extends the existing fictional-plan benchmark to 40 and 80
nonblank older sheets plus a blank. For each size, the revised set includes
unique changed plans, repeated source seeds with independent rotations and
offsets, removed plans, new plans and a blank. It uses one fixed revised
raster set and eight orders of the same older raster maps (original,
reverse and shuffles with seeds 0 through 5). Physical older identities
are mapped back to their generator seeds before comparing decisions.
The 80-sheet training set also exercises the 64-page sample limit.

Observed locally on NumPy 2.3.5 and SciPy 1.17.0, with the unchanged
matcher and its default thresholds:

| Older nonblank | Unique ground-truth links | Unique correct links per order | Orders with an accepted non-unique link |
| --- | ---: | ---: | ---: |
| 40 | 34 | 34/34 in all eight | 0/8 |
| 80 | 68 | 68/68 in all eight | 7/8 |

In the smaller set, one removed sheet changed from unpaired to review in
one shuffle. In the larger set, one repeated source seed was accepted
in seven orders and left for review in one. Such an accepted link has no
unique ground truth in this synthetic experiment. No accepted wrong
*unique* link was observed. Every uniquely matched physical partner
remained the same across the eight orders for each size.

These are controlled fictional draws with fixed training parameters,
not a sample of construction projects or evidence of a field error rate.
The study does not choose an ordering to improve the result or change
the classifier. Keep the original older PDF and the exact source
revision with a review report for reproducibility. If duplicate sheet
identities are known, verify them independently instead of treating a
high reciprocal score as proof of a unique match.

Use the [accepted-link label audit](ACCEPTED-LABEL-AUDIT.md) to flag
observed duplicate IDs on already accepted pairs for manual review.
