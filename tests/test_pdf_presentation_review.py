import hashlib,importlib.util,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject,DictionaryObject,NumberObject,FloatObject
from examples.pdf_presentation_review import compare

def fixture(advance,style,duration):
    w=PdfWriter();p=w.add_blank_page(width=180,height=120)
    if advance is not None:p[NameObject("/Dur")]=NumberObject(advance)
    if style is not None:p[NameObject("/Trans")]=DictionaryObject({NameObject("/S"):NameObject(style),NameObject("/D"):FloatObject(duration)})
    b=io.BytesIO();w.write(b);return b.getvalue()

class PresentationReviewTests(unittest.TestCase):
    def test_literal_timing_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="演示 timing ") as td:
            d=Path(td);a=d/"a.pdf";b=d/"b.pdf";raw=fixture(5,"/Dissolve",1.25);a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-B","-m","examples.pdf_presentation_review",str(a),str(b),"--approved-page","0","--delivered-page","0","--require-approved-sha256",pin]
            for advance,style,duration,changes,code in [(5,"/Dissolve",1.25,[],0),(6,"/Dissolve",1.25,["advance_duration"],1),(5,"/Dissolve",2,["transition"],1),(None,None,0,["advance_duration","transition"],1)]:
                b.write_bytes(fixture(advance,style,duration));r=compare(a,b,pin,0,0);self.assertEqual(r["changed"],changes)
                x=subprocess.run(cmd,capture_output=True);self.assertEqual(x.returncode,code,x.stderr)
                self.assertEqual(json.loads(x.stdout),r)
            self.assertEqual(a.read_bytes(),raw)
            with self.assertRaises(ValueError):compare(a,b,"0"*64,0,0)
    @unittest.skipUnless(importlib.util.find_spec("fitz"),"native independent renderer required")
    def test_native_transfer_replay(self):
        from examples.pdf_presentation_replay import run
        r=run();rows=r["cases"]
        self.assertEqual(len(rows),10)
        self.assertTrue(all(x["text_equal"] and x["pixels_equal"] for x in rows))
        self.assertTrue(all(x["matched"] for x in rows if x["route"]=="pypdf"))
        self.assertEqual(sum(x["matched"] for x in rows),6)
if __name__=="__main__":unittest.main()
