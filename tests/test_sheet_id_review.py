import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from examples.sheet_id_review import review


def report(states):
    return {s: [{"page": i+1, "state": state,
                 "candidates": [{"page": 2}, {"page": 1}]}
                for i, state in enumerate(states)] for s in ("before", "after")}


class SheetIDTests(unittest.TestCase):
    def test_partial_evidence_lead_not_global_uniqueness(self):
        r = report(["review", "unpaired", "review"])
        original = copy.deepcopy(r)
        summary = review(r, ["A", "B", None], ["A", "B", None])
        leads = [v for v in summary["suggestions"] if v["single_observed_review_lead"]]
        self.assertEqual(len(leads), 2)
        self.assertTrue(all(v["metadata_status"] == "incomplete_metadata" for v in leads))
        self.assertEqual(summary["summary"]["first_visual_candidate"], 1)
        self.assertEqual(summary["summary"]["second_visual_candidate"], 1)
        self.assertEqual(r, original)

    def test_conflict_or_duplicate_abstains(self):
        r = report(["review", "paired", "unpaired"])
        v = review(r, ["A","B","C"], ["C","A","A"])
        self.assertFalse(v["suggestions"][0]["single_observed_review_lead"])
        self.assertEqual(v["suggestions"][0]["metadata_status"], "conflicting_visual_state")
        r = report(["review","review"])
        v = review(r, ["A","A"], ["A","B"])
        self.assertEqual(v["summary"]["single_observed_review_leads"], 0)

    def test_valid_complete_unique_and_missing_visual_rank(self):
        r = report(["unpaired","unpaired","unpaired"])
        v = review(r, ["A","B","C"], ["A","B","C"])
        self.assertTrue(all(x["metadata_status"] == "unique_review_candidate" for x in v["suggestions"]))
        self.assertEqual(v["summary"]["not_in_listed_visual_candidates"], 1)

    def test_invalid_label_list(self):
        r = report(["review"])
        for invalid in ([],[""],[1],[" A"],{"1":"A"}):
            with self.assertRaises(ValueError):
                review(r, invalid, ["A"])

    def test_replay_cli_review_wiring(self):
        from examples import monterey_revision_replay as replay
        rows = report(["review", "unpaired"])
        with patch("sys.argv", ["replay", "old.pdf", "new.pdf", "addendum.pdf", "--review"]), \
                patch.object(replay, "require_pin"), \
                patch.object(replay, "revision_labels", return_value={"A"}), \
                patch.object(replay, "title_candidates", side_effect=[["A", None], ["A", None]]), \
                patch.object(replay, "read_pdf", return_value=([], [])), \
                patch.object(replay, "match", return_value=rows), redirect_stdout(io.StringIO()) as out:
            replay.main()
        self.assertEqual(json.loads(out.getvalue())["manual_review"]["leads_with_incomplete_metadata"], 1)
