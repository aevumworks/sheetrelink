import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from io import BytesIO
from pathlib import Path
from examples.pdf_choice_options_review import review

@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),"optional PDF parsers")
class ChoiceOptionsTests(unittest.TestCase):
    def test_identical_closed_combo_pixels_different_options(self):
        from examples.pdf_choice_flag_replay import make
        from pypdf.generic import ArrayObject,NameObject,TextStringObject
        import pymupdf
        approved=[["001","Alpha"],["002","Beta"]]
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"plan.json";f=root/"candidate.pdf"
            raw=json.dumps({"Option":{"options":approved,"value":"001"}}).encode()
            p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            pixels=set()
            for pairs,expected in [(approved,True),([["001","Alpha"],["009","Beta"]],False),
                                   (approved[::-1],False),([["001","Alpha"],["002","Other"]],False),
                                   (approved[:1],False)]:
                w,_=make(131072,"typed")
                widget=w.pages[0]["/Annots"][0].get_object()
                widget[NameObject("/Opt")]=ArrayObject([ArrayObject([TextStringObject(v) for v in pair]) for pair in pairs])
                w.update_page_form_field_values(w.pages[0],{"Option":"001"},auto_regenerate=False)
                stream=BytesIO();w.write(stream);data=stream.getvalue();f.write_bytes(data)
                with pymupdf.open(f) as doc:
                    page=doc[0]
                    self.assertEqual(next(page.widgets()).field_value,"001")
                    pixels.add(hashlib.sha256(page.get_pixmap().samples).digest())
                result=review(f,p,pin)
                self.assertEqual(result["matched"],expected)
                self.assertTrue(result["fields"][0]["value_matches"])
                cli=subprocess.run([sys.executable,"-B","-m","examples.pdf_choice_options_review",
                                    str(f),str(p),"--require-contract-sha256",pin],capture_output=True,timeout=20)
                self.assertEqual(cli.returncode,int(not expected),cli.stderr)
                self.assertEqual(json.loads(cli.stdout),result)
                self.assertEqual(f.read_bytes(),data)
                self.assertNotIn(b"Alpha",cli.stdout)
            self.assertEqual(len(pixels),1)
            with self.assertRaises(ValueError):review(f,p,"0"*64)
