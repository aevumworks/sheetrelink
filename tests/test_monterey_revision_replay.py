from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest

from examples.monterey_revision_replay import require_pin, summarize


class ReplaySummaryTest(unittest.TestCase):
    def test_reports_verified_mismatched_and_unknown_separately(self):
        before = ["A001", "A002", None, "A004"]
        after = ["A001", "A002", None, "A004"]
        rows = [
            {"page": 1, "state": "paired", "partner": 2},
            {"page": 2, "state": "paired", "partner": 1},
            {"page": 3, "state": "paired", "partner": 3},
            {"page": 4, "state": "review"},
        ]
        result = summarize({"before": rows, "after": rows}, before, after, {"A001", "A004"})
        self.assertEqual(result["accepted_same_ordinal"], 1)
        self.assertEqual(result["accepted_with_unique_candidate_ids_both_ends"], 2)
        self.assertEqual(result["accepted_same_candidate_id"], 0)
        self.assertEqual(result["accepted_not_independently_labeled"], 1)
        self.assertEqual(result["listed_and_uniquely_labeled"]["states"], {"paired": 1, "review": 1})

    def test_duplicate_identifier_is_not_unique(self):
        rows = [{"page": i+1, "state": "paired", "partner": i+1} for i in range(2)]
        report = summarize({"before": rows, "after": rows}, ["A","A"], ["A","A"], {"A"})
        self.assertEqual(report["title_candidates"]["unique_ids_in_both"], 0)
        self.assertEqual(report["accepted_not_independently_labeled"], 2)

    def test_pinned_bytes_required(self):
        with TemporaryDirectory() as root:
            p = Path(root) / "fixture"
            p.write_bytes(b"example")
            require_pin(p, hashlib.sha256(b"example").hexdigest())
            with self.assertRaises(ValueError):
                require_pin(p, hashlib.sha256(b"changed").hexdigest())
