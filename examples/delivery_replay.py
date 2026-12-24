"""Show the complementary byte checks of SheetRelink and PackReceipt."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from sheetrelink.demo import AFTER, example, write_set

PACK_SHA256 = "105364d30dbccdd7630d28ac443abd8e2a3ee1f99a4ae3466207dda99ab922d8"


def invoke(*args):
    proc = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"unexpected command failure: {proc.stderr}")
    return proc.returncode


def pair(action, folder):
    return invoke("-m", "examples.pair_receipt", action,
                  folder / "before.pdf", folder / "after.pdf", folder / "reports")


def pack_scan(zipapp, folder, receipt):
    if invoke(zipapp, "scan", folder, "--out", receipt) != 0:
        raise RuntimeError("expected scan success")


def pack_check(zipapp, folder, receipt, report):
    return invoke(zipapp, "verify", receipt, folder, "--html", report)


def change_after(folder):
    reordered = list(AFTER)
    reordered[0], reordered[2] = reordered[2], reordered[0]
    # Move the rotated sheet with its page, not just its page number.
    write_set(folder / "after.pdf", reordered, revision=True, rotations={2: -90})


def run(zipapp):
    if hashlib.sha256(zipapp.read_bytes()).hexdigest() != PACK_SHA256:
        raise ValueError("expected the pinned public PackReceipt v0.1.0 zipapp")
    with TemporaryDirectory(prefix="sheet-delivery-") as tmp:
        root = Path(tmp)
        source = root / "correct"
        source.mkdir()
        example(source)
        if pair("run", source) != 0:
            raise RuntimeError("expected initial matching success")
        (source / "reviewer-notes.txt").write_text("Fictional review notes.\n", encoding="utf-8")
        correct_receipt = root / "correct-manifest.json"
        pack_scan(zipapp, source, correct_receipt)

        exact = root / "received"
        missing = root / "missing-notes"
        stale = root / "stale-at-sender"
        wrong = root / "changed-in-transit"
        for destination in (exact, missing, stale, wrong):
            shutil.copytree(source, destination)
        (missing / "reviewer-notes.txt").unlink()
        change_after(stale)
        change_after(wrong)
        stale_receipt = root / "stale-manifest.json"
        pack_scan(zipapp, stale, stale_receipt)

        cases = (
            ("correct", exact, correct_receipt, (0, 0)),
            ("missing_notes_after_manifest", missing, correct_receipt, (0, 1)),
            ("stale_pdf_before_manifest", stale, stale_receipt, (1, 0)),
            ("changed_pdf_after_manifest", wrong, correct_receipt, (1, 1)),
        )
        result = {}
        for label, folder, manifest, expected in cases:
            observed = (pair("verify", folder),
                        pack_check(zipapp, folder, manifest, root / f"{label}.html"))
            if observed != expected:
                raise RuntimeError(f"{label}: expected {expected}, observed {observed}")
            result[label] = {"pair_receipt_exit": observed[0],
                             "packreceipt_exit": observed[1]}
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packreceipt_zipapp", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.packreceipt_zipapp.resolve()), indent=2))


if __name__ == "__main__":
    main()
