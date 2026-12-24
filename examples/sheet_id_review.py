"""Prioritize manual review using independently obtained candidate sheet numbers."""

import argparse
from collections import Counter
import json
from pathlib import Path

from .title_review import suggest


def metadata_for(rows, labels):
    if (not isinstance(labels, list) or
            sorted(r["page"] for r in rows) != list(range(1, len(rows)+1))
            or any(type(r["page"]) is not int for r in rows)
            or len(labels) != len(rows)):
        raise ValueError("need a one-to-one label list in one-based page order")
    result = {}
    for page, label in enumerate(labels, 1):
        if label is None:
            continue
        if not isinstance(label, str) or not label.strip() or label != label.strip():
            raise ValueError("sheet labels must be nonempty exact strings or null")
        result[page] = label
    return result


def review(report, old_labels, new_labels):
    old = metadata_for(report["before"], old_labels)
    new = metadata_for(report["after"], new_labels)
    result = suggest(report, old, new)
    index = {r["page"]: r for r in report["before"]}
    for row in result["suggestions"]:
        # A single observed match under incomplete metadata is NOT a
        # globally unique identifier. It is a lead to inspect manually.
        lead = (len(row["candidate_pages"]) == 1
                and not row["conflicting_pages"]
                and row["metadata_status"] in ("unique_review_candidate", "incomplete_metadata"))
        row["single_observed_review_lead"] = lead
        row["visual_candidate_rank"] = None
        if lead:
            page, = row["candidate_pages"]
            candidates = index[row["before_page"]].get("candidates", [])
            row["visual_candidate_rank"] = next(
                (i for i, c in enumerate(candidates, 1) if c["page"] == page), None)
    leads = [r for r in result["suggestions"] if r["single_observed_review_lead"]]
    ranks = Counter(r["visual_candidate_rank"] for r in leads)
    result["summary"] = {
        "review_rows": len(result["suggestions"]),
        "single_observed_review_leads": len(leads),
        "without_single_observed_review_lead": len(result["suggestions"])-len(leads),
        "first_visual_candidate": ranks[1],
        "second_visual_candidate": ranks[2],
        "not_in_listed_visual_candidates": ranks[None],
        "other_listed_visual_rank": sum(v for k,v in ranks.items() if k not in (None,1,2)),
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("labels", type=Path,
                        help="JSON object with before/after label lists, null for unknown")
    args = parser.parse_args()
    try:
        report = json.loads(args.pairs.read_text(encoding="utf-8"))
        labels = json.loads(args.labels.read_text(encoding="utf-8"))
        print(json.dumps(review(report, labels["before"], labels["after"]), indent=2))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
