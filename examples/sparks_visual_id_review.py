"""Compare pinned, manually read title-block IDs to the matcher output.

The labels were transcribed from both original PDF title-block crops after
the original replay, without changing the matcher or its thresholds.
This is an unblinded manual review, distinct from automated text extraction.
"""
import argparse
import hashlib
import json
from pathlib import Path

from sparks_revision_replay import DIGESTS, ORDER, summarize, read_pdf, match

# Page 1 is an unnumbered cover. The 16 visible numbered sheets on both
# editions were separately read; do not count the cover as a numbered ID.
BEFORE_IDS = (None, "L1", "L2", "L3", "L4", "L5", "L6", "N-1", "G-1",
              "S-1", "D-1", "W-1", "W-2", "E1", "E2", "E3", "E4")
AFTER_IDS = (None, "L1", "L2", "L3", "L4", "L5", "L6", "N-1", "G-1",
             "S-1", "D-1", "W-1", "W-2", "E1", "E2", "E3", "E4")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    a = p.parse_args()
    for file, digest in zip((a.before, a.after), DIGESTS):
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            p.error("expected the pinned public PDF snapshot")
    reverse = {label: i for i, label in enumerate(AFTER_IDS, 1) if label is not None}
    expected = {i: reverse[label] for i, label in enumerate(BEFORE_IDS, 1) if label is not None}
    old, _ = read_pdf(a.before)
    new, _ = read_pdf(a.after)
    natural = summarize(match(old, new), tuple(range(1, 18)), expected)
    permuted = summarize(match(old, [new[i - 1] for i in ORDER]), ORDER, expected)
    print(json.dumps({"manual_numbered_ids": len(expected),
                      "natural": natural, "permuted": permuted}, indent=2))


if __name__ == "__main__":
    main()
