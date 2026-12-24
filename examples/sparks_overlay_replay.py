"""Pinned public drawing overlay review. No PDFs or images are redistributed."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

from pair_pixel_overlay import review, COLORS
from sparks_revision_replay import DIGESTS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    for path, digest in zip((a.before, a.after), DIGESTS):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            p.error("expected pinned public drawing snapshot")
    a.out.mkdir(exist_ok=False)
    receipt = a.out / "receipt"
    subprocess.run([sys.executable, str(Path(__file__).with_name("pair_receipt.py")),
                    "run", str(a.before), str(a.after), str(receipt)],
                   stdout=sys.stderr, check=True)
    results = []
    for i in range(1, 18):
        out = a.out / f"overlay-{i:02d}"
        try:
            result = review(a.before, a.after, receipt, i, out)
        except ValueError as error:
            results.append({"before": i, "refused": str(error)})
            continue
        counts = result["color_counts"]
        with Image.open(out / "overlay.png") as image:
            array = np.asarray(image)
            if any(int(np.count_nonzero(np.all(array == color, axis=2))) != counts[key]
                   for key, color in COLORS.items()):
                raise ValueError("PNG pixel counts differ from report")
        results.append({"before": i, "after": result["after_page"],
                        "different_pixels": counts["old_only"] + counts["new_only"],
                        "total_pixels": sum(counts.values()),
                        "candidate": result["candidate_registration"]["alignment"]})
    summary = {"scope": "whole-page binary rendered ink, no manual or automatic shift applied",
               "results": results}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
