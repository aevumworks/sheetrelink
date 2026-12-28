from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
try:
    import pypdf
    import pymupdf
    native=pypdf.__version__=="7.4.2" and pymupdf.__version__=="1.26.6"
except ImportError:
    native=False

@unittest.skipUnless(native,"requires specified native PDF decoders")
class Inventory(unittest.TestCase):
    def test_shared_default_and_low_bit(self):
        from examples.pdf_image_inventory import inventory_raw
        from examples.pdf_sample_predictor_replay import fixture,pdf
        from examples.pdf_image_sample_receipt import qualify
        from examples.pdf_image_sample_extract import decode
        raw,encoded,expected=fixture(13,7,2,3)
        # Explicit predictor 2 is located without decoding.
        document=pdf(13,7,2,3,encoded,2)
        got=inventory_raw(document)
        self.assertEqual(got["low_bit_tiff_predictor_declarations"],1);self.assertTrue(got["images"][0]["candidate"])
        reader=pypdf.PdfReader(BytesIO(pdf(13,7,2,3,raw,1)))
        del reader.pages[0]["/Resources"]["/XObject"]["/Im"].get_object()["/DecodeParms"]
        writer=pypdf.PdfWriter();writer.add_page(reader.pages[0]);writer.add_page(reader.pages[0])
        stream=BytesIO();writer.write(stream);payload=stream.getvalue()
        got=inventory_raw(payload)
        self.assertEqual(got["distinct_image_xrefs"],1);self.assertEqual(got["page_resource_references"],2)
        item=got["images"][0];self.assertEqual(item["resource_pages"],[1,2]);self.assertIsNone(item["predictor"])
        self.assertEqual(item["effective_predictor"],1)
        _,packed,native_samples,shape=qualify(payload,item["xref"])
        self.assertEqual(decode(packed,*shape),expected);self.assertEqual(native_samples,expected)
    def test_cli_not_a_decode_claim(self):
        from examples.pdf_sample_predictor_replay import fixture,pdf
        raw,encoded,expected=fixture(13,7,2,3)
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.pdf";p.write_bytes(pdf(13,7,2,3,raw,15))
            run=subprocess.run([sys.executable,"-B","-m","examples.pdf_image_inventory",str(p)],cwd=Path(__file__).resolve().parents[1],capture_output=True,timeout=30)
            self.assertEqual(run.returncode,0,run.stderr)
            result=json.loads(run.stdout);self.assertEqual(result["declaration_candidates"],0)
            self.assertEqual(result["images"][0]["predictor"],15)
            self.assertIn("no display",result["scope"])
