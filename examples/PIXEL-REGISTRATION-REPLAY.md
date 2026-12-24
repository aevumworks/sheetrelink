# Before claiming drawing changes, control for translation

Page identity alone does not align drawing pixels. This local experiment
renders its own fictional PDF pages at 2 pixels per PDF point, excluding
separate PDF annotations. A fixed threshold below grayscale 170 defines
a binary ink mask; a ±12-pixel integer translation search ranks candidates
by shared ink counts. It uses an FFT to find candidate overlap counts,
rounds near-integer results and directly validates the winning overlap
count. An exact tie or a winning shift at the search boundary yields no
alignment candidate. A unique maximum is not proof of correct registration.

```sh
OPENBLAS_NUM_THREADS=1 python examples/pixel_registration_replay.py
```

Observed synthetic controls (864,000 pixels before cropping):

| Known edit | Different pixels before candidate alignment | Different pixels in aligned common overlap |
| --- | ---: | ---: |
| identical | 0 | 0 |
| translated by 3 × 2 PDF points | 111,244 | 0 |
| quarter-turn, undone using known orientation | 41 | 41 |
| one synthetic plan edit | 3,132 | 3,132 |
| same edit plus translation | 113,660 | 3,132 |

Translation excludes 9,096 border pixels in these two shifted cases;
the report counts this area explicitly, not as unchanged. Rasterization
differences remain even for the known quarter-turn control. These are
binary rendered pixels, not design changes, geometry extraction, legal
review or page-scale certification. This is a fixed synthetic study;
a larger translation, repeated pattern, different rendering geometry,
skew or actual border changes needs independent review. The matcher
and acceptance logic are unchanged.
