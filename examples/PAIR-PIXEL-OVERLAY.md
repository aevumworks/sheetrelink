# Inspect one accepted pair as a rendered-ink overlay

This source-only pilot is intentionally narrow: create a matching receipt,
then select one accepted before-page for local review. It validates the
exact input and report bytes both before and after rendering, refuses a
nonreciprocal pair or unequal reported page dimensions after rotation,
and writes a new output directory. A receipt is not authentication.

```sh
python examples/pair_receipt.py run old.pdf revised.pdf pair-results
python examples/pair_pixel_overlay.py old.pdf revised.pdf pair-results --before-page 1 --out overlay-raw
```

The PNG shows shared dark ink in dark gray, old-only ink in red, new-only
ink in blue, white background, and unexamined border in light gray. It uses
one shared render resolution, up to 1200 pixels on the longer page side,
the recorded quarter-turn and annotation option, and a fixed grayscale
threshold. The JSON records counts and a bounded candidate translation.
The candidate is **not applied automatically**. Review the originals before
choosing a manual pixel shift, for example:

```sh
python examples/pair_pixel_overlay.py old.pdf revised.pdf pair-results --before-page 1 --out overlay-aligned --dy 4 --dx -6
```

The sign convention moves the newer rendered image in reference pixel
coordinates (positive y down, positive x right). An explicit shift compares
only the common area and marks excluded borders. This is not a drawing
change detector: antialiasing, redline colors, backgrounds, scale, skew,
repeated patterns and different PDF render settings can change pixels.
It does not measure dimensions or certify construction correctness.
The local output depicts the supplied documents; treat it as private
when the inputs are confidential. No uploads or original-file changes.
