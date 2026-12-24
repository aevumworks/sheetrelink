"""Build a local, self-contained PDF review notebook from explicitly supplied overlays."""
import argparse
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from pair_pixel_overlay import COLORS


def read_overlay(folder):
    report = json.loads((folder / "overlay.json").read_text(encoding="utf-8"))
    counts = report["color_counts"]
    if set(counts) != set(COLORS) or any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("invalid overlay color counts")
    if any(type(report[key]) is not int or report[key] <= 0 for key in ("before_page", "after_page")):
        raise ValueError("invalid page numbers")
    with Image.open(folder / "overlay.png") as im:
        if im.mode != "RGB" or im.width * im.height > 2_000_000:
            raise ValueError("expected bounded RGB overlay PNG")
        pixels = np.asarray(im)
        if sum(counts.values()) != im.width * im.height or any(
                np.count_nonzero(np.all(pixels == color, axis=2)) != counts[key]
                for key, color in COLORS.items()):
            raise ValueError("overlay PNG counts differ from JSON")
        image = im.copy()
    compared = sum(counts.values()) - counts["not_compared"]
    if compared <= 0:
        raise ValueError("no compared pixel area")
    changes = counts["old_only"] + counts["new_only"]
    return {"before": report["before_page"], "after": report["after_page"],
            "counts": counts, "compared": compared, "ratio": Fraction(changes, compared),
            "changes": changes, "image": image}


def write_report(folders, out):
    if not 1 <= len(folders) <= 32:
        raise ValueError("supply 1–32 overlay directories")
    rows = [read_overlay(folder) for folder in folders]
    if len({r["before"] for r in rows}) != len(rows) or len({r["after"] for r in rows}) != len(rows):
        raise ValueError("duplicate before or after page")
    rows.sort(key=lambda r: (-r["ratio"], r["before"]))
    buffer = BytesIO()
    c = Canvas(buffer, pagesize=(760, 620), invariant=True, pageCompression=1)
    c.setTitle("SheetRelink rendered-ink review")
    def text(x, y, s, size=11, color="#20323D", bold=False):
        c.setFillColor(HexColor(color))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, s)
    def bar(title, subtitle):
        c.setFillColor(HexColor("#123A40"))
        c.rect(0, 544, 760, 76, fill=1, stroke=0)
        text(28, 586, title, 22, "#FFFFFF", True)
        text(28, 560, subtitle, 11, "#D9E7E6")
    def footer():
        text(28, 22, "Only supplied overlays. Pixel difference is not design severity or approval.", 10)
    for start in range(0, len(rows), 19):
        bar("SheetRelink / Review queue", f"{len(rows)} supplied pairs; sorted by rendered pixel difference fraction")
        text(28, 520, "Before / After", 11, bold=True)
        text(220, 520, "Different", 11, bold=True)
        text(358, 520, "Compared", 11, bold=True)
        text(503, 520, "Fraction", 11, bold=True)
        text(624, 520, "Excluded", 11, bold=True)
        for i, r in enumerate(rows[start:start+19]):
            y = 496 - i*23
            if i % 2 == 0:
                c.setFillColor(HexColor("#F0F5F5"))
                c.rect(22, y-5, 716, 21, fill=1, stroke=0)
            text(28, y, f"{r['before']} / {r['after']}", bold=True)
            text(220, y, f"{r['changes']:,}")
            text(358, y, f"{r['compared']:,}")
            text(503, y, f"{float(r['ratio']):.3%}")
            text(624, y, f"{r['counts']['not_compared']:,}")
        footer()
        c.showPage()
    for r in rows:
        bar(f"Before {r['before']} / After {r['after']}",
            f"{r['changes']:,} of {r['compared']:,} compared pixels | {float(r['ratio']):.3%} difference")
        c.drawImage(ImageReader(r["image"]), 28, 90, 704, 435,
                    preserveAspectRatio=True, anchor="c")
        x = 28
        for key, label in [("shared_ink","Shared"),("old_only","Old only"),
                           ("new_only","New only"),("not_compared","Excluded")]:
            rgb = COLORS[key]
            c.setFillColorRGB(*(v/255 for v in rgb))
            c.rect(x, 57, 10, 10, fill=1, stroke=0)
            text(x+15, 57, f"{label}: {r['counts'][key]:,}", 10)
            x += 175
        footer()
        c.showPage()
    c.save()
    with out.open("xb") as stream:
        stream.write(buffer.getvalue())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("overlays", nargs="+", type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    try:
        write_report(a.overlays, a.out)
    except (OSError, ValueError, KeyError, TypeError) as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
