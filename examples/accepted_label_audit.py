"""Check accepted visual sheet links against independently supplied exact labels.

Reports evidence and review flags, never confirms, edits or reassigns a link.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from .sheet_id_review import metadata_for


def audit(report, old_labels, new_labels):
    labels = [metadata_for(report[side], values) for side, values in
              (("before", old_labels), ("after", new_labels))]
    rows = [{r["page"]: r for r in report[side]} for side in ("before", "after")]
    if any(r["state"] not in ("paired", "review", "unpaired", "blank")
           for index in rows for r in index.values()):
        raise ValueError("invalid visual state")
    # A paired row must have a reciprocal partner even when traversing
    # after -> before, so a broken report cannot silently omit a link.
    for i, index in enumerate(rows):
        for p, row in index.items():
            if row["state"] == "paired":
                partner = row.get("partner")
                if type(partner) is not int or partner not in rows[1-i]:
                    raise ValueError("invalid visual partner")
                reverse = rows[1-i][partner]
                if reverse["state"] != "paired" or reverse.get("partner") != p:
                    raise ValueError("nonreciprocal visual link")
    counts = [Counter(m.values()) for m in labels]
    missing = {side: sorted(p for p, row in rows[i].items()
                            if row["state"] != "blank" and p not in labels[i])
               for i, side in enumerate(("before", "after"))}
    results = []
    for p, row in sorted(rows[0].items()):
        if row["state"] != "paired":
            continue
        q = row["partner"]
        old, new = labels[0].get(p), labels[1].get(q)
        old_count = counts[0][old] if old is not None else None
        new_count = counts[1][new] if new is not None else None
        flags = []
        if old is None or new is None:
            flags.append("missing_partner_label")
        if old is not None and new is not None and old != new:
            flags.append("different_observed_labels")
        if old_count is not None and old_count > 1:
            flags.append("repeated_before_label")
        if new_count is not None and new_count > 1:
            flags.append("repeated_after_label")
        if missing["before"] or missing["after"]:
            flags.append("incomplete_nonblank_metadata")
        results.append({"before": p, "after": q,
                        "before_label_count": old_count, "after_label_count": new_count,
                        "flags": flags})
    return {
        "kind": "accepted_pair_label_evidence_not_approval",
        "unlabeled_nonblank_pages": missing,
        "accepted_pairs": len(results),
        "pairs_with_review_flags": sum(bool(r["flags"]) for r in results),
        "flag_counts": dict(Counter(f for r in results for f in r["flags"])),
        "pairs": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("labels", type=Path, help="JSON object with before/after label lists")
    args = parser.parse_args()
    try:
        report = json.loads(args.pairs.read_text(encoding="utf-8"))
        labels = json.loads(args.labels.read_text(encoding="utf-8"))
        print(json.dumps(audit(report, labels["before"], labels["after"]), indent=2))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
