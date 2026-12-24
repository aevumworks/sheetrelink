"""Flag page-shape changes in accepted pairs without changing match decisions."""

import argparse
import json
import math
from pathlib import Path

import pypdfium2 as pdfium


def page_sizes(path):
    with pdfium.PdfDocument(path) as doc:
        sizes = []
        for page in doc:
            try:
                sizes.append(page.get_size())
            finally:
                page.close()
        return sizes


def review(report, before, after, tolerance=.05):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be finite and nonnegative")
    for side, sizes in (("before", before), ("after", after)):
        rows = report[side]
        if len(rows) != len(sizes) or [r["page"] for r in rows] != list(range(1, len(sizes) + 1)):
            raise ValueError(f"{side} page count/order does not match report")
        if any(not all(math.isfinite(v) and v > 0 for v in size) for size in sizes):
            raise ValueError(f"{side} has an invalid page size")
    result = []
    for row in report["before"]:
        if row["state"] != "paired":
            continue
        i, j = row["page"], row["partner"]
        if type(j) is not int or not 1 <= j <= len(after):
            raise ValueError("invalid partner page")
        reverse = report["after"][j - 1]
        if reverse["state"] != "paired" or reverse["partner"] != i:
            raise ValueError("nonreciprocal pair")
        angles = [c["rotate_after_ccw"] for c in row["candidates"] if c["page"] == j]
        if len(angles) != 1 or angles[0] not in (0, 90, 180, 270):
            raise ValueError("missing or invalid pair rotation")
        angle = angles[0]
        w, h = before[i - 1]
        aw, ah = after[j - 1]
        if angle in (90, 270):
            aw, ah = ah, aw
        sx, sy = aw / w, ah / h
        difference = max(sx, sy) / min(sx, sy) - 1
        result.append(dict(before=i, after=j, rotate_after_ccw=angle,
                           width_ratio=sx, height_ratio=sy,
                           aspect_ratio_difference=difference,
                           check_page_geometry=difference > tolerance))
    return {"tolerance": tolerance, "pairs": result,
            "warning_count": sum(r["check_page_geometry"] for r in result)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("--tolerance", type=float, default=.05,
                        help="flag a relative page aspect ratio difference above this value")
    args = parser.parse_args()
    try:
        report = json.loads(args.pairs.read_text(encoding="utf-8"))
        print(json.dumps(review(report, page_sizes(args.before), page_sizes(args.after),
                                args.tolerance), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, pdfium.PdfiumError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
