# Stable top-two selection without a complete sort

SheetRelink needs only the best and second-best match in each
direction, with the first page winning an exact score tie. For finite
floating-point score matrices, two argmax passes preserve that
ordering: select the first maximum, mask it in a copy, select the
next maximum. This reduces the selection stage from sorting each row
to linear scans; scoring all pairs remains unchanged. Other input
types and nonfinite values retain the prior stable-sort path.

The independent tests compare the old stable sort to the new
selection on all 5,460 rows over four score values and widths 1–6,
both directions of a seeded rectangular matrix, and fallback cases.
The input arrays remain unchanged.

A local microbenchmark of seeded score matrices with repeated values
(NumPy 2.3.5, Python 3.12, five-run median, one BLAS thread) observed:

| Shape | Direction | Old sort | New top-two |
| --- | --- | ---: | ---: |
| 111 × 111 | Forward | 0.397 ms | 0.027 ms |
| 111 × 111 | Transposed | 0.395 ms | 0.027 ms |
| 512 × 512 | Forward | 18.568 ms | 0.404 ms |
| 512 × 512 | Transposed | 18.067 ms | 1.062 ms |
| 2048 × 2048 | Forward | 347.068 ms | 23.035 ms |
| 2048 × 2048 | Transposed | 400.183 ms | 54.232 ms |

Every tested order and gap is identical. The synthetic PDF benchmark
also reports the same 34 correct pairs, zero wrong or ambiguous pairs,
and 34/34 correct rotations before and after. These are selection-stage
measurements, not end-to-end throughput or accuracy improvements.
Large score matrices still need quadratic storage; the new method
makes one array copy and does not reduce the number of pair scores.

```sh
python -m unittest tests.test_choice_ranking -v
python bench.py
```

## Separate-checkout delivery regression

We also ran the actual CLI from the old source
`1388a66b75f07349eda1f83cec53d94fc3a0b15a` and the new source
`3cfce8a12b4636149e6781088961c95a84132432` on the same generated PDF
inputs, with identical dependencies and one BLAS thread.

| Fictional drawing scenario | Older/newer page counts | Byte-identical JSON, CSV and PDF |
| --- | ---: | ---: |
| Demo with rotation and duplicate | 6 / 7 | All 3 |
| Stress set with edits, rotation and reorder | 41 / 43 | All 3 |
| Singleton, rotated | 1 / 1 | All 3 |
| Repeated pages | 3 / 3 | All 3 |
| Blank-only | 2 / 1 | All 3 |

All 15 delivered artifacts were byte-identical between the two
checkouts. This is a stronger contract than comparing only accepted
pair counts: candidate scores, margins, unresolved rows and the PDF
review all agree in these five synthetic scenarios. It does not
establish equality across library versions, operating systems or
all possible PDFs. A new local regression compares the three demo
artifacts to the original sorting reference in the same environment.
