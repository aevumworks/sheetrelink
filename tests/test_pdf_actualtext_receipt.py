import hashlib,unittest
try:
    from examples.pdf_actualtext_replay import create,replay
    from examples.pdf_actualtext_receipt import declarations,review
    AVAILABLE=True
except ImportError:AVAILABLE=False

@unittest.skipUnless(AVAILABLE,"native pypdf/PyMuPDF optional")
class ActualTextTests(unittest.TestCase):
    def test_native_dual_reader_controls(self):
        r=replay();self.assertEqual(len(r["cases"]),5)
        self.assertEqual([c["pypdf"] for c in r["cases"]],["VISIBLE TOKEN"]*5)
        self.assertEqual([c["pymupdf"] for c in r["cases"]],["VISIBLE TOKEN","APPROVED","WRONG","APPROVED","精确编号"])
    def test_refuse_wrong_pin_missing_property_and_unbalanced(self):
        b=create("inline","APPROVED")
        with self.assertRaises(ValueError):review(b,b,"0"*64)
        matched=review(b,b,hashlib.sha256(b).hexdigest()); self.assertTrue(matched["matched"]); self.assertNotIn("text",matched["approved"]["direct_page_actualtext"][0])
        for k in ["missing_end","missing_named"]:
            with self.subTest(k=k),self.assertRaises(ValueError):declarations(create(k,"X"))
        self.assertEqual(declarations(create("inline","精确编号"))["direct_page_actualtext"][0]["text"],"精确编号")
