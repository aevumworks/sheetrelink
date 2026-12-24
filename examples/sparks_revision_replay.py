"""Pinned independent-publisher drawing pairing replay; no bundled PDFs."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sys

import pypdfium2 as pdfium

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sheetrelink.documents import read_pdf
from sheetrelink.model import match

DIGESTS = (
    "c7089d679660fd9f78947788d082841146601d933b324b818948488d0d3bf2c5",
    "dbdbd9d892a9aa5193a30650dde456940de2e4fb96087dd3d074f9b1e8b85915",
)
ORDER = (12, 7, 14, 2, 16, 1, 10, 4, 17, 9, 5, 13, 8, 15, 3, 11, 6)
LABEL = re.compile(r"(?:L[1-6]|[NGSDW]-[12]|E[1-4])")


def labels(path):
    candidates = {}
    with pdfium.PdfDocument(path) as doc:
        if len(doc) != len(ORDER):
            raise ValueError("unexpected page count")
        for i in range(len(doc)):
            with closing(doc[i]) as page, closing(page.get_textpage()) as text:
                tokens = {x.strip() for x in text.get_text_range().splitlines()
                          if LABEL.fullmatch(x.strip())}
                if len(tokens) == 1:
                    candidates[i + 1] = tokens.pop()
    counts = Counter(candidates.values())
    return {page: label for page, label in candidates.items() if counts[label] == 1}


def summarize(report, order, expected):
    rows = report["before"]
    paired = [r for r in rows if r["state"] == "paired"]
    verified = [r for r in paired if r["page"] in expected]
    wrong = [(r["page"], order[r["partner"] - 1]) for r in verified
             if expected[r["page"]] != order[r["partner"] - 1]]
    return {"counts": dict(Counter(r["state"] for r in rows)),
            "verified_correct": len(verified) - len(wrong), "verified_wrong": wrong,
            "verified_unresolved": len(expected) - len(verified),
            "accepted_without_label": len(paired) - len(verified),
            "ordinal_agreement": sum(r["page"] == order[r["partner"] - 1] for r in paired),
            "accepted_links": [(r["page"], order[r["partner"] - 1]) for r in paired]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    args = p.parse_args()
    for path, digest in zip((args.before, args.after), DIGESTS):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            p.error("input differs from pinned public snapshot")
    before_ids, after_ids = labels(args.before), labels(args.after)
    reverse = {label: page for page, label in after_ids.items()}
    expected = {page: reverse[label] for page, label in before_ids.items() if label in reverse}
    old, _ = read_pdf(args.before)
    new, _ = read_pdf(args.after)
    natural = summarize(match(old, new), tuple(range(1, 18)), expected)
    permuted = summarize(match(old, [new[i - 1] for i in ORDER]), ORDER, expected)
    print(json.dumps({"comparable_ids": len(expected),
                      "natural": natural, "permuted": permuted,
                      "same_accepted_physical_links": natural["accepted_links"] == permuted["accepted_links"]},
                     indent=2))


if __name__ == "__main__":
    main()
