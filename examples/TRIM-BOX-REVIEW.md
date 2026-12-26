# Identical previews can hide changed trim margins

A PDF delivery can preserve its usual preview and MediaBox size while changing
the explicitly declared TrimBox. This read-only pilot complements the
[declared paper review](DECLARED-PAPER-REVIEW.md), without changing matching
decisions or judging whether the change was intentional.

A fictional 600 × 360-point page was authored with ReportLab 4.4.10 and cloned
using pypdf 6.21.4. PDFium's default 600 × 360 previews had exactly the same
decoded pixel SHA-256 for all four valid inputs; PyMuPDF 1.26.6 independently
reported the following trim rectangles (native coordinates in this symmetric
vertical placement):

| Variant | TrimBox | Native left/bottom/right/top margins |
|---|---|---|
| Reference | 20,20,580,340 | 20,20,20,20 |
| Shift, same trim size | 30,20,590,340 | 30,20,10,20 |
| Shrink | 20,20,570,340 | 20,20,30,20 |
| Absent declaration | absent | unavailable |

The absent case is deliberately **unavailable**, rather than treating an
implicit renderer default as explicit approval. The separate paper-review
helper reports identical declared MediaBox dimensions for all four.

```sh
python -m pip install pypdf==6.21.4
python examples/trim_box_review.py before.pdf after.pdf out/pairs.json
```

The helper checks only reciprocal accepted pairs and reports ordered margins
from the declared MediaBox in native page coordinates multiplied by UserUnit.
Exit 1 means a margin changed or evidence is unavailable. It does not
compare orientation-normalized geometry, effective cropping, print renderer
settings, bleed, drawing scale, or absolute sheet dimensions. Use the
declared-paper review alongside it. It does not rewrite PDF files or certify
anything. Unsupported or out-of-bounds declarations are unavailable.

Native replay:
`python -m unittest discover -s tests -p test_trim_box_review.py -v`.

## End-to-end receipt and reordering replay

Run from the source checkout:
```sh
python -m examples.trim_box_pair_replay
```

The replay creates three fictional sheets using the repository's existing demo
generator, reorders them, and changes only the optional trim declarations.
The actual matcher accepts 1→2, 2→3, 3→1; the three corresponding decoded
pixel hashes match exactly. The byte receipt and paper-size review both exit
0, but trim review exits 1 (changed margin, unavailable declaration, same).
Both input file hashes remain unchanged. Two separate fresh executions
produced identical aggregate JSON. This is a controlled local experiment,
not a field-data accuracy claim or approval of a printing process.
