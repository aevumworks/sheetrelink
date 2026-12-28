from pathlib import Path
from unittest.mock import patch
import json
import unittest
from examples.pdf_predictor_version_matrix import run,UPSTREAM

class Matrix(unittest.TestCase):
    def test_wrong_revision_or_dirty_checkout_never_runs_import(self):
        paths=[Path("fixture")]*3
        for commands in (["wrong\n"],[UPSTREAM+"\n"," M pypdf/filters.py\n"]):
            with patch("examples.pdf_predictor_version_matrix.subprocess.check_output",side_effect=commands):
                with patch("examples.pdf_predictor_version_matrix.subprocess.run") as proc:
                    with self.assertRaises(ValueError):run(*paths)
                    proc.assert_not_called()
    def test_recorded_version_strings_do_not_imply_equal_outcomes(self):
        data=json.loads((Path(__file__).resolve().parents[1]/"examples/pdf-predictor-version-matrix-observed.json").read_text())
        self.assertEqual(data["release"]["reported_version"],data["upstream"]["reported_version"])
        self.assertNotEqual(data["release"]["decoder_source_sha256"],data["upstream"]["decoder_source_sha256"])
        self.assertEqual(data["release"]["png_public_wrong_samples"],104035)
        self.assertEqual(data["upstream"]["png_public_wrong_samples"],0)
        self.assertEqual(data["release"]["tiff_synthetic_wrong_samples"],794)
        self.assertEqual(data["upstream"]["tiff_synthetic_wrong_samples"],794)
