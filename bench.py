"""Reproduce the synthetic stress set. No network or external fixtures."""

from collections import Counter
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from sheetrelink.demo import write_set
from sheetrelink.documents import read_pdf
from sheetrelink.model import match


def benchmark():
    old = list(range(1001, 1041)) + [None]
    new = old[:36] + [1004, 1011, 2001, 2002, 2003, 2004, None]
    rng = Random(457)
    rng.shuffle(new)
    turns = {i: rng.choice((0, 90, 180, 270)) for i in range(len(new))}
    shifts = {i: (rng.randint(-7, 7), rng.randint(-7, 7)) for i in range(len(new))}
    with TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.pdf", Path(tmp) / "b.pdf"
        write_set(a, old)
        write_set(b, new, revision=True, rotations=turns, offsets=shifts)
        result = match(read_pdf(a)[0], read_pdf(b)[0])

    expected = {i: new.index(seed) for i, seed in enumerate(old)
                if seed is not None and new.count(seed) == 1}
    paired = {r["page"] - 1: r["partner"] - 1 for r in result["before"]
              if r["state"] == "paired"}
    correct = {i: j for i, j in paired.items() if expected.get(i) == j}
    angle_ok = sum((turns[j] + result["before"][i]["candidates"][0]["rotate_after_ccw"])
                   % 360 == 0 for i, j in correct.items())
    print(f"Unique targets: {len(expected)}. Same-index baseline: "
          f"{sum(i == j for i, j in expected.items())} correct.")
    print(f"Correct links: {len(correct)}. Wrong or ambiguous links: {len(paired) - len(correct)}.")
    print(f"Correct angle on correct links: {angle_ok}/{len(correct)}.")
    for key in ("before", "after"):
        print(key, dict(Counter(row["state"] for row in result[key])))
    print("Missed old pages:", [i + 1 for i in expected if i not in correct])
    print("Incorrect old pages:", [i + 1 for i in paired if i not in correct])


if __name__ == "__main__":
    benchmark()
