# Flattened hatching is not an ignorable annotation

This experiment uses four **fictional vector PDFs** with a fixed frame
and a small movable filled mark. The before/after geometry is known by
construction. The hatch is flattened into normal PDF drawing operations,
overlapping both possible mark positions; it is not a PDF annotation.
No customer drawings are used.

```sh
python -B examples/hatch_overlap_replay.py --out local-hatch-replay
```

The script creates four PDFs, direct binary ink overlays for the declared
synthetic pairs, and a default SheetRelink review-packet attempt. At the
same unshifted PDFium scale 2 and grayscale threshold 170 as the
overlay helper, 1200 × 800 pixels give this controlled result:

| Compared with the base | Changed ink pixels |
| --- | ---: |
| Same file | 0 |
| Move only | 2,656 |
| Hatch only | 23,417 |
| Move and hatch | 25,403 |

The move-only difference pixels are an independent oracle for this
particular plot (not semantic labels for arbitrary drawings). Of those,
335 are no longer changed in the combined overlay. Comparing two
hatched plots with the same hatch leaves 1,986 geometry-change pixels
visible rather than the unhatched 2,656. Excluding the hatch rectangle
would exclude all 2,656 moved-mark difference pixels, **not prove they
are unchanged**. Turning off PDF annotations changes none of the four
rendered masks.

The default one-command packet also declines the known base-to-combined
page pair: 0.362407 candidate score versus the unchanged 0.65 threshold,
with no accepted overlay. This is a meaningful abstention, not a
successful localization result. The separately generated synthetic
overlays show the limitation once page identity is independently known.
Do not automatically lower similarity thresholds or discard hatched
areas. A reviewer needs explicit page identity and source CAD/layer
evidence if deciding whether a design element truly moved.

See the [observed results](hatch-overlap-observed.json). The fixture is
only evidence for this controlled plot, not vendor comparison accuracy,
real-project recall, or a general method of separating hatches from
geometry.
