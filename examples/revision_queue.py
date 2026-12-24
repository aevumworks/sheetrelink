"""Local review queue for explicitly listed revision sheet identifiers."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

from .sheet_id_review import metadata_for


def queue(report, before_labels, after_labels, listed, notice=None):
    if (not isinstance(listed, (list, tuple)) or not listed or
            any(not isinstance(x, str) or not x.strip() or x != x.strip() for x in listed) or
            len(set(listed)) != len(listed)):
        raise ValueError("listed revision IDs must be distinct nonempty exact strings")
    meta = [metadata_for(report[side], labels) for side, labels in
            (("before", before_labels), ("after", after_labels))]
    indexes = [{r["page"]: r for r in report[side]} for side in ("before", "after")]
    if any(r["state"] not in ("paired", "review", "unpaired", "blank")
           for index in indexes for r in index.values()):
        raise ValueError("invalid visual state")

    def rank(row, page):
        return next((i for i, c in enumerate(row.get("candidates", []), 1)
                     if c["page"] == page), None)

    result = []
    for ident in sorted(listed):
        a, b = (sorted(p for p, label in m.items() if label == ident) for m in meta)
        item = {"listed_sheet_id": ident, "before_candidate_pages": a, "after_candidate_pages": b,
                "before_visual_state": None, "after_visual_state": None,
                "before_visual_reason": None, "after_visual_reason": None,
                "before_partner": None, "after_partner": None,
                "target_rank_in_before_visual_candidates": None}
        if len(a) == 1:
            row = indexes[0][a[0]]
            item.update(before_visual_state=row["state"], before_visual_reason=row.get("reason"),
                        before_partner=row.get("partner"))
        if len(b) == 1:
            row = indexes[1][b[0]]
            item.update(after_visual_state=row["state"], after_visual_reason=row.get("reason"),
                        after_partner=row.get("partner"))
        if len(a) != 1 or len(b) != 1:
            kind = "incomplete_or_ambiguous_sheet_id"
        else:
            old, new = indexes[0][a[0]], indexes[1][b[0]]
            item["target_rank_in_before_visual_candidates"] = rank(old, b[0])
            consistent = (old["state"] == new["state"] == "paired"
                          and old.get("partner") == b[0] and new.get("partner") == a[0])
            kind = "consistent_observed_link" if consistent else "visual_exception"
        item["review_status"] = kind
        result.append(item)
    priority = {"visual_exception": 0, "incomplete_or_ambiguous_sheet_id": 1,
                "consistent_observed_link": 2}
    result.sort(key=lambda row: (priority[row["review_status"]], row["listed_sheet_id"]))
    summary = dict(Counter(r["review_status"] for r in result))
    return {
        "kind": "manual_review_queue_not_approval",
        "notice_reference": notice,
        "listed_revision_count": len(listed),
        "counts": summary,
        "rows": result,
    }


def write_csv(result, stream):
    # Protect spreadsheet interpretation of identifier strings; JSON retains
    # the original exact text. Columns contain no drawing contents.
    def cell(value):
        if isinstance(value, list):
            return ";".join(map(str, value))
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value
        return value
    rows = result["rows"]
    keys = ["review_status", "listed_sheet_id"] + [k for k in rows[0]
            if k not in ("review_status", "listed_sheet_id")] + ["notice_reference"]
    writer = csv.DictWriter(stream, fieldnames=keys)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: cell(v) for k, v in (row | {"notice_reference": result["notice_reference"]}).items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("listed", type=Path, help="JSON array of exact IDs from a revision notice")
    parser.add_argument("--notice", help="optional reference to the independently supplied notice")
    parser.add_argument("--csv", action="store_true", help="write reviewer table to stdout")
    args = parser.parse_args()
    try:
        report = json.loads(args.pairs.read_text(encoding="utf-8"))
        labels = json.loads(args.labels.read_text(encoding="utf-8"))
        listed = json.loads(args.listed.read_text(encoding="utf-8"))
        result = queue(report, labels["before"], labels["after"], listed, args.notice)
        if args.csv:
            write_csv(result, sys.stdout)
        else:
            print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
