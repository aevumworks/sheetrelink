import copy
import unittest
from examples.accepted_label_audit import audit


def fixture():
    return {
        "before": [{"page": 1, "state": "paired", "partner": 2},
                   {"page": 2, "state": "paired", "partner": 1},
                   {"page": 3, "state": "blank"}],
        "after": [{"page": 1, "state": "paired", "partner": 2},
                  {"page": 2, "state": "paired", "partner": 1},
                  {"page": 3, "state": "unpaired"}],
    }


class AcceptedLabelAuditTests(unittest.TestCase):
    def test_reordered_unique_links_have_no_flags(self):
        report = fixture()
        original = copy.deepcopy(report)
        result = audit(report, ["A", "B", None], ["B", "A", "C"])
        self.assertEqual(result["accepted_pairs"], 2)
        self.assertEqual(result["pairs_with_review_flags"], 0)
        self.assertEqual(report, original)

    def test_duplicate_label_on_unpaired_page_flags_accepted_link(self):
        result = audit(fixture(), ["A", "B", None], ["B", "A", "A"])
        self.assertEqual(result["pairs_with_review_flags"], 1)
        self.assertEqual(result["pairs"][0]["flags"], ["repeated_after_label"])
        self.assertEqual(result["pairs"][0]["after_label_count"], 2)

    def test_incomplete_metadata_does_not_claim_uniqueness(self):
        result = audit(fixture(), ["A", "B", None], ["B", "A", None])
        self.assertEqual(result["pairs_with_review_flags"], 2)
        self.assertEqual(result["unlabeled_nonblank_pages"]["after"], [3])
        self.assertEqual(result["flag_counts"], {"incomplete_nonblank_metadata": 2})

    def test_mismatch_and_missing_are_separate_flags(self):
        result = audit(fixture(), ["A", None, None], ["B", "C", "D"])
        self.assertEqual(result["flag_counts"], {
            "different_observed_labels": 1, "missing_partner_label": 1,
            "incomplete_nonblank_metadata": 2,
        })

    def test_invalid_nonreciprocal_partner_or_labels_rejected(self):
        report = fixture()
        report["after"][2].update(state="paired", partner=1)
        with self.assertRaises(ValueError):
            audit(report, ["A", "B", None], ["B", "A", "C"])
        with self.assertRaises(ValueError):
            audit(fixture(), ["A", "B"], ["B", "A", "C"])

    def test_exact_labels_only_and_no_raw_label_strings_in_result(self):
        result = audit(fixture(), ["A-001", "A-002", None], ["A-002", "A-01", "C"])
        self.assertEqual(result["flag_counts"], {"different_observed_labels": 1})
        self.assertNotIn("A-001", repr(result))
