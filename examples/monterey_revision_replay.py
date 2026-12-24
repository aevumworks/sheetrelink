"""Offline replay of two pinned public 111-page drawing sets.

Only aggregate page-identity evidence is printed; source PDF files are not bundled.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pypdfium2 as pdfium

from sheetrelink.documents import read_pdf
from sheetrelink.model import match

PINS = (
    "aa5f4077a9c49e9aca0069f8e5be1a8841baadf9a0935d9f9c91eadf177c8375",
    "f26151030b8cd848fa83a59cb4d99c834d9d9dc6000c1ffd340c816dbb215fde",
    "b7aed4887b9899356bfa9d2b6fcfce15dcaba28f8ab6a96a419d233f69906c75",
)
SHEET = r"\b[A-Z]{1,3}[.-]?\d{1,3}(?:\.\d{1,2})?\b"


def require_pin(path, expected):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    if h.hexdigest() != expected:
        raise ValueError("file bytes do not match the pinned public snapshot")


def title_candidates(path):
    """Publisher-specific title-region extraction; ambiguous cases stay unknown."""
    labels = []
    with pdfium.PdfDocument(path) as doc:
        for page in doc:
            try:
                text = page.get_textpage()
                try:
                    l, b, r, top = page.get_bbox()
                    boxes = {
                        0: (r-300,b,r,b+300), 270: (l,b,l+300,b+300),
                        90: (r-300,top-300,r,top), 180: (l,top-300,l+300,top),
                    }
                    tokens = set(re.findall(SHEET, text.get_text_bounded(*boxes[page.get_rotation()])))
                    labels.append(next(iter(tokens)) if len(tokens) == 1 else None)
                finally:
                    text.close()
            finally:
                page.close()
    return labels


def revision_labels(path):
    raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    chunks = re.findall(r"Revised sheets:\s*([A-Z0-9.,\-\s]+?)(?=\n\s*\n|\n\s*[a-z]\.|\n\s*\d+\.)", raw)
    labels = set(re.findall(SHEET, "\n".join(chunks)))
    if len(chunks) != 8 or len(labels) != 57:
        raise ValueError("expected eight revision groups and 57 unique labels")
    return labels


def summarize(result, before, after, listed):
    if len(before) != len(result["before"]) or len(after) != len(result["after"]):
        raise ValueError("label count differs from matcher results")
    count_before, count_after = Counter(before), Counter(after)
    unique_shared = {x for x in count_before if x is not None and count_before[x] == count_after[x] == 1}
    paired = [row for row in result["before"] if row["state"] == "paired"]
    known = [row for row in paired if before[row["page"]-1] in unique_shared
             and after[row["partner"]-1] in unique_shared]

    def group(ids):
        rows = [r for r in result["before"] if before[r["page"]-1] in ids]
        return {"candidate_sheet_ids": len(ids),
                "states": dict(Counter(r["state"] for r in rows)),
                "paired_same_candidate_id": sum(r["state"] == "paired"
                    and before[r["page"]-1] == after[r["partner"]-1] for r in rows)}

    return {
        "pages": {"before": len(before), "after": len(after)},
        "before_states": dict(Counter(r["state"] for r in result["before"])),
        "title_candidates": {"before_nonempty": sum(x is not None for x in before),
                             "after_nonempty": sum(x is not None for x in after),
                             "unique_ids_in_both": len(unique_shared)},
        "accepted_same_ordinal": sum(r["page"] == r["partner"] for r in paired),
        "accepted_with_unique_candidate_ids_both_ends": len(known),
        "accepted_same_candidate_id": sum(before[r["page"]-1] == after[r["partner"]-1] for r in known),
        "accepted_not_independently_labeled": len(paired)-len(known),
        "listed_revision_ids": len(listed),
        "listed_and_uniquely_labeled": group(listed & unique_shared),
        "not_listed_and_uniquely_labeled": group(unique_shared-listed),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("revised", type=Path)
    parser.add_argument("addendum", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--review", action="store_true", help="report aggregate manual sheet-ID review leads")
    mode.add_argument("--revision-queue", choices=("json", "csv"),
                      help="write the notice-specific review queue, including sheet IDs and PDF page ordinals")
    args = parser.parse_args()
    for path, expected in zip((args.original,args.revised,args.addendum), PINS):
        require_pin(path, expected)
    listed = revision_labels(args.addendum)
    before, after = title_candidates(args.original), title_candidates(args.revised)
    old, _ = read_pdf(args.original)
    new, _ = read_pdf(args.revised)
    result = match(old, new)
    if args.revision_queue:
        from .revision_queue import queue, write_csv
        table = queue(result, before, after, sorted(listed), "Monterey County solicitation 10978, Addendum 2")
        if args.revision_queue == "csv":
            write_csv(table, sys.stdout)
        else:
            print(json.dumps(table, indent=2))
        return
    summary = summarize(result, before, after, listed)
    if args.review:
        from .sheet_id_review import review
        leads = review(result, before, after)
        summary["manual_review"] = {
            **leads["summary"],
            "leads_with_incomplete_metadata": sum(
                r["single_observed_review_lead"] and r["metadata_status"] == "incomplete_metadata"
                for r in leads["suggestions"]),
        }
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
