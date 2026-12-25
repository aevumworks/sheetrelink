# When the map moves but the title block does not

The public [Montana FWP project archive](https://fwp.mt.gov/aboutfwp/design-and-construction/recently-bid-projects), November 30, 2023, Somers Beach Host Pads (7216806), includes the [original drawings](https://fwp.mt.gov/binaries/content/assets/fwp/aboutfwp/design-and-construction/2023/nov/somers-beach-host-pads/20.-drawings-somers-beach-state-park-host-pads-plans-100-for-construction.pdf) and [addendum 1](https://fwp.mt.gov/binaries/content/assets/fwp/aboutfwp/design-and-construction/2023/nov/somers-beach-host-pads/addendum-1-somers-state-park-host-site-improvements.pdf). Download both from the publisher; the replay checks their exact hashes. The addendum describes corrections to the site-plan notes and electrical details. The two introductory letter-size pages are not drawings.

Using the unchanged default matcher, six of seven title-confirmed sheet pairs were accepted correctly (old pages 1–4, 6–7 to revised 3–6, 8–9). The detailed site sheet (5 to 7) was withheld at score 0.626274. The separate manual-pair tool produced an unshifted overlay, but the map was visibly displaced relative to the stable title block. Comparing all pixels or shifting the entire sheet cannot distinguish this layout change from plan edits.

```sh
python examples/montana_viewport_replay.py original.pdf addendum.pdf
```

Requires the project's Python dependencies and Poppler `pdftoppm`. The script uses three manually selected fixed raster regions (two disjoint map regions, one title region), at 1200 pixels wide and threshold 170. No pixels are uploaded or written outside a temporary render directory. The map shift chosen from the upper region is applied to the disjoint lower region only as a comparison. Both renderers independently found the same map shift: compare old coordinates to revised coordinates **+104 px horizontally, −2 px vertically**. The title region instead preferred (0,+1).

| Renderer | Two map regions, unshifted differing pixels | Using upper-region shift in both | Title region raw → using map shift |
| --- | ---: | ---: | ---: |
| PDFium | 31,077 | 10,066 | 2,327 → 7,242 |
| Poppler | 23,796 | 10,039 | 1,811 → 6,348 |

Both map regions contain 226,925 pixels combined per rendering. All same-source controls found zero shift and zero differences. Integer shared/union counts at the top five candidates were checked by direct slicing, independently from FFT correlation. Counts vary with the renderer; the shared displacement is the observed evidence.

This is an exploratory two-document case, not a general automatic alignment method, design-change count or approval. The map shift remains a manual review hypothesis, and the residuals may include real changes, changed rasterization and non-translational layout changes. The original automatic matcher and default whole-page overlay remain unchanged. Do not use a local shift to silently remove differences, or infer physical distances from pixels.

## Review a declared region without changing the automatic match

For the specific upper-map hypothesis above, the manual-pair tool can
now take two explicit same-size boxes in rendered pixel coordinates
(x0, y0, x1, y1; half-open, after any declared rotation). Keep the old
whole-sheet comparison for context; this command does not silently
apply the shift or overwrite the prior packet.

```sh
python examples/manual_pair_overlay.py run original.pdf addendum.pdf --before-page 5 --after-page 7 --before-box 420 70 835 365 --after-box 524 68 939 363 --out upper-region
python examples/manual_pair_overlay.py verify original.pdf addendum.pdf --out upper-region
```

On the pinned PDFs, the report compares 122,425 pixels, leaves
809,975 pixels per page unexamined, and finds 3,101 old-only and 2,416
new-only pixels. The PNG embeds both full-page ink thumbnails with
marked boxes and the selected crop overlay. The receipt binds both
source files, coordinates, PNG and JSON; selected boxes remain
reviewer hypotheses. Unequal, empty or out-of-bounds boxes are refused,
and box mode cannot also use the whole-page manual shift flags.
