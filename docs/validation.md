# What v0.1.0 was tested on

All counts below refer to runs on Windows with Python 3.13.9, NumPy 2.4.4, SciPy 1.18.1, Pillow 12.2.0, pypdfium2 5.15.2 and ReportLab 5.1.0. PDF rasterizers and floating-point libraries can shift scores slightly. Both tests used the default thresholds.

## Synthetic stress set

From the source root, run `python bench.py`. The script creates 41 before pages and 43 after pages in a temporary directory. The layout seeds 1001–1040 are separate from the demo and development examples. Each retained drawing has an edited partition and revision mark, a random quarter turn and a shift of up to seven PDF points per axis. The pages are shuffled. Two of the revisions appear twice. Each document also contains a blank page.

| Observation | Result |
| --- | ---: |
| Unique retained sheets linked to the correct page | 34 / 34 |
| Correct rotations among those links | 34 / 34 |
| Incorrect links or accepted duplicate groups | 0 |
| Old sheets flagged for review | 2 |
| New sheets flagged for review | 4 |
| Unpaired nonblank sheets on each side | 4 |
| Unique links found by pairing the same page numbers | 0 / 34 |

The page-number comparison illustrates this particular permutation. It does not measure an advantage over other visual matchers. All these plans come from one generator. This test checks expected behavior under controlled changes, not field accuracy.

## Replay a public scan

The [US Library of Congress scan of HABS MA-1033](https://tile.loc.gov/storage-services/master/pnp/habshaer/ma/ma0200/ma0255/data/ma0255data.pdf) contains nine pages of historical material on the Mary Fiske Stoughton House, including text and a plan. The scan is not bundled. The file used here had SHA-256 `375a98ecafdb245bd828a1b23285bf153ee731c75de06dda78253d183f72131c`.

To recreate this check, download the file as `ma0255data.pdf` in a scratch directory. Install the optional test dependency with `python -m pip install pypdf==7.3.1`. Run the following Python in that directory.

```python
from pypdf import PdfReader, PdfWriter

source = PdfReader("ma0255data.pdf")
out = PdfWriter()
for i, number in enumerate([9, 3, 5, 1, 7, 4, 2, 8, 6]):
    out.add_page(source.pages[number - 1]).rotate((i % 4) * 90)
out.write("turned.pdf")
```

Run `python -m sheetrelink match ma0255data.pdf turned.pdf --out replay`. The observed partners in before-page order were `4, 7, 2, 6, 3, 9, 5, 8, 1`. All nine partners and corrective rotations agreed with the transformation. This is a reorder and rotation check on the same scan. It does not test two independent revisions.

## Known failure modes

The development trial exposed a sensitivity to translation. With an artificial one-pixel shift on the 96 × 96 maps, only 16 of 30 known links survived the thresholds. Centering the ink before feature extraction recovered those 30 links. That trial informed development and is separate from the stress set.

The small classifier learns within each job. Its synthetic training edits cover modest changes. Repeated templates can dominate the visual descriptors, and different old pages may actually be near-identical negatives. Review possible missed links as well as automatic links. Never use a score as construction approval.
