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
