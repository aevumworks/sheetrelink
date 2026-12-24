import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from examples.title_review import load_metadata, suggest


def report(a, b):
    return {k: [{"page": i, "state": s} for i, s in enumerate(states, 1)]
            for k, states in (("before", a), ("after", b))}


class TitleReviewTests(unittest.TestCase):
    def test_units_disambiguate_visual_review_and_no_mutation(self):
        r = report(["review", "review"], ["review", "review"])
        original = copy.deepcopy(r)
        before = {1: ("Plan", "mm"), 2: ("Plan", "in")}
        out = suggest(r, before, {1: ("Plan", "in"), 2: ("Plan", "mm")})
        self.assertEqual([s["candidate_pages"] for s in out["suggestions"]], [[2], [1]])
        self.assertEqual([s["metadata_status"] for s in out["suggestions"]], ["unique_review_candidate"] * 2)
        self.assertEqual(r, original)

    def test_missing_no_match_and_conflict(self):
        r = report(["unpaired"] * 3 + ["paired", "blank"], ["paired", "blank"])
        out = suggest(r, {2: ("x", "m"), 3: ("z", "m")}, {1: ("z", "m"), 2: ("z", "m")})
        self.assertEqual([s["metadata_status"] for s in out["suggestions"]],
                         ["missing_metadata", "no_metadata_match", "conflicting_visual_state"])
        self.assertEqual(out["suggestions"][2]["conflicting_pages"], [1, 2])

    def test_duplicate_both_directions(self):
        label = ("Plan", "m")
        r = report(["review", "review"], ["review", "review"])
        for before, after in [({1: label, 2: label}, {1: label}), ({1: label}, {1: label, 2: label})]:
            self.assertEqual(suggest(r, before, after)["suggestions"][0]["metadata_status"], "ambiguous")

    def test_partial_metadata_does_not_claim_uniqueness(self):
        r = report(["review"], ["review", "review"])
        out = suggest(r, {1: ("Plan", "m")}, {1: ("Plan", "m")})
        self.assertEqual(out["suggestions"][0]["metadata_status"], "incomplete_metadata")
        self.assertEqual(out["unlabeled_nonblank_pages"]["after"], [2])

    def test_unknown_and_duplicate_page_records(self):
        with self.assertRaises(ValueError):
            suggest(report(["review"], ["review"]), {2: ("Plan", "m")}, {})
        r = report(["review"], ["review"])
        r["after"].append(r["after"][0])
        with self.assertRaises(ValueError):
            suggest(r, {}, {})

    def test_cli_preserves_report_and_rejects_bad_csv(self):
        script = Path(__file__).resolve().parents[1] / "examples" / "title_review.py"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pairs = root / "pairs.json"
            before = root / "before.csv"
            after = root / "after.csv"
            content = json.dumps(report(["review"], ["review"]))
            pairs.write_text(content, encoding="utf-8")
            for p in (before, after):
                p.write_text("page,title,units\n1,Plan,mm\n", encoding="utf-8")
            cmd = [sys.executable, str(script), str(pairs), str(before), str(after)]
            run = subprocess.run(cmd, capture_output=True, text=True, check=True)
            result = json.loads(run.stdout)
            self.assertEqual(result["suggestions"][0]["candidate_pages"], [1])
            self.assertEqual(pairs.read_text(encoding="utf-8"), content)
            after.write_text("page,title,units\n2,Plan,mm\n", encoding="utf-8")
            bad = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, "")
            self.assertEqual(pairs.read_text(encoding="utf-8"), content)

    def test_csv_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "data.csv"
            p.write_text('page,title,units\n1,"  A  B  ",mm\n', encoding="utf-8-sig")
            self.assertEqual(load_metadata(p, {1}), {1: ("A B", "mm")})
            for rows in ['1,A,\n','2,A,m\n','1,A,m\n1,B,m\n','1,A,m,extra\n','1,A\n']:
                p.write_text("page,title,units\n"+rows)
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    load_metadata(p, {1})


if __name__ == "__main__":
    unittest.main()
