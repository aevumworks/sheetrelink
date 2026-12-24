# Reuse training anchors and bound descriptor batches

Each sampled old sheet contributes sixteen training examples, sharing
the same anchor. Previously the matcher computed an anchor descriptor
for every repeated copy and described all augmented examples at once.
The training pair order, random generator, examples and labels are
unchanged. We now describe each sampled anchor once, calculate example
descriptors in batches of at most 64, and compute the same row-wise
products and sums. The small five-column feature matrix is retained.

In a local experiment, 64 fictional PDF sheets were rasterized and
centered once, then the same saved float32 maps were supplied to separate
old and new Python processes. The original source was
`6209a99b214fc61bb472acc1bcd8436d7d9f35e4`. With one BLAS thread, the
first sequential run measured:

| | Original | Batched |
| --- | ---: | ---: |
| Process peak RSS (Linux KiB) | 464,368 | 121,136 |
| Fit wall time (seconds) | 1.598 | 0.956 |

Two additional processes per condition observed peak RSS in
464,360–464,496 KiB and 123,336–123,352 KiB respectively. They ran while
other tests were active, so timings from those repetitions are not
used as a controlled speed benchmark. All six fitted parameters were
exactly equal in each observed comparison.

This reduces observed process peak RSS by roughly 74% for this isolated
fit workload, not for complete drawing pairs or arbitrary machines.
PDF rasterization, all-pairs scoring and report generation are unchanged.
A regression compares the old repeated-descriptor calculation to the
batched feature matrix across lengths 1, 63, 64, 65 and 129; every
feature value is exactly equal in the test environment.

```sh
python -m unittest tests.test_training_features -v
```
