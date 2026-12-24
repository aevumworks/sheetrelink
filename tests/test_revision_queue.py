from copy import deepcopy
from io import StringIO
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from examples.revision_queue import queue, write_csv


class QueueTests(unittest.TestCase):
    def test_categories_partition_declared_ids(self):
        report = {"before": [
            {"page":1,"state":"paired","partner":1},
            {"page":2,"state":"review","reason":"close scores","candidates":[{"page":2}]},
            {"page":3,"state":"unpaired"},
        ], "after": [
            {"page":1,"state":"paired","partner":1},
            {"page":2,"state":"review"},
            {"page":3,"state":"unpaired"},
        ]}
        snapshot = deepcopy(report)
        r = queue(report, ["A","B",None],["A","B",None],["A","B","C"],"notice")
        self.assertEqual(r["listed_revision_count"],3)
        self.assertEqual(r["counts"],{"consistent_observed_link":1,"visual_exception":1,
                                      "incomplete_or_ambiguous_sheet_id":1})
        self.assertEqual(r["rows"][0]["listed_sheet_id"],"B")
        self.assertEqual(r["rows"][0]["target_rank_in_before_visual_candidates"],1)
        self.assertEqual(report,snapshot)
        out=StringIO()
        write_csv(r,out)
        self.assertEqual(len(out.getvalue().splitlines()),4)

    def test_duplicate_and_nonreciprocal_do_not_confirm(self):
        report={s:[{"page":1,"state":"paired","partner":2},
                   {"page":2,"state":"paired","partner":1}] for s in ("before","after")}
        r=queue(report,["A","A"],["A","B"],["A","B"])
        self.assertEqual(r["counts"],{"incomplete_or_ambiguous_sheet_id":2})
        r=queue(report,["A","B"],["A","B"],["A","B"])
        self.assertEqual(r["counts"],{"visual_exception":2})

    def test_bad_notice_ids_refused(self):
        r={"before":[{"page":1,"state":"review"}],"after":[{"page":1,"state":"review"}]}
        for listed in ([],["A","A"],[""],[1],"A"):
            with self.assertRaises(ValueError):
                queue(r,["A"],["A"],listed)

    def test_replay_queue_csv_wiring(self):
        from examples import monterey_revision_replay as replay
        report = {side: [{"page": 1, "state": "paired", "partner": 1}]
                  for side in ("before", "after")}
        with patch("sys.argv", ["replay", "old.pdf", "new.pdf", "notice.pdf", "--revision-queue", "csv"]), \
                patch.object(replay, "require_pin"), \
                patch.object(replay, "revision_labels", return_value={"A"}), \
                patch.object(replay, "title_candidates", side_effect=[["A"], ["A"]]), \
                patch.object(replay, "read_pdf", return_value=([], [])), \
                patch.object(replay, "match", return_value=report), redirect_stdout(StringIO()) as out:
            replay.main()
        self.assertIn("consistent_observed_link,A,", out.getvalue())
