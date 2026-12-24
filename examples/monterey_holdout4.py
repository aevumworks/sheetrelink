"""Frozen-method Addendum 2 to Addendum 4 public drawing-set holdout."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from examples.monterey_revision_replay import (PINS, SHEET, require_pin,
                                                summarize, title_candidates)
from examples.revision_queue import queue
from sheetrelink.documents import read_pdf
from sheetrelink.model import match

HOLDOUT_PINS = (
    PINS[1],
    "7655ba365f4fa1a5795b706f933edb02f06198e456a0b3f45b7f8625a970b5fc",
    "9981ee89afba761d955b707105edd2de228a0d645815ac64a1056e35862518f4",
)
SHIFT = 17


def notice4(path):
    raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    sections = re.split(r"III\.\s+CHANGES TO DRAWINGS:", raw)
    if len(sections) != 2:
        raise ValueError("expected one drawing changes section in the pinned notice")
    section = sections[1].split("ATTACHMENTS TO ADDENDUM NO.4", 1)[0]
    rows = re.findall(r"Revised sheets:\s*([^\n]+)", section)
    listed = set(re.findall(SHEET, "\n".join(rows)))
    if len(rows) != 3 or len(listed) != 6:
        raise ValueError("expected three groups and six listed sheet IDs in Addendum 4")
    return listed


def permutation_summary(original, shifted, before_ids, after_ids, listed, order):
    if sorted(order) != list(range(len(after_ids))):
        raise ValueError("order must be a bijection of revised-page indices")
    labels = [after_ids[i] for i in order]
    result = summarize(shifted, before_ids, labels, listed)
    cb, ca = Counter(before_ids), Counter(labels)
    unique = {ident for ident, n in cb.items() if ident is not None and n == ca[ident] == 1}
    same = sum(a == b and a in unique for a,b in zip(before_ids, labels))
    different = sum(a != b and a in unique and b in unique for a,b in zip(before_ids, labels))
    common = [i for i,(a,b) in enumerate(zip(before_ids, labels)) if a in unique and b in unique]
    outcomes = Counter()
    for i in common:
        row = shifted["before"][i]
        if row["state"] != "paired":
            outcomes["not_accepted"] += 1
        else:
            actual = labels[row["partner"]-1]
            if actual not in unique:
                outcomes["accepted_unjudged"] += 1
            else:
                outcomes["same_id" if actual == before_ids[i] else "contradictory_id"] += 1
    result.update(
        common_comparable_positions_visual=dict(outcomes),
        ordinal_baseline_same_id_on_comparable_positions=same,
        ordinal_baseline_mismatched_id_on_comparable_positions=different,
        ordinal_baseline_unjudged_positions=len(before_ids)-same-different,
        accepted_physical_links_unchanged=sum(
            row["state"] == "paired" and original["before"][i]["state"] == "paired"
            and order[row["partner"]-1]+1 == original["before"][i]["partner"]
            for i,row in enumerate(shifted["before"])),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("addendum2_drawings", type=Path)
    parser.add_argument("addendum4_drawings", type=Path)
    parser.add_argument("addendum4_notice", type=Path)
    args = parser.parse_args()
    for path, digest in zip((args.addendum2_drawings,args.addendum4_drawings,args.addendum4_notice), HOLDOUT_PINS):
        require_pin(path, digest)
    listed = notice4(args.addendum4_notice)
    before = title_candidates(args.addendum2_drawings)
    after = title_candidates(args.addendum4_drawings)
    a,_ = read_pdf(args.addendum2_drawings)
    b,_ = read_pdf(args.addendum4_drawings)
    natural = match(a,b)
    result = summarize(natural,before,after,listed)
    result["notice_queue_counts"] = queue(natural,before,after,sorted(listed),"Addendum 4")["counts"]
    order = list(range(SHIFT,len(b)))+list(range(SHIFT))
    shifted = match(a,[b[i] for i in order])
    print(json.dumps({"natural_holdout": result, "controlled_permutation":
                      permutation_summary(natural,shifted,before,after,listed,order)},
                     indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
