"""Optional example: bind a SheetRelink run's exact inputs and reports.

Assumes stable files during a run. A checksum receipt is not a signature,
an accuracy assessment, or protection against concurrent hostile edits.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys

REPORTS = ("pairs.csv", "pairs.json", "review.pdf")


def digests(paths):
    result = {}
    for role, path in paths.items():
        with path.open("rb") as handle:
            digest = hashlib.sha256()
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
            result[role] = digest.hexdigest()
    return result


def run(before, after, folder):
    inputs = {"before": before, "after": after}
    expected = digests(inputs)
    subprocess.run([sys.executable, "-m", "sheetrelink", "match",
                    str(before), str(after), "--out", str(folder)], check=True)
    if digests(inputs) != expected:
        raise ValueError("Input bytes changed during matching; report is not receipted")
    report_paths = {role: folder / role for role in REPORTS}
    receipt = dict(schema=1, sha256={**expected, **digests(report_paths)})
    with (folder / "receipt.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2)
        handle.write("\n")


def verify(before, after, folder):
    saved = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    paths = {"before": before, "after": after,
             **{role: folder / role for role in REPORTS}}
    if not isinstance(saved, dict) or type(saved.get("schema")) is not int or saved["schema"] != 1:
        raise ValueError("Invalid receipt schema")
    expected = saved.get("sha256")
    if (not isinstance(expected, dict) or set(expected) != set(paths)
            or any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v)
                   for v in expected.values())):
        raise ValueError("Invalid receipt file roles or digests")
    actual = digests(paths)
    return [role for role in paths if actual[role] != expected[role]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "run":
            run(args.before, args.after, args.folder)
            print("Receipt written.")
        else:
            changed = verify(args.before, args.after, args.folder)
            print("Changed: " + ", ".join(changed) if changed else "Exact bytes match.")
            return int(bool(changed))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
