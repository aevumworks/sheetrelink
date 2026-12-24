"""Compare two trusted local source checkouts on generated drawing PDFs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from random import Random
import subprocess
import sys
import tempfile
import time

from sheetrelink.demo import write_set

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ("pairs.json", "pairs.csv", "review.pdf")
RUNNER = """import contextlib, io, json, resource, sys
from sheetrelink.__main__ import main
with contextlib.redirect_stdout(io.StringIO()):
    main(sys.argv[1:])
print(json.dumps({"peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
"""


def run(baseline, current_first=False):
    if not sys.platform.startswith("linux"):
        raise RuntimeError("this resource replay reports Linux peak RSS in KiB")
    baseline = Path(baseline).resolve()
    if not (baseline / "sheetrelink" / "__main__.py").is_file():
        raise ValueError("point to a trusted local SheetRelink source checkout")
    rng = Random(457)
    older = list(range(1001, 1065)) + [None]
    newer = older[:60] + [1004, 1011, 2001, 2002, None]
    rng.shuffle(newer)
    rotations = {i: rng.choice((0, 90, 180, 270)) for i in range(len(newer))}
    offsets = {i: (rng.randint(-7, 7), rng.randint(-7, 7))
               for i in range(len(newer))}
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1")
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        old, new = folder / "before.pdf", folder / "after.pdf"
        write_set(old, older)
        write_set(new, newer, revision=True, rotations=rotations, offsets=offsets)
        results = {}
        runs = [("baseline", baseline), ("current", ROOT)]
        if current_first:
            runs.reverse()
        for label, checkout in runs:
            start = time.perf_counter()
            proc = subprocess.run([sys.executable, "-c", RUNNER, "match",
                                   str(old), str(new), "--out", str(folder / label)],
                                  cwd=checkout, env=env, text=True, capture_output=True,
                                  check=True, timeout=180)
            results[label] = json.loads(proc.stdout)
            results[label]["wall_seconds"] = round(time.perf_counter() - start, 3)
        equality = {}
        for name in ARTIFACTS:
            left = (folder / "baseline" / name).read_bytes()
            right = (folder / "current" / name).read_bytes()
            equality[name] = {"identical": left == right,
                              "current_bytes": len(right),
                              "current_sha256": hashlib.sha256(right).hexdigest()}
        report = json.loads((folder / "current" / "pairs.json").read_text())
        return {"pages": [len(older), len(newer)], "order": list(results), "runs": results,
                "pairs": sum(r["state"] == "paired" for r in report["before"]),
                "artifacts": equality,
                "identical": all(row["identical"] for row in equality.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="trusted baseline source directory")
    parser.add_argument("--current-first", action="store_true")
    args = parser.parse_args()
    report = run(args.baseline, args.current_first)
    print(json.dumps(report, indent=2))
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
