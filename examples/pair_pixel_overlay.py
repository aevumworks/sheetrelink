"""Generate a read-only rendered-ink overlay for one receipted accepted pair."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
import pypdfium2 as pdfium

from pair_receipt import verify
from pixel_registration_replay import overlap_slices, register

COLORS = {"shared_ink": (35, 42, 49), "old_only": (190, 45, 54),
          "new_only": (35, 101, 190), "neither": (255, 255, 255),
          "not_compared": (218, 220, 224)}


def selected_pair(report, i, before_count, after_count):
    before, after = report["before"], report["after"]
    if len(before) != before_count or len(after) != after_count or not 1 <= i <= before_count:
        raise ValueError("report page counts or requested page do not match inputs")
    row = before[i - 1]
    j = row.get("partner")
    if row["page"] != i or row["state"] != "paired" or type(j) is not int or not 1 <= j <= after_count:
        raise ValueError("select an accepted old page")
    reverse = after[j - 1]
    if reverse["page"] != j or reverse["state"] != "paired" or reverse.get("partner") != i:
        raise ValueError("pair is not reciprocal")
    angles = [c["rotate_after_ccw"] for c in row["candidates"] if c["page"] == j]
    if len(angles) != 1 or angles[0] not in (0, 90, 180, 270):
        raise ValueError("missing or invalid rotation")
    return j, angles[0]


def draw_mask(page, scale, draw_annots):
    with closing(page.render(scale=scale, grayscale=True, draw_annots=draw_annots)) as bm:
        return np.array(bm.to_pil().convert("L")) < 170


def compose(before, after, dy, dx):
    if before.shape != after.shape or before.ndim != 2:
        raise ValueError("rendered dimensions differ; no overlay generated")
    h, w = before.shape
    if max(abs(dy), abs(dx)) > 12 or abs(dy) >= h or abs(dx) >= w:
        raise ValueError("manual pixel shift outside supported range")
    left, right = overlap_slices(h, w, dy, dx)
    a, b = before[left], after[right]
    output = np.empty((h, w, 3), dtype=np.uint8)
    output[:] = COLORS["not_compared"]
    if a.dtype == b.dtype == np.dtype(bool):
        # Four disjoint pixel classes are encoded in two bits.
        # One palette gather avoids four masks and four scattered writes.
        codes = a.astype(np.uint8)
        codes <<= 1
        codes |= b
        names = ("neither", "new_only", "old_only", "shared_ink")
        palette = np.asarray([COLORS[key] for key in names], dtype=np.uint8)
        output[left] = palette[codes]
        counts = {key: int(np.count_nonzero(codes == n))
                  for n, key in ((3, "shared_ink"), (2, "old_only"),
                                 (1, "new_only"), (0, "neither"))}
    else:
        # Preserve the original NumPy behavior for non-Boolean callers.
        masks = {"shared_ink": a & b, "old_only": a & ~b,
                 "new_only": b & ~a, "neither": ~a & ~b}
        counts = {key: int(np.count_nonzero(mask)) for key, mask in masks.items()}
        for key, mask in masks.items():
            output[left][mask] = COLORS[key]
    counts["not_compared"] = before.size - a.size
    return Image.fromarray(output), counts


def review(before, after, receipt, page, out, dy=0, dx=0):
    if verify(before, after, receipt):
        raise ValueError("input/report receipt mismatch")
    report = json.loads((receipt / "pairs.json").read_text(encoding="utf-8"))
    mode = report.get("render_options", {}).get("draw_annots", True)
    if type(mode) is not bool:
        raise ValueError("unknown annotation render option")
    with pdfium.PdfDocument(before) as a, pdfium.PdfDocument(after) as b:
        j, angle = selected_pair(report, page, len(a), len(b))
        with closing(a[page - 1]) as old, closing(b[j - 1]) as new:
            size, new_size = old.get_size(), new.get_size()
            rotated_size = new_size[::-1] if angle in (90, 270) else new_size
            if size != rotated_size or not all(math.isfinite(v) and v > 0 for v in size):
                raise ValueError("reported page dimensions differ after rotation")
            scale = min(2, 1200/max(size))
            old_mask = draw_mask(old, scale, mode)
            new_mask = np.rot90(draw_mask(new, scale, mode), angle//90)
    suggested = register(old_mask, new_mask)
    image, counts = compose(old_mask, new_mask, dy, dx)
    result = {"before_page": page, "after_page": j, "rotate_after_ccw": angle,
              "pdfium_scale": scale, "draw_annots": mode, "ink_threshold": 170,
              "manual_shift_pixels": {"dy": dy, "dx": dx}, "candidate_registration": suggested,
              "color_counts": counts, "legend_rgb": COLORS,
              "scope": "rendered binary ink in common overlap; not design-change or scale verification"}
    if verify(before, after, receipt):
        raise ValueError("input/report receipt changed while rendering")
    out.mkdir(exist_ok=False)
    image.save(out / "overlay.png")
    (out / "overlay.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "receipt"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--before-page", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dy", type=int, default=0)
    parser.add_argument("--dx", type=int, default=0)
    args = parser.parse_args()
    try:
        result = review(args.before, args.after, args.receipt, args.before_page, args.out, args.dy, args.dx)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError, pdfium.PdfiumError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
