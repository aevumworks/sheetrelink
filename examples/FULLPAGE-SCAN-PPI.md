# A scanned page's placed resolution is not image DPI metadata

A practical archival workflow example: Beijing's
[notice 京规自发〔2026〕379号](https://ghzrzyw.beijing.gov.cn/zhengwuxinxi/zcwj/gfxwj/202611/t20261126_4958442.html)
took effect on December 1, 2026. Its
[attachment 3](https://ghzrzyw.beijing.gov.cn/zhengwuxinxi/zcwj/gfxwj/202611/P020261126485819557475.pdf)
recommends at least 200 dpi for scanned text-document electronic files.
This is a narrow local evidence check, not an official intake or legal
compliance validator.

```sh
python -m pip install pypdf==6.21.4
python examples/fullpage_scan_ppi.py scanned.pdf --threshold 200
python -m unittest discover -s tests -p test_fullpage_scan_ppi.py -v
```

The PDF's original physical placement and raster pixel count determine
effective PPI along each axis. They do not establish the scanner's actual
optical resolution, whether the source was upsampled, legibility or
authenticity. The checker requires a single unmasked image exactly filling
the media box or a valid contained crop box, positive axis-aligned matrices, positive numeric
UserUnit (default 1), integer quarter-turn page rotation, no annotations,
vector/text paint, forms, or other unsupported
operators. It intentionally withholds measurement for mixed or more complex
pages instead of guessing. It does not modify, upload, render or approve a PDF.
Exit 0 means every page in this subset meets the supplied effective PPI
threshold; exit 1 means below or unmeasured; exit 2 means invalid input.

## Exact threshold control

Actual synthetic PDFs with a 10 × 10 inch page and image metadata set
to 300 dpi, using ReportLab 4.4.10, Pillow 13.0.0, pypdf 6.21.4, and
Poppler pdfimages 25.03.0:

| Raster dimensions | pdfimages -list x/y PPI | Exact placed x/y PPI | At least 200 in both axes? |
| --- | --- | --- | --- |
| 1990 × 2000 | 199 / 200 | 199 / 200 | No |
| 1996 × 2000 | 200 / 200 | 199.6 / 200 | No |
| 2000 × 2000 | 200 / 200 | 200 / 200 | Yes |
| 2004 × 2000 | 200 / 200 | 200.4 / 200 | Yes |
| 3000 × 1500 | 300 / 150 | 300 / 150 | No |

The 199.6 case demonstrates the rounded list output's ambiguity at an
explicit threshold. This is not a Poppler defect; integer PPI display
is insufficient for deciding a precise boundary. A vector-only page
and a vector page with a small low-PPI raster logo are unmeasured, not
rejected as low-resolution scans. The regression tests cover threshold
cases, a composed transform, a repeated image, and original-file
preservation. They use invented PDFs; no actual archival submission
or certification is claimed. Other submission requirements, including
signature validity, file-size limits and unobscured content, are
outside this tool.


## Same page coordinates, different physical size

PDF 1.6 introduced the optional [UserUnit page entry](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf#page=144).
Each default user-space unit has a physical length of UserUnit / 72
inches. For a single image placed across a width of `sx` default user
units, the effective horizontal PPI is `72 * pixel_width / (sx * UserUnit)`;
the same scale applies vertically. The checker now includes this
factor for positive numeric values, leaving invalid values unmeasured.

In four invented PDFs the raster dimensions (2000 × 1200) and placement
(720 × 360 user units) are identical, and only UserUnit differs. A
separate MuPDF 1.26.6 inspection of the physical page rectangle and
image pixels corroborated the exact calculation.

| UserUnit | Physical page (inches) | pdfimages 25.03.0 x/y PPI | Exact placed PPI (both axes) | At least 200? |
| --- | --- | --- | --- | --- |
| 0.5 | 5 × 2.5 | 200 / 240 | 400 / 480 | Yes |
| 1 | 10 × 5 | 200 / 240 | 200 / 240 | Yes |
| 1.25 | 12.5 × 6.25 | 200 / 240 | 160 / 192 | No |
| 2 | 20 × 10 | 200 / 240 | 100 / 120 | No |

In these particular synthetic files, the list output was unchanged
across the four placements; treating those displayed values as exact
physical PPI would give false acceptance at the stated threshold.
This is limited to the tested tool version and crafted fixtures, not
a general claim about all Poppler operations. The checker measures
declared physical geometry and is not a PDF conformance validator or
a guarantee that every viewer, printer, or scanning system honors
UserUnit. Input bytes were unchanged.


## Display-axis PPI on rotated scans

The page dictionary's [Rotate entry](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf#page=143)
specifies integer multiples of 90 degrees. The coverage check still
uses unrotated default user-space coordinates; the reported x/y PPI
now refer to displayed page axes. A quarter-turn of 90° or 270°
swaps those two values, but it does not change a threshold requiring
both axes to meet the same PPI.

Eight synthetic files placed the same asymmetric red/blue 2000 × 1200
image over a 720 × 360 user-space page. Only UserUnit and page rotation
changed. MuPDF 1.26.6 rendered each at 72 dpi; the raster dimensions and
the orientation of the color split independently confirmed the new
display-axis values.

| UserUnit | Rotate | Rendered page at 72 dpi | Display x/y PPI | At least 200? |
| --- | --- | --- | --- | --- |
| 1 | 0°, 180° | 720 × 360 | 200 / 240 | Yes |
| 1 | 90°, 270° | 360 × 720 | 240 / 200 | Yes |
| 1.25 | 0°, 180° | 900 × 450 | 160 / 192 | No |
| 1.25 | 90°, 270° | 450 × 900 | 192 / 160 | No |

The independent color split changed from vertical to horizontal on
quarter-turns. The tests also cover equivalent rotations above 360°
and negative rotations, and refuse a malformed 45° Rotate value.
Arbitrary rotation embedded in content matrices, content-level clipping
and mixed painting remain outside the subset. Original files were not changed.


## Cropping a scan does not resample it

PDF's [CropBox page entry](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.6.pdf#page=143)
defines the visible page region; it does not change the image placement
matrix. The checker now accepts a positive crop contained within or equal
to the media box, when one unmasked image fills either box exactly. It
uses the full placement matrix, not the visible crop dimensions, for PPI.
A crop outside the media box, zero-area crop, or partially covered
visible page remains unmeasured. The original painting restrictions
still apply.

Actual invented 1800 × 1200 raster, MediaBox 720 × 360 points, independently
inspected and rendered at 72 dpi by MuPDF 1.26.6:

| Placement (points) | Visible page (points) | Effective x/y PPI | Receipt at 200 |
| --- | --- | --- | --- |
| 720 × 360 | 720 × 360 | 180 / 240 | Below |
| 720 × 360, cropped | 360 × 180 | 180 / 240 | Below |
| 360 × 180, exactly fills crop | 360 × 180 | 360 / 480 | At or above |
| 350 × 180, 10-point blank margin | 360 × 180 | Not assessed | Unmeasured |

Dividing the full raster pixel count by the smaller visible crop size
would incorrectly report 360 / 480 in the second row, although MuPDF's
image placement remains 720 × 360. In the fourth row MuPDF rendered
a white margin, corroborating the refusal. All cases preserve the
original PDF bytes. This does not establish optical scanner resolution,
image legibility or correctness of arbitrary clipped PDFs.
