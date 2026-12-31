"""Compare a trusted PDF's extracted crop grid and edge bounds to an approved plan."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re

from examples.pdf_crop_grid_receipt import review

MAX_PDF = 32 * 1024 * 1024
MAX_PLAN = 1024 * 1024
MAX_CELLS = 10000


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k] = v
    return result


def load_plan(raw, pin):
    if not 0 < len(raw) <= MAX_PLAN or sha(raw) != pin:
        raise ValueError("approved plan digest or size")
    plan = json.loads(raw, object_pairs_hook=unique)
    if type(plan) is not dict or set(plan) != {"pdf_sha256", "page", "crop", "rows"}:
        raise ValueError("expected explicit source, page, crop, rows")
    if type(plan["pdf_sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", plan["pdf_sha256"]):
        raise ValueError("invalid PDF digest")
    if type(plan["page"]) is not int or plan["page"] < 1:
        raise ValueError("page must be a positive one-based number")
    crop, rows = plan["crop"], plan["rows"]
    if type(crop) is not list or len(crop) != 4 or any(type(x) not in (int, float) or not math.isfinite(x) for x in crop):
        raise ValueError("invalid crop")
    if not (crop[0] < crop[2] and crop[1] < crop[3]):
        raise ValueError("empty crop")
    if type(rows) is not list or not rows or type(rows[0]) is not list or not rows[0]:
        raise ValueError("empty rows")
    w = len(rows[0])
    if w * len(rows) > MAX_CELLS or any(type(row) is not list or len(row) != w or any(type(s) is not str for s in row) for row in rows):
        raise ValueError("bounded literal rectangular grid required")
    return plan


def check(pdf, approved, pin):
    import pdfplumber
    from pdfminer.pdfexceptions import PDFException

    plan = load_plan(approved, pin)
    if not 0 < len(pdf) <= MAX_PDF or not pdf.startswith(b"%PDF-") or sha(pdf) != plan["pdf_sha256"]:
        raise ValueError("approved PDF source mismatch or size")
    try:
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            if plan["page"] > len(doc.pages):
                raise ValueError("page missing")
            page = doc.pages[plan["page"] - 1].crop(tuple(plan["crop"]))
            tables = page.extract_tables()
            edges = [(e["x0"], e["top"], e["x1"], e["bottom"]) for e in page.edges]
    except PDFException as exc:
        raise ValueError("PDF reader could not produce evidence") from exc
    result = review(plan["rows"], tables, plan["crop"], edges)
    return {**result, "pdf_sha256": plan["pdf_sha256"], "plan_sha256": pin,
            "page": plan["page"], "crop": plan["crop"],
            "expected_shape": [len(plan["rows"]), len(plan["rows"][0])],
            "observed_shapes": [[len(t), [len(row) for row in t]] for t in tables],
            "pdfplumber": pdfplumber.__version__}


def bounded_read(path, limit):
    with path.open("rb") as f:
        return f.read(limit + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("approved", type=Path)
    parser.add_argument("--require-approved-sha256", required=True)
    args = parser.parse_args()
    try:
        result = check(bounded_read(args.pdf, MAX_PDF), bounded_read(args.approved, MAX_PLAN), args.require_approved_sha256)
    except (OSError, ValueError, TypeError, OverflowError, ImportError, RuntimeError, RecursionError):
        parser.exit(2, "crop grid evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["accepted"])


if __name__ == "__main__":
    raise SystemExit(main())
