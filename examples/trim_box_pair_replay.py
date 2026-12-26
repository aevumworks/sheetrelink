"""Reproduce a reordered, pixel-identical three-page trim-margin delivery."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from sheetrelink.demo import write_set
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, RectangleObject
import pypdfium2 as pdfium


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixels(path):
    hashes = []
    with pdfium.PdfDocument(path) as document:
        for page in document:
            bitmap = page.render(scale=1)
            try:
                hashes.append(hashlib.sha256(bitmap.to_pil().tobytes()).hexdigest())
            finally:
                bitmap.close()
                page.close()
    return hashes


def command(*args):
    return subprocess.run([sys.executable, "-m", *map(str, args)],
                          capture_output=True, text=True, check=False)


def replay():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "base.pdf"
        write_set(base, [1, 2, 3])
        before, after = root / "before.pdf", root / "after.pdf"
        for path, order in ((before, [0, 1, 2]), (after, [2, 0, 1])):
            reader = PdfReader(base)
            writer = PdfWriter()
            for index in order:
                page = writer.add_page(reader.pages[index])
                if path == before or index == 2:
                    page[NameObject("/TrimBox")] = RectangleObject((20, 20, 580, 340))
                elif index == 0:
                    page[NameObject("/TrimBox")] = RectangleObject((30, 20, 590, 340))
            writer.write(path)
        original = [digest(before), digest(after)]
        a, b = pixels(before), pixels(after)
        if not (a == [b[1], b[2], b[0]] and len(set(a)) == 3):
            raise RuntimeError("pixel control failed")
        out = root / "report"
        match = command("examples.pair_receipt", "run", before, after, out)
        if match.returncode != 0:
            raise RuntimeError(match.stderr)
        receipt = command("examples.pair_receipt", "verify", before, after, out)
        if receipt.returncode != 0:
            raise RuntimeError(receipt.stderr)
        report = out / "pairs.json"
        pair = json.loads(report.read_text(encoding="utf-8"))
        links = [[p["page"], p.get("partner"), p["state"]] for p in pair["before"]]
        paper = command("examples.declared_paper_review", before, after, report)
        trim = command("examples.trim_box_review", before, after, report)
        if paper.returncode != 0 or trim.returncode != 1:
            raise RuntimeError("unexpected review status")
        rows = json.loads(trim.stdout)["pairs"]
        if (links != [[1, 2, "paired"], [2, 3, "paired"], [3, 1, "paired"]]
                or [r["status"] for r in rows] != ["changed", "unavailable", "same"]
                or original != [digest(before), digest(after)]):
            raise RuntimeError("unexpected paired evidence or changed source")
        return {"pixel_matches": 3, "actual_links": links, "receipt_exit": receipt.returncode,
                "paper_exit": paper.returncode, "trim_exit": trim.returncode,
                "trim_rows": rows, "inputs_unchanged": True}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
