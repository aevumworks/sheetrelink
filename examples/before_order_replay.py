"""Measure the existing matcher's sensitivity to reordering its training pages.

Only synthetic plans from SheetRelink's own generator are used. The revised
ink maps stay fixed. This does not estimate field accuracy or select a model.
"""

import json
from collections import Counter
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from sheetrelink.demo import write_set
from sheetrelink.documents import read_pdf
from sheetrelink.model import match


def replay(size):
    old = list(range(1001, 1001 + size)) + [None]
    kept = size * 9 // 10
    duplicate = [1004, 1011] + ([1051, 1061] if size == 80 else [])
    new = old[:kept] + duplicate + [2001, 2002, 2003, 2004, None]
    rng = Random(457)
    rng.shuffle(new)
    turns = {i: rng.choice((0, 90, 180, 270)) for i in range(len(new))}
    shifts = {i: (rng.randint(-7, 7), rng.randint(-7, 7)) for i in range(len(new))}
    with TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.pdf", Path(tmp) / "b.pdf"
        write_set(a, old)
        write_set(b, new, revision=True, rotations=turns, offsets=shifts)
        left, right = read_pdf(a)[0], read_pdf(b)[0]

    orders = [list(range(len(left))), list(reversed(range(len(left))))]
    for seed in range(6):
        order = list(range(len(left)))
        Random(seed).shuffle(order)
        orders.append(order)

    baseline = None
    results = []
    for i, order in enumerate(orders):
        report = match([left[k] for k in order], right)
        records = {
            old[order[row["page"] - 1]]: (
                row["state"], row.get("partner"),
                row["candidates"][0]["rotate_after_ccw"]
                if row["state"] == "paired" else None,
            )
            for row in report["before"]
        }
        pairs = {key: val for key, val in records.items() if val[0] == "paired"}
        unique_correct = sum(new.count(key) == 1 and new[val[1] - 1] == key
                             for key, val in pairs.items())
        if baseline is None:
            baseline = records
        results.append({
            "order": i,
            "unique_correct": unique_correct,
            "other_accepted": [{"source_seed": key, "after_page": val[1],
                                "after_seed": new[val[1] - 1],
                                "after_source_count": new.count(key)}
                               for key, val in pairs.items()
                               if not (new.count(key) == 1 and new[val[1] - 1] == key)],
            "states": dict(Counter(val[0] for val in records.values())),
            "changed_physical_decisions": [
                {"source_seed": key, "baseline": baseline[key], "current": records[key]}
                for key in old if records[key] != baseline[key]
            ],
        })
    return {"nonblank_before": size, "unique_expected": kept - len(duplicate),
            "orders": results}


if __name__ == "__main__":
    print(json.dumps([replay(40), replay(80)], indent=2, sort_keys=True))
