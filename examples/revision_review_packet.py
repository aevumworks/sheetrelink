"""Local pilot: one bounded drawing revision review packet, no automatic approval."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

import pypdfium2 as pdfium

from pair_receipt import REPORTS, digests, verify
from pair_pixel_overlay import review
from overlay_review_report import write_report


def packet(before, after, out, *, ignore_annotations=False, min_score=.65, min_gap=.08):
    if not all(math.isfinite(x) and 0 < x <= 1 for x in (min_score, min_gap)):
        raise ValueError("invalid matching thresholds")
    for path in (before, after):
        with pdfium.PdfDocument(path) as doc:
            if not 1 <= len(doc) <= 32:
                raise ValueError("pilot accepts 1–32 pages per edition")
    out.mkdir(exist_ok=False)
    mapping = out / "mapping"
    args = [sys.executable, str(Path(__file__).with_name("pair_receipt.py")),
            "run", str(before), str(after), str(mapping), "--min-score", str(min_score),
            "--min-gap", str(min_gap)]
    if ignore_annotations:
        args.append("--ignore-pdf-annotations")
    subprocess.run(args, stdout=sys.stderr, check=True)
    report = json.loads((mapping / "pairs.json").read_text(encoding="utf-8"))
    if any(not 1 <= len(report[side]) <= 32 for side in ("before", "after")):
        raise ValueError("input page count changed beyond pilot limit")
    unresolved = {side: [{"page": r["page"], "state": r["state"]} for r in report[side]
                         if r["state"] != "paired"] for side in ("before", "after")}
    overlays, refused, folders = [], [], []
    artifacts = [mapping / name for name in (*REPORTS, "receipt.json")]
    for r in report["before"]:
        if r["state"] != "paired":
            continue
        i = r["page"]
        folder = out / f"overlay-{i:02d}"
        try:
            result = review(before, after, mapping, i, folder)
        except ValueError as error:
            if verify(before, after, mapping):
                raise ValueError("input/report receipt changed; packet not finalized") from error
            refused.append({"before_page": i, "after_page": r["partner"], "reason": str(error)})
            continue
        overlays.append({"before_page": i, "after_page": result["after_page"],
                         "png": f"{folder.name}/overlay.png", "json": f"{folder.name}/overlay.json"})
        folders.append(folder)
        artifacts.extend((folder / "overlay.png", folder / "overlay.json"))
    book = None
    if folders:
        book = "overlay-review.pdf"
        write_report(folders, out / book)
        artifacts.append(out / book)
    if verify(before, after, mapping):
        raise ValueError("input/report receipt changed; packet not finalized")
    expected = sum(r["state"] == "paired" for r in report["before"])
    complete = bool(overlays) and not refused and len(overlays) == expected
    result = {"status": "review_packet_created" if complete else "overlay_packet_incomplete",
              "scope": "local review only; not approval or design-change verification",
              "expected_accepted_pairs": expected, "overlays": overlays, "refused": refused,
              "unresolved": unresolved, "manual_review_required": True,
              "overlay_review_pdf": book,
              "artifact_sha256": digests({p.relative_to(out).as_posix(): p for p in artifacts})}
    (out / "packet.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--ignore-pdf-annotations", action="store_true")
    p.add_argument("--min-score", type=float, default=.65)
    p.add_argument("--min-gap", type=float, default=.08)
    a = p.parse_args()
    try:
        result = packet(a.before, a.after, a.out, ignore_annotations=a.ignore_pdf_annotations,
                        min_score=a.min_score, min_gap=a.min_gap)
        print(json.dumps(result, indent=2))
        return int(result["status"] != "review_packet_created")
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, pdfium.PdfiumError) as e:
        p.exit(2, f"Cannot finalize review packet: {e}\n")


if __name__ == "__main__":
    raise SystemExit(main())
