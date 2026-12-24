import copy
import unittest

from examples.rescan_replay import ORDER, summarize


def fixture():
    rows = []
    for i, page in enumerate(ORDER):
        rows.append(
            {
                "page": page,
                "state": "paired",
                "partner": i + 1,
                "candidates": [{"page": i + 1, "rotate_after_ccw": (-i * 90) % 360}],
            }
        )
    return {"before": rows}


class RescanReplayTests(unittest.TestCase):
    def test_all_correct(self):
        report = fixture()
        original = copy.deepcopy(report)
        result = summarize(report)
        self.assertEqual(result["correct_links"], len(ORDER))
        self.assertEqual(
            result["correct_quarter_turns_among_correct_links"], len(ORDER)
        )
        self.assertEqual(result["wrong_links"], 0)
        self.assertEqual(report, original)

    def test_distinguish_review_wrong_and_rotation(self):
        report = fixture()
        report["before"][0]["state"] = "review"
        report["before"][1]["partner"] = 3
        report["before"][2]["candidates"][0]["rotate_after_ccw"] = 0
        out = summarize(report)
        self.assertEqual(out["correct_links"], 7)
        self.assertEqual(out["wrong_links"], 1)
        self.assertEqual(out["correct_quarter_turns_among_correct_links"], 6)
        self.assertEqual(
            out["unresolved"], [{"before": 9, "expected_after": 1, "state": "review"}]
        )

    def test_missing_or_unrecognized_pages(self):
        report = fixture()
        report["before"].pop()
        with self.assertRaises(ValueError):
            summarize(report)
        report = fixture()
        report["before"][0]["state"] = "unknown"
        with self.assertRaises(ValueError):
            summarize(report)
