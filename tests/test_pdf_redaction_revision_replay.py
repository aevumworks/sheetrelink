import importlib.util
import unittest

from examples.pdf_redaction_revision_replay import replay


@unittest.skipUnless(all(importlib.util.find_spec(name) is not None
                         for name in ("pymupdf", "pypdf", "pypdfium2")),
                     "requires native PDF renderers and pypdf")
class RedactionRevisionReplayTest(unittest.TestCase):
    def test_equal_render_and_current_extraction_do_not_prove_old_bytes_removed(self):
        observation = replay()
        rows = observation["cases"]
        self.assertTrue(observation["source_unchanged"])
        for row in rows.values():
            self.assertTrue(row["public_title_retained_by_both_extractors"])
        for key in ("cover", "unapplied"):
            self.assertTrue(rows[key]["marker_in_current_pymupdf_text"])
            self.assertTrue(rows[key]["marker_in_current_pypdf_text"])
        for key in ("incremental", "rewrite_without_garbage", "rewrite_with_garbage"):
            row = rows[key]
            self.assertFalse(row["marker_in_current_pymupdf_text"])
            self.assertFalse(row["marker_in_current_pypdf_text"])
            self.assertEqual(row["same_render_as_collected_rewrite"], [True, True])
        self.assertTrue(rows["incremental"]["contains_exact_original_pdf_prefix"])
        self.assertFalse(rows["rewrite_without_garbage"]["contains_exact_original_pdf_prefix"])
        self.assertTrue(rows["incremental"]["contains_known_fixture_hex_spelling"])
        self.assertTrue(rows["rewrite_without_garbage"]["contains_known_fixture_hex_spelling"])
        self.assertFalse(rows["rewrite_with_garbage"]["contains_known_fixture_hex_spelling"])
        self.assertFalse(rows["rewrite_with_garbage"]["contains_exact_original_pdf_prefix"])
