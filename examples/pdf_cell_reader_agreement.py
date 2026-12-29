"""Read-only exact cell agreement: two PDF engines versus an approved literal grid."""
import argparse
import json
from pathlib import Path

from examples.pdf_cell_grid_export import extract, plan_grid, read
from examples.pdf_table_export_receipt import load, sha, MAX_PDF, MAX_JSON

def compare(expected, primary, secondary):
    if any([len(r) for r in rows] != [len(r) for r in expected]
           for rows in (primary, secondary)):
        raise ValueError("reader grid shape")
    counts = dict.fromkeys(("both_match", "primary_only", "secondary_only",
                            "agree_wrong", "both_differ"), 0)
    differences = []
    for i, (a, b, c) in enumerate(zip(expected, primary, secondary)):
        for j, (x, y, z) in enumerate(zip(a, b, c)):
            status = ("both_match" if x == y == z else
                      "primary_only" if x == y else "secondary_only" if x == z else
                      "agree_wrong" if y == z else "both_differ")
            counts[status] += 1
            if status != "both_match":
                differences.append({"row": i + 1, "column": j + 1, "status": status})
    return {"matched": not differences, "counts": counts, "different_cells": differences}

def verify(pdf, plan, pin):
    p, approved = plan_grid(pdf, plan, pin)
    primary, _ = extract(pdf, plan, pin)
    import pypdfium2
    from pypdfium2 import PdfiumError
    try:
        with pypdfium2.PdfDocument(pdf) as doc:
            if not 1 <= p["page"] <= len(doc) <= 512:
                raise ValueError("secondary page unavailable")
            page = doc[p["page"] - 1]
            try:
                width, height = page.get_size()
                target = (0, 0, width, height)
                if page.get_rotation() != 0 or any(
                    any(abs(x-y) > .001 for x,y in zip(box, target))
                    for box in (page.get_mediabox(), page.get_cropbox(), page.get_bbox())
                ):
                    raise ValueError("secondary page geometry")
                textpage = page.get_textpage()
                try:
                    secondary = []
                    for row in p["boxes"]:
                        line = []
                        for l,t,r,b in row:
                            if r > width or b > height: raise ValueError("secondary box outside page")
                            value = textpage.get_text_bounded(l, height-b, r, height-t, errors="strict")
                            line.append(value.strip(" \t\r\n") if p["trim"] == "ascii_edges" else value)
                        secondary.append(line)
                finally: textpage.close()
            finally: page.close()
    except PdfiumError as exc:
        raise ValueError("secondary reader unavailable") from exc
    report = compare(load(approved)["rows"], load(primary)["rows"], secondary)
    report.update({"pdf_sha256":sha(pdf),"grid_plan_sha256":pin,"publication_authorized":False})
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--require-plan-sha256", required=True)
    a=parser.parse_args()
    try:
        report=verify(read(a.pdf,MAX_PDF),read(a.plan,MAX_JSON),a.require_plan_sha256)
    except (ValueError,OSError,RuntimeError,TypeError,ImportError,UnicodeError,RecursionError,OverflowError):
        parser.exit(2,"independent cell evidence unavailable\n")
    print(json.dumps(report,sort_keys=True))
    return int(not report["matched"])

if __name__=="__main__":raise SystemExit(main())
