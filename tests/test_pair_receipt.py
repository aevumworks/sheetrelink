import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import pypdfium2 as pdfium

from sheetrelink.demo import example


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "examples" / "pair_receipt.py"


def cli(action, old, new, folder, *flags):
    return subprocess.run([sys.executable, str(CLI), action,
                           str(old), str(new), str(folder), *flags],
                          cwd=ROOT, capture_output=True, text=True)


def pairs(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return {int(row["page"]): int(row["partner"]) for row in csv.DictReader(stream)
                if row["source"] == "before" and row["status"] == "paired"}


class PairReceiptTests(unittest.TestCase):
    def test_real_pdf_revision_swaps_and_stale_report(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            old, new = example(folder)
            results = folder / "results"
            original_bytes = [old.read_bytes(), new.read_bytes()]
            completed = cli("run", old, new, results)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(pairs(results / "pairs.csv"), {1: 3, 2: 4, 3: 1})
            self.assertEqual(cli("verify", old, new, results).returncode, 0)

            copy = folder / "same.pdf"
            shutil.copyfile(new, copy)
            self.assertEqual(cli("verify", old, copy, results).returncode, 0)

            reordered = folder / "reordered.pdf"
            with pdfium.PdfDocument(new) as doc, pdfium.PdfDocument.new() as target:
                target.import_pages(doc, [2, 1, 0, 3, 4, 5, 6])
                target.save(reordered)
            stale = cli("verify", old, reordered, results)
            self.assertEqual(stale.returncode, 1, stale.stderr)
            self.assertIn("Changed: after", stale.stdout)
            new_results = folder / "new-results"
            completed = cli("run", old, reordered, new_results)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(pairs(new_results / "pairs.csv"), {1: 1, 2: 4, 3: 3})
            self.assertEqual(cli("verify", old, reordered, new_results).returncode, 0)

            swapped = cli("verify", new, old, results)
            self.assertEqual(swapped.returncode, 1)
            self.assertIn("before, after", swapped.stdout)
            with (results / "pairs.csv").open("ab") as stream:
                stream.write(b"\n")
            changed = cli("verify", old, new, results)
            self.assertEqual(changed.returncode, 1)
            self.assertIn("pairs.csv", changed.stdout)

            self.assertEqual(cli("verify", old, folder / "missing.pdf", results).returncode, 2)
            manifest = results / "receipt.json"
            value = json.loads(manifest.read_text())
            value["schema"] = True
            manifest.write_text(json.dumps(value), encoding="utf-8")
            self.assertEqual(cli("verify", old, new, results).returncode, 2)
            self.assertEqual([old.read_bytes(), new.read_bytes()], original_bytes)

    def test_explicit_matching_options_are_receipted(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            old, new = example(folder)
            results = folder / "results"
            args = ("--min-score", ".72", "--min-gap", ".1", "--ignore-pdf-annotations")
            result = cli("run", old, new, results, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads((results / "pairs.json").read_text())
            self.assertEqual(report["thresholds"], {"score": .72, "gap": .1})
            self.assertEqual(report["render_options"], {"draw_annots": False})
            self.assertEqual(cli("verify", old, new, results).returncode, 0)
            self.assertEqual(cli("verify", old, new, results, *args).returncode, 2)
            stale = folder / "other-options"
            self.assertEqual(cli("run", old, new, stale).returncode, 0)
            shutil.copyfile(stale / "pairs.json", results / "pairs.json")
            result = cli("verify", old, new, results)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("pairs.json", result.stdout)
            invalid = folder / "invalid-options"
            self.assertEqual(cli("run", old, new, invalid, "--min-gap", "0").returncode, 2)
            self.assertFalse((invalid / "receipt.json").exists())

    def test_ambiguous_receipt_members_rejected_before_byte_match(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            old, new = example(folder)
            results = folder / "results"
            completed = cli("run", old, new, results)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            receipt = results / "receipt.json"
            original = receipt.read_text(encoding="utf-8")
            variants = (
                original.replace('"schema":', '"schema": 2, "schema":', 1),
                original.replace('"sha256":', '"sha256": {}, "sha256":', 1),
                original.replace('"before":', '"before": "' + "0" * 64 + '", "before":', 1),
                original.replace('"before":', r'"b\u0065fore": "' + "0" * 64 + '", "before":', 1),
                original.replace('"schema": 1', '"schema": 1, "schema": 1', 1),
            )
            for variant in variants:
                with self.subTest(variant=variant):
                    receipt.write_text(variant, encoding="utf-8")
                    observed = cli("verify", old, new, results)
                    self.assertEqual(observed.returncode, 2)
                    self.assertIn("Duplicate JSON member", observed.stderr)
                    self.assertNotIn("Exact bytes match", observed.stdout)
            receipt.write_text(original, encoding="utf-8")
            self.assertEqual(cli("verify", old, new, results).returncode, 0)

    def test_failed_match_has_no_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            bad = folder / "invalid.pdf"
            bad.write_bytes(b"not a pdf")
            results = folder / "results"
            completed = cli("run", bad, bad, results)
            self.assertEqual(completed.returncode, 2)
            self.assertFalse((results / "receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
