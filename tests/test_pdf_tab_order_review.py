import hashlib,io,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject
from reportlab.pdfgen.canvas import Canvas
from examples.pdf_tab_order_review import compare

def fixture(tabs='/R',direction='/L2R',with_widget=True):
    b=io.BytesIO();c=Canvas(b,pagesize=(300,300));c.drawString(20,270,'Fixture')
    if with_widget:c.acroForm.textfield(name='one',x=20,y=200,width=80,height=20)
    c.showPage();c.save()
    w=PdfWriter(clone_from=PdfReader(io.BytesIO(b.getvalue())))
    if tabs is not None:w.pages[0][NameObject('/Tabs')]=NameObject(tabs)
    if direction is not None:w.root_object[NameObject('/ViewerPreferences')]=DictionaryObject({NameObject('/Direction'):NameObject(direction)})
    o=io.BytesIO();w.write(o);return o.getvalue()

class TabReview(unittest.TestCase):
    def test_literal_scope_cli_and_pin(self):
        with tempfile.TemporaryDirectory(prefix='键盘 tab ') as td:
            p=Path(td);a=p/'a.pdf';b=p/'b.pdf';raw=fixture();a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            args=[sys.executable,'-B','-m','examples.pdf_tab_order_review',str(a),str(b),'--approved-page','0','--delivered-page','0','--require-approved-sha256',pin]
            for tabs,direction,changed,code in [('/R','/L2R',[],0),('/C','/L2R',['tabs'],1),('/R',None,['direction'],1),(None,None,['tabs','direction'],1)]:
                b.write_bytes(fixture(tabs,direction));r=compare(a,b,pin,0,0);self.assertEqual(r['changed'],changed)
                x=subprocess.run(args,capture_output=True);self.assertEqual(x.returncode,code,x.stderr);self.assertEqual(json.loads(x.stdout),r)
            b.write_bytes(fixture('/R','/L2R',False));self.assertEqual(compare(a,b,pin,0,0)['changed'],['annotation_count'])
            b.write_bytes(fixture('/unknown','/L2R'));self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),raw)
            with self.assertRaises(ValueError):compare(a,b,'0'*64,0,0)
    @unittest.skipUnless(importlib.util.find_spec('pymupdf'),'native independent reader required')
    def test_native_replay(self):
        from examples.pdf_tab_order_replay import run
        r=run();self.assertEqual(r,json.loads(Path('examples/pdf-tab-order-observed.json').read_text()))
        rows=r['cases'];self.assertEqual(len(rows),24);self.assertEqual(sum(x['matched'] for x in rows),8)
        self.assertTrue(all(x['pixels_equal'] and x['text_equal'] and x['widgets_equal'] for x in rows))
if __name__=='__main__':unittest.main()
