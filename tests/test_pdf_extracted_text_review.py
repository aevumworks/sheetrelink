import importlib.util
import json
import unittest
from examples.pdf_extracted_text_review import load,line_end,sha,review

class ContractTests(unittest.TestCase):
    def test_pin_and_explicit_whitespace(self):
        data=json.dumps({"pdf_sha256":"0"*64,"pages":[{"page":1,"space_width":None,"expected":"a  b "}]})
        p=data.encode();self.assertEqual(load(p,sha(p))["pages"][0]["expected"],"a  b ")
        self.assertEqual(line_end("a  b \n"),"a  b ")
        self.assertEqual(line_end("a\n\n"),"a\n")
        with self.assertRaises(ValueError):load(p,"0"*64)
    def test_invalid_configs(self):
        p={"pdf_sha256":"0"*64,"pages":[{"page":1,"space_width":True,"expected":"a"}]}
        raw=json.dumps(p).encode()
        with self.assertRaises(ValueError):load(raw,sha(raw))
        p["pages"][0]["space_width"]=None;p["pages"].append(p["pages"][0])
        raw=json.dumps(p).encode()
        with self.assertRaises(ValueError):load(raw,sha(raw))

@unittest.skipUnless(importlib.util.find_spec("pypdf") and importlib.util.find_spec("pymupdf"),"optional PDF readers")
class NativeTests(unittest.TestCase):
    def test_independent_gap_approval(self):
        from examples.pdf_space_width_replay import pdf
        from pypdf import __version__
        raw=pdf("BT /F1 10 Tf 72 700 Td (A B C D) Tj 42 0 Td (Z) Tj ET")
        p=json.dumps({"pdf_sha256":sha(raw),"pages":[{"page":1,"space_width":600,"expected":"A B C DZ"},{"page":1,"space_width":250,"expected":"A B C DZ"}]}).encode()
        r=review(raw,p,sha(p))
        self.assertTrue(r["pages"][0]["pypdf_matches"])
        self.assertTrue(all(x["mupdf_matches"] for x in r["pages"]))
        if __version__ in ("6.21.4","7.4.2"):
            self.assertEqual(r["pages"][1]["pypdf_matches"],__version__=="6.21.4")
        with self.assertRaises(ValueError):review(raw+b"\n",p,sha(p))
    def test_expected_internal_space_is_not_normalized(self):
        from examples.pdf_space_width_replay import pdf
        raw=pdf("BT /F1 10 Tf 72 700 Td (A B) Tj ET")
        p=json.dumps({"pdf_sha256":sha(raw),"pages":[{"page":1,"space_width":None,"expected":"AB"}]}).encode()
        r=review(raw,p,sha(p));self.assertFalse(r["matched"]);self.assertTrue(r["pages"][0]["readers_agree"])

    def test_malformed_pdf_unavailable(self):
        raw=b'not a PDF';p=json.dumps({'pdf_sha256':sha(raw),'pages':[{'page':1,'space_width':None,'expected':'a'}]}).encode()
        with self.assertRaises(ValueError):review(raw,p,sha(p))
