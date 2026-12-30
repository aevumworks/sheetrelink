import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.pdf_choice_flag_review import review

@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),"optional PDF parser")
class ChoiceFlagReviewTests(unittest.TestCase):
    def test_explicit_integer_is_distinct_from_rendered_flags(self):
        from examples.pdf_choice_flag_replay import make
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);contract=root/"approved.json"
            raw=b'{"Option":0}';contract.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for n,value,mode,status in [(0,0,"typed","matched"),(1,0,"real","not_integer"),
                                  (2,1,"typed","different"),(3,0,"omitted","absent_default")]:
                path=root/f"case-{n}.pdf"
                _,pdf=make(value,mode);path.write_bytes(pdf)
                before=path.read_bytes()
                result=review(path,contract,pin)
                self.assertEqual(result["fields"],[{"name":"Option","status":status}])
                proc=subprocess.run([sys.executable,"-B","-m","examples.pdf_choice_flag_review",
                    str(path),str(contract),"--require-contract-sha256",pin],capture_output=True)
                self.assertEqual(proc.returncode,int(status!="matched"),proc.stderr)
                self.assertEqual(json.loads(proc.stdout),result)
                self.assertNotIn(b"Alpha",proc.stdout)
                self.assertEqual(path.read_bytes(),before)
            with self.assertRaises(ValueError):review(path,contract,"0"*64)
            self.assertEqual(contract.read_bytes(),raw)

    def test_typed_preparation_neither_coerces_nor_mutates(self):
        from pypdf.generic import NumberObject,FloatObject
        from examples.pdf_choice_flag_prepare import prepare
        from examples.pdf_choice_flag_prepare_replay import replay
        for v in (0,1,2,4,131072,2097152):
            coords=[1,2,3,4]
            original={"/Subtype":"/Widget","/FT":"/Ch","/T":"Option","/Rect":coords,"/Ff":v}
            for accepted in (v,NumberObject(v)):
                original["/Ff"]=accepted
                out=prepare(original,expected_name="Option",expected_flags=v)
                self.assertIsNot(original,out);self.assertIs(out["/Rect"],coords)
                self.assertIs(original["/Ff"],accepted)
                self.assertIs(type(out["/Ff"]),NumberObject)
                self.assertEqual(out["/Ff"],v)
            for rejected in (float(v),FloatObject(v),str(v),bool(v),None,v+1,-1,2**32):
                original["/Ff"]=rejected
                with self.assertRaises(ValueError):prepare(original,expected_name="Option",expected_flags=v)
                self.assertIs(original["/Ff"],rejected)
        original["/Ff"]=0
        for changed in ({"/Parent":None},{"/Kids":[]},{"/T":"Other"},{"/FT":"/Tx"},{"/Subtype":"/Link"}):
            with self.assertRaises(ValueError):prepare({**original,**changed},expected_name="Option",expected_flags=0)
        rows=replay()["rows"]
        self.assertEqual(len(rows),12)
        self.assertTrue(all(r["memory"]==r["reopened"]=="matched" and r["saved_flag_matched"]
                            for r in rows if r["mode"]=="prepared"))

    def test_stored_unsigned_boundaries_are_exact(self):
        from examples.pdf_choice_flag_replay import make
        from io import BytesIO
        from pypdf import PdfReader
        from pypdf.generic import NumberObject
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"form.pdf";c=root/"plan.json"
            cases=[(0,0,"matched"),(1,0,"different"),(2**31-1,2**31-1,"matched"),
                   (2**31,2**31,"matched"),(2**32-1,2**32-1,"matched"),
                   (2**32,0,"invalid_integer"),(2**32+1,1,"invalid_integer"),
                   (2**33,0,"invalid_integer"),(-1,0,"invalid_integer"),(-2**32,0,"invalid_integer")]
            for value,approved,status in cases:
                _,raw=make(value,"typed");p.write_bytes(raw)
                field=PdfReader(BytesIO(raw)).pages[0]["/Annots"][0].get_object()
                self.assertIs(type(field.raw_get("/Ff")),NumberObject)
                self.assertEqual(int(field.raw_get("/Ff")),value)
                plan=json.dumps({"Option":approved}).encode();c.write_bytes(plan)
                result=review(p,c,hashlib.sha256(plan).hexdigest())
                self.assertEqual(result["fields"][0]["status"],status)
                self.assertEqual(result["matched"],status=="matched")
                self.assertEqual(p.read_bytes(),raw);self.assertEqual(c.read_bytes(),plan)
