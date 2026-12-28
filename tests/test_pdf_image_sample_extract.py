import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
try:
    import pypdf
    import pymupdf
    native=pypdf.__version__=="7.4.2" and pymupdf.__version__=="1.26.6"
except ImportError:
    native=False
@unittest.skipUnless(native,"requires specified PDF decoders")
class Extract(unittest.TestCase):
    def test_real_exports(self):
        from examples.pdf_image_extract_trial import trial
        expected=json.loads((Path(__file__).resolve().parents[1]/"examples/pdf-image-extract-observed.json").read_text())
        self.assertEqual(trial(),expected)
    def test_disagreement_refuses_new_output(self):
        from examples.pdf_image_sample_extract import extract
        from examples.pdf_image_sample_receipt import qualify
        from examples.pdf_sample_predictor_replay import fixture,pdf
        with TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.pdf";out=root/"never.png"
            raw,encoded,expected=fixture(13,7,2,3)
            payload=pdf(13,7,2,3,encoded,2);source.write_bytes(payload)
            obj,packed,native,shape=qualify(payload,4)
            incorrect=bytes([255-native[0]])+native[1:]
            with patch("examples.pdf_image_sample_extract.qualify",return_value=(obj,packed,incorrect,shape)):
                result=extract(source,4,hashlib.sha256(payload).hexdigest(),out)
            self.assertEqual(result["different_samples"],1)
            self.assertFalse(result["exported"]);self.assertFalse(out.exists())
            self.assertEqual(source.read_bytes(),payload)
