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
the media/crop box, positive axis-aligned matrices, default UserUnit,
no rotated page, annotations, vector/text paint, forms, or other unsupported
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
