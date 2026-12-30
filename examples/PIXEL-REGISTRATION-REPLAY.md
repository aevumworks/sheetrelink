# Before claiming drawing changes, control for translation

Page identity alone does not align drawing pixels. This local experiment
renders its own fictional PDF pages at 2 pixels per PDF point, excluding
separate PDF annotations. A fixed threshold below grayscale 170 defines
a binary ink mask; a ±12-pixel integer translation search ranks candidates
by shared ink counts. It uses an FFT to find candidate overlap counts,
rounds near-integer results and directly validates the winning overlap
count. An exact tie or a winning shift at the search boundary yields no
alignment candidate. A unique maximum is not proof of correct registration.

The bounded search does not require the entire linear correlation
surface. Padding each axis to at least its original length plus the
search radius makes the requested signed lag window alias-free: any
wrapped contributor would need a lag outside the original overlap.
The real FFT evaluates just this padded extent; extraction retains the
historic sign and row order. Independent direct counts check every lag
on several small rectangular masks, including opposing edge pixels.
On a synthetic 1200 × 1600 mask with a 32-pixel radius, one local run
measured approximately 277 MB versus 66 MB of traced allocations for
the full and bounded FFT respectively; the complete returned alignment
report was identical. This is a computational memory measurement, not
a claim of more accurate registration or whole-process memory usage.
Run against either checkout (NumPy 2.3.5 / SciPy 1.17.0 in this trial):

```python
import sys, tracemalloc, numpy as np
sys.path.insert(0, "examples")
from pixel_registration_replay import register
a = np.random.default_rng(3).random((1200, 1600)) < .12
b = np.zeros_like(a)
b[7:, :-9] = a[:-7, 9:]
tracemalloc.start()
print(register(a, b, radius=32))
print(tracemalloc.get_traced_memory()[1])
tracemalloc.stop()
```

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
