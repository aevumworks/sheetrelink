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


def run(before, after, folder, *, min_score=None, min_gap=None, ignore_pdf_annotations=False):
    inputs = {"before": before, "after": after}
    expected = digests(inputs)
    command = [sys.executable, "-m", "sheetrelink", "match",
               str(before), str(after), "--out", str(folder)]
    for flag, value in (("--min-score", min_score), ("--min-gap", min_gap)):
        if value is not None:
            command.extend((flag, str(value)))
    if ignore_pdf_annotations:
        command.append("--ignore-pdf-annotations")
    subprocess.run(command, check=True)
    if digests(inputs) != expected:
        raise ValueError("Input bytes changed during matching; report is not receipted")
    report_paths = {role: folder / role for role in REPORTS}
    receipt = dict(schema=1, sha256={**expected, **digests(report_paths)})
    with (folder / "receipt.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2)
        handle.write("\n")


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON member in receipt: {key!r}")
        result[key] = value
    return result


def verify(before, after, folder):
    saved = json.loads((folder / "receipt.json").read_text(encoding="utf-8"),
                       object_pairs_hook=unique_json_object)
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
    parser.add_argument("--min-score", type=float, help="run: override matchup threshold")
    parser.add_argument("--min-gap", type=float, help="run: override reciprocal margin")
    parser.add_argument("--ignore-pdf-annotations", action="store_true",
                        help="run: exclude PDF annotations from matching and previews")
    args = parser.parse_args()
    if args.action == "verify" and (args.min_score is not None or args.min_gap is not None
                                    or args.ignore_pdf_annotations):
        parser.error("matching options apply only to run; verify checks saved bytes")
    try:
        if args.action == "run":
            run(args.before, args.after, args.folder, min_score=args.min_score,
                min_gap=args.min_gap, ignore_pdf_annotations=args.ignore_pdf_annotations)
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
