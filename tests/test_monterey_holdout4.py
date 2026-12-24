import unittest

from examples.monterey_holdout4 import permutation_summary


class HoldoutPermutationTests(unittest.TestCase):
    def test_same_physical_pairs_different_positions(self):
        original = {"before":[{"page":i,"partner":i,"state":"paired"} for i in range(1,4)],
                    "after":[{"page":i,"partner":i,"state":"paired"} for i in range(1,4)]}
        shifted = {"before":[{"page":i,"partner":p,"state":"paired"}
                             for i,p in ((1,3),(2,1),(3,2))],
                   "after":[{"page":i,"partner":p,"state":"paired"}
                            for i,p in ((1,2),(2,3),(3,1))]}
        r = permutation_summary(original,shifted,["A","B","C"],["A","B","C"],{"A"},[1,2,0])
        self.assertEqual(r["accepted_physical_links_unchanged"],3)
        self.assertEqual(r["accepted_same_ordinal"],0)
        self.assertEqual(r["accepted_same_candidate_id"],3)
        self.assertEqual(r["ordinal_baseline_mismatched_id_on_comparable_positions"],3)

    def test_absent_label_does_not_count_as_mismatch(self):
        rows=[{"page":1,"partner":1,"state":"paired"},{"page":2,"state":"review"}]
        r={"before":rows,"after":rows}
        p=permutation_summary(r,r,["A",None],["A",None],{"A"},[0,1])
        self.assertEqual(p["ordinal_baseline_same_id_on_comparable_positions"],1)
        self.assertEqual(p["ordinal_baseline_unjudged_positions"],1)
        with self.assertRaises(ValueError):
            permutation_summary(r,r,["A",None],["A",None],{"A"},[0,0])
