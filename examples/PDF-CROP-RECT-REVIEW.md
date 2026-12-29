# Exact crop-local rectangle placement on offset PDF pages

The [PyMuPDF report #5396](https://github.com/pymupdf/PyMuPDF/issues/5396)
describes rotated-page transformations ignoring a nonzero page origin.
Our independent trial constructs fictional single-page documents using
pypdf and measures PyMuPDF's actual filled rectangle. The checker compares
the on-disk PDF `re` path operands through the separate pypdf parser and
the 72 DPI raster's exact red pixel bounding box through PyMuPDF.

Use the small pure-Python helper for a deliberately constrained contract:

```python
from examples.pdf_crop_rect_coordinates import coordinate_receipt
result = coordinate_receipt(
    (10,100,410,700), (30,140,380,650), (60,160,110,260), 90
)
# PDF rectangle operands: [90, 390, 50, 100]
# Raster bbox (exclusive max): [250, 60, 350, 110]
```

The first two boxes are resolved PDF MediaBox and CropBox coordinates
(bottom-left user space), the rectangle is unrotated crop-local top-left
coordinates, and the page rotation is an explicit right angle.
The helper returns the correct PDF rectangle operands and a transformed
raster box, not a metadata-only rotation. It requires integer boxes,
nonempty rectangles entirely inside the crop, CropBox entirely inside
MediaBox, and a default unit scale. It is not a general PDF drawing or
rendering-equivalence API: other CTMs, inherited box discovery, skew,
UserUnit, annotations, border/antialias behavior and signatures are
outside scope. It does not modify input PDFs.

## Native evidence

```sh
python -m pip install pypdf==6.21.4 pymupdf==1.26.6
python -B examples/pdf_crop_rect_replay.py
python -S -B -m unittest tests.test_pdf_crop_rect_coordinates
# In another isolated environment, repeat with pymupdf==2.3.
```

Four page-box layouts (zero origin, positive origin, negative origin,
inset crop), four rotations and three rectangle placements give 48
cases per release. Each has a native `draw_rect` document and an explicit
low-level PDF path document. Independent on-disk path parsing and raster
bounds agree with the expected explicit placement for all 48 controls
in each version.

| PyMuPDF | Native placements | Incorrect native PDF operands | Incorrect native raster position | Incorrect explicit placements |
| --- | ---: | ---: | ---: | ---: |
| 1.26.6 | 48 | 27 | 27 | 0 |
| 2.3 | 48 | 27 | 27 | 0 |

The native mismatches are all in the three offset/inset layouts with
nonzero rotation. Zero origin and nonrotated controls match in this
experiment. The original rectangle is identical across producers; the
problem is the coordinate origin, not a missing rendering command.
Totals across both versions: 96 native and 96 explicit produced PDFs.
Captured reports: [1.26.6](pdf-crop-rect-1.26.6.json),
[2.3](pdf-crop-rect-2.3.json). These are synthetic integer placements,
not real document measurement, surveying, or a claim of universal
renderer equivalence. No upstream PR is opened.
