import hashlib,importlib.util,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject,NumberObject
from examples.pdf_view_layout_review import compare,inspect,FIELDS

def fixture(values):
    w=PdfWriter();w.add_blank_page(width=180,height=120)
    for k,v in values.items():w.root_object[NameObject(k)]=NameObject(v) if isinstance(v,str) else NumberObject(v)
    s=io.BytesIO();w.write(s);return s.getvalue()

class ViewerLayoutTest(unittest.TestCase):
    def test_all_declared_values_and_invalid_type(self):
        for key,values in FIELDS.items():
            for val in values:self.assertEqual(inspect(fixture({key:val})),{key:val})
            for val in ("/Unknown",1):
                with self.assertRaises(ValueError):inspect(fixture({key:val}))

    def test_explicit_default_missing_changed_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="查看 PDF ") as d:
            a,b=Path(d)/"approved.pdf",Path(d)/"delivered.pdf"
            raw=fixture({"/PageLayout":"/SinglePage"});a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-B","-m","examples.pdf_view_layout_review",str(a),str(b),"--require-approved-sha256",pin]
            for values,expected,code in [({"/PageLayout":"/SinglePage"},["same","same"],0),
                 ({},["missing","same"],1),({"/PageLayout":"/OneColumn"},["changed","same"],1),
                 ({"/PageLayout":"/SinglePage","/PageMode":"/UseNone"},["same","added"],1)]:
                b.write_bytes(fixture(values));r=compare(a,b,pin)
                self.assertEqual([x["status"] for x in r["fields"]],expected)
                q=subprocess.run(cmd,capture_output=True);self.assertEqual(q.returncode,code,q.stderr)
                self.assertEqual(json.loads(q.stdout),r)
            with self.assertRaises(ValueError):compare(a,b,"0"*64)
            self.assertEqual(a.read_bytes(),raw)

    @unittest.skipUnless(importlib.util.find_spec('fitz'),'optional independent native renderer required')
    def test_native_copy_routes(self):
        from examples.pdf_view_layout_replay import run
        rows=run()["cases"]
        self.assertEqual(len(rows),9)
        self.assertTrue(all(x["pixels_equal"] and x["text_equal"] for x in rows))
        self.assertEqual([x["matched"] for x in rows],[True,False,False]*3)
        self.assertTrue(all(x["states"]==(["same","same"] if x["route"]=="clone" else ["missing","missing"]) for x in rows))
if __name__=="__main__":unittest.main()
