"""Read-only exact placed-image PPI for a deliberately narrow PDF subset."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import ContentStream, FloatObject, NumberObject


class Unmeasured(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Unmeasured(reason)


def box_values(box):
    return tuple(Fraction(str(x)) for x in box)


def measure(page, reader):
    # Rotate is an integer quarter-turn in the page dictionary. Report PPI
    # along displayed page axes; retain the ordinary default-space coverage
    # test below. Rotation of content matrices remains unsupported.
    raw_rotation = page.get("/Rotate", NumberObject(0)).get_object()
    require(isinstance(raw_rotation, NumberObject) and raw_rotation % 90 == 0,
            "Rotate must be an integer multiple of 90")
    rotation = raw_rotation % 360
    # PDF UserUnit scales both physical axes, not the declared page box.
    raw_unit = page.get("/UserUnit", NumberObject(1)).get_object()
    require(isinstance(raw_unit, (NumberObject, FloatObject)),
            "UserUnit must be a PDF number")
    try:
        unit = Fraction(str(raw_unit))
    except (ValueError, OverflowError) as exc:
        raise Unmeasured("invalid UserUnit") from exc
    require(unit > 0, "UserUnit must be positive")
    media = box_values(page.mediabox)
    crop = box_values(page.cropbox)
    require(media[0] <= crop[0] < crop[2] <= media[2]
            and media[1] <= crop[1] < crop[3] <= media[3],
            "non-positive crop or crop outside media box")
    require(not page.get("/Annots"), "annotations not inspected")
    contents = page.get_contents()
    require(contents is not None, "no page content")
    stack, images = [], []
    # Positive axis-aligned CTM only, in default user-space units.
    sx, sy, tx, ty = map(Fraction, (1, 1, 0, 0))
    for values, op in ContentStream(contents, reader).operations:
        if op == b"q":
            stack.append((sx, sy, tx, ty))
        elif op == b"Q":
            require(bool(stack), "unbalanced graphics state")
            sx, sy, tx, ty = stack.pop()
        elif op == b"cm":
            require(len(values) == 6, "invalid matrix")
            a, b, c, d, e, f = map(lambda x: Fraction(str(x)), values)
            require(b == c == 0 and a > 0 and d > 0,
                    "non-axis-aligned or non-positive matrix")
            tx, ty = tx + sx * e, ty + sy * f
            sx, sy = sx * a, sy * d
        elif op == b"Do":
            require(len(values) == 1 and not images, "multiple image placements")
            obj = page["/Resources"]["/XObject"][values[0]].get_object()
            require(obj.get("/Subtype") == "/Image"
                    and not obj.get("/ImageMask")
                    and "/SMask" not in obj and "/Mask" not in obj,
                    "form, mask or non-image XObject")
            # A crop changes the visible area, not the scale of the raster.
            # Limit this subset to an image exactly filling media or crop.
            require((tx, ty, tx + sx, ty + sy) in (media, crop),
                    "image does not exactly cover the media or visible crop box")
            w, h = (Fraction(str(obj[k])) for k in ("/Width", "/Height"))
            require(w > 0 and h > 0 and w.denominator == h.denominator == 1,
                    "invalid image dimensions")
            images.append((72 * w / (sx * unit), 72 * h / (sy * unit)))
        elif op in (b"BT", b"ET", b"Tf", b"TL"):
            # No text-showing operators are accepted.
            continue
        else:
            raise Unmeasured("unsupported page operator: " + op.decode("ascii", "replace"))
    require(not stack and len(images) == 1, "missing image or unbalanced state")
    x, y = images[0]
    return (y, x) if rotation in (90, 270) else (x, y)


def audit(path, threshold):
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted or len(reader.pages) == 0:
        raise ValueError("encrypted or empty PDF")
    results = []
    for i, page in enumerate(reader.pages, 1):
        try:
            x, y = measure(page, reader)
            status = "at_or_above" if min(x, y) >= threshold else "below"
            results.append(dict(page=i, status=status, x_ppi=str(x), y_ppi=str(y)))
        except Unmeasured as exc:
            results.append(dict(page=i, status="unmeasured", reason=str(exc)))
    return dict(threshold_ppi=str(threshold), pages=results)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--threshold", type=Fraction, default=Fraction(200))
    args = p.parse_args()
    try:
        result = audit(args.pdf, args.threshold)
    except (OSError, ValueError, KeyError, TypeError, PdfReadError) as exc:
        p.exit(2, f"Cannot measure PDF: {exc}\n")
    print(json.dumps(result, indent=2))
    return int(any(page["status"] != "at_or_above" for page in result["pages"]))


if __name__ == "__main__":
    raise SystemExit(main())
