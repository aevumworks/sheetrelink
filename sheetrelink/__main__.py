"""Run with python -m sheetrelink or the installed sheetrelink command."""

import argparse
from pathlib import Path

from pypdfium2 import PdfiumError

from .demo import example
from .documents import read_pdf
from .model import match
from .report import write_results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Pair reordered PDF drawing sheets locally.")
    subs = parser.add_subparsers(dest="command", required=True)
    demo = subs.add_parser("demo", help="generate and match two fictional drawing sets")
    compare = subs.add_parser("match", help="match two PDFs using the before set for training")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    for cmd in (demo, compare):
        cmd.add_argument("--ignore-pdf-annotations", action="store_true",
                         help="exclude PDF annotations from matching and thumbnails")
        cmd.add_argument("--out", type=Path, required=True, help="new or empty directory")
        cmd.add_argument("--min-score", type=float, default=.65, help="pair threshold (default 0.65)")
        cmd.add_argument("--min-gap", type=float, default=.08, help="two-way margin (default 0.08)")
    args = parser.parse_args(argv)
    if not (0 < args.min_score <= 1 and 0 < args.min_gap <= 1):
        parser.error("both thresholds must be greater than 0 and at most 1")
    folder = args.out
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if any(folder.iterdir()):
            parser.error(f"{folder} is not empty. Choose a new --out folder.")
        if args.command == "demo":
            before, after = example(folder)
        else:
            before, after = args.before, args.after
        old, old_views = read_pdf(before, draw_annots=not args.ignore_pdf_annotations)
        new, new_views = read_pdf(after, draw_annots=not args.ignore_pdf_annotations)
        result = match(old, new, args.min_score, args.min_gap)
        if args.ignore_pdf_annotations:
            result["render_options"] = {"draw_annots": False}
        write_results(result, old_views, new_views, folder)
    except (OSError, PdfiumError) as e:
        parser.error(str(e))
    for key in ("before", "after"):
        states = [r["state"] for r in result[key]]
        counts = [f"{s}={states.count(s)}" for s in ("paired", "review", "unpaired", "blank")]
        print(f"{key:6}  " + "  ".join(counts))
    print(f"Inspect {folder / 'review.pdf'} before using the mapping.")


if __name__ == "__main__":
    main()
