"""Controlled re-rasterization stress replay of the pinned public LOC scan."""

import argparse
import hashlib
import json
import subprocess
import sys
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

SHA256 = "375a98ecafdb245bd828a1b23285bf153ee731c75de06dda78253d183f72131c"
ORDER = (9, 3, 5, 1, 7, 4, 2, 8, 6)
MODES = (
    ("clean150", 150, 70, False, 0),
    ("cropped72", 72, 35, True, 0),
    ("skewed72", 72, 35, True, 1.5),
)


def write_rescan(doc, path, dpi, quality, crop, skew):
    canvas = Canvas(str(path), pageCompression=1, invariant=1)
    for i, number in enumerate(ORDER):
        page = doc[number - 1]
        bitmap = page.render(scale=dpi / 72)
        try:
            image = bitmap.to_pil().convert("L")
            w, h = image.size
            if crop:
                image = image.crop(
                    (
                        round(0.01 * w),
                        round(0.02 * h),
                        w - round(0.03 * w),
                        h - round(0.01 * h),
                    )
                )
            if skew:
                image = image.rotate(
                    skew, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255
                )
            image = image.rotate((i % 4) * 90, expand=True, fillcolor=255)
            w, h = image.size
            buf = BytesIO()
            image.save(buf, format="JPEG", quality=quality, optimize=False)
            buf.seek(0)
            width, height = w * 72 / dpi, h * 72 / dpi
            canvas.setPageSize((width, height))
            canvas.drawImage(ImageReader(buf), 0, 0, width, height)
            canvas.showPage()
        finally:
            bitmap.close()
            page.close()
    canvas.save()


def summarize(report):
    rows = report["before"]
    if len(rows) != len(ORDER) or {row["page"] for row in rows} != set(ORDER):
        raise ValueError("expected each original page exactly once")
    if any(
        row["state"] not in ("paired", "review", "unpaired", "blank") for row in rows
    ):
        raise ValueError("unrecognized page state")
    correct = wrong = rotation_correct = 0
    unresolved = []
    wrong_pairs = []
    for row in rows:
        page = row["page"]
        expected = ORDER.index(page) + 1
        if row["state"] != "paired":
            unresolved.append(
                {"before": page, "expected_after": expected, "state": row["state"]}
            )
        elif row["partner"] != expected:
            wrong += 1
            wrong_pairs.append(
                {
                    "before": page,
                    "expected_after": expected,
                    "actual_after": row["partner"],
                }
            )
        else:
            correct += 1
            candidate = next(c for c in row["candidates"] if c["page"] == expected)
            rotation_correct += (
                candidate["rotate_after_ccw"] == (-(expected - 1) * 90) % 360
            )
    return {
        "correct_links": correct,
        "wrong_links": wrong,
        "correct_quarter_turns_among_correct_links": rotation_correct,
        "unresolved": unresolved,
        "wrong_pairs": wrong_pairs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    source, out = args.source.resolve(), args.out.resolve()
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
        parser.error("source SHA-256 differs from the pinned LOC snapshot")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error("--out must be a new or empty directory")
    out.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(source))
    try:
        if len(doc) != len(ORDER):
            parser.error("unexpected page count")
        for name, dpi, quality, crop, skew in MODES:
            write_rescan(doc, out / (name + ".pdf"), dpi, quality, crop, skew)
    finally:
        doc.close()
    results = {}
    for name, *_ in MODES:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "sheetrelink",
                "match",
                str(source),
                str(out / (name + ".pdf")),
                "--out",
                str(out / name),
            ],
            check=True,
        )
        results[name] = summarize(
            json.loads((out / name / "pairs.json").read_text(encoding="utf-8"))
        )
    (out / "summary.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
