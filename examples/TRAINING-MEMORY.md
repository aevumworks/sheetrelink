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

## Combined optimizations, full pipeline replay

The training and top-two changes together were measured against the
pre-optimization source `1388a66b75f07349eda1f83cec53d94fc3a0b15a`
using current source `16168f2a0e0eecc7e149377c8b97d0aa7442e8f4`.
The same generated 65-page older and 65-page newer PDFs (including
duplicates, removals, new pages, rotations, shifts and blanks) were
processed by two separate Linux processes per run. Wall time includes
process launch, PDF decoding, fitting, scoring and report writing.

| Sequential run order | Baseline peak RSS | Current peak RSS | Baseline wall time | Current wall time |
| --- | ---: | ---: | ---: | ---: |
| Baseline first | 494,144 KiB | 151,616 KiB | 11.840 s | 7.474 s |
| Current first | 493,752 KiB | 151,352 KiB | 9.217 s | 8.959 s |

Both runs observed roughly 69% lower peak RSS. Wall time varied
substantially with run order, so these two measurements do not support
a stable whole-pipeline speedup factor. Both variants produced 58
accepted links and byte-identical `pairs.json`, `pairs.csv` and
`review.pdf` (the PDF SHA-256 was
`c7a75dc87250d1c305e7b50ae5e33f33a73ee4523a48f436ca551df6d2bd6880`
in both runs). This is controlled synthetic equivalence, not a
new estimate of drawing-matching accuracy.

From the current source checkout, with the baseline already checked out
in a separate trusted local folder and dependencies installed:

```sh
python -m examples.full_pipeline_replay /path/to/baseline
python -m examples.full_pipeline_replay /path/to/baseline --current-first
```

The replay executes the trusted local baseline and current source.
It generates PDF fixtures and outputs only in temporary directories;
no network or real drawings are needed. It reports Linux RSS units,
output hashes, exact equality, run order and elapsed time.
