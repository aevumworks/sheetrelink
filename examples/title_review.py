"""Suggest manual review candidates from explicit page-title-and-unit metadata.

This is intentionally independent of the visual matcher; it never changes a
visual decision or declares two pages interchangeable.
"""
import argparse
import csv
import json
from pathlib import Path


def load_metadata(path, pages):
    result = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["page", "title", "units"]:
            raise ValueError("expected CSV header page,title,units")
        for line, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"malformed metadata row {line}")
            try:
                page = int(row["page"])
            except ValueError:
                raise ValueError(f"invalid page at row {line}") from None
            if page not in pages or page in result:
                raise ValueError(f"unknown or duplicate page at row {line}: {page}")
            title = " ".join(row["title"].split())
            units = " ".join(row["units"].split())
            if not title or not units:
                raise ValueError(f"missing title or units at row {line}")
            result[page] = (title, units)
    return result


def suggest(report, before, after):
    # Reject duplicate page records and unsupported visual decisions.
    indexes = {}
    for direction in ("before", "after"):
        rows = report[direction]
        index = {row["page"]: row for row in rows}
        if len(index) != len(rows) or any(
            row["state"] not in ("paired", "review", "unpaired", "blank")
            for row in rows
        ):
            raise ValueError("invalid visual report")
        indexes[direction] = index

    if not before.keys() <= indexes["before"].keys() or not after.keys() <= indexes["after"].keys():
        raise ValueError("unknown metadata page")
    missing = {direction: sorted(p for p, row in indexes[direction].items()
                                 if row["state"] != "blank" and p not in metadata)
               for direction, metadata in (("before", before), ("after", after))}
    groups = {}
    for page, label in sorted(after.items()):
        groups.setdefault(label, []).append(page)
    result = []
    for p, row in sorted(indexes["before"].items()):
        if row["state"] in ("paired", "blank"):
            continue
        label = before.get(p)
        matches = groups.get(label, []) if label is not None else []
        conflicts = [j for j in matches if indexes["after"][j]["state"] in ("paired", "blank")]
        if label is None:
            status = "missing_metadata"
        elif not matches:
            status = "incomplete_metadata" if missing["after"] else "no_metadata_match"
        elif conflicts:
            status = "conflicting_visual_state"
        elif len(matches) > 1:
            status = "ambiguous"
        elif any(other != p and other_label == label for other, other_label in before.items()):
            status = "ambiguous"
        elif missing["before"] or missing["after"]:
            status = "incomplete_metadata"
        else:
            status = "unique_review_candidate"
        result.append({"before_page": p, "visual_state": row["state"],
                       "candidate_pages": matches, "conflicting_pages": conflicts,
                       "metadata_status": status})
    return {"kind": "manual_review_only", "unlabeled_nonblank_pages": missing,
            "suggestions": result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("before_csv", type=Path)
    parser.add_argument("after_csv", type=Path)
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.pairs.read_text(encoding="utf-8"))
        before = load_metadata(args.before_csv, {r["page"] for r in report["before"]})
        after = load_metadata(args.after_csv, {r["page"] for r in report["after"]})
        print(json.dumps(suggest(report, before, after), indent=2, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
