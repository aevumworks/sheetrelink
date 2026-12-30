import hashlib,io,json,unittest
from sheetrelink.pdf_comb_receipt import verify_file
try:
    import pymupdf,pypdf,reportlab
except ImportError:
    HAVE_DEPS=False
else:
    HAVE_DEPS=True

VALUE="WM0a7"
def fixture(size, pages=2):
    from reportlab.pdfgen import canvas
    from pypdf import PdfReader,PdfWriter
    b=io.BytesIO();c=canvas.Canvas(b,pagesize=(350,200))
    for i in range(pages-1):
        c.drawString(40,80,"Other page")
        c.showPage()
    c.drawString(42,88,"unrelated "+VALUE)
    c.acroForm.textfield(name="code",x=40,y=80,width=150,height=18,maxlen=5,fontSize=size,fieldFlags="comb")
    c.acroForm.textfield(name="other",x=40,y=30,width=150,height=18,fontSize=12)
    c.showPage();c.save()
    w=PdfWriter(clone_from=PdfReader(io.BytesIO(b.getvalue())))
    w.update_page_form_field_values(w.pages[-1],{"code":VALUE,"other":"OTHER"},auto_regenerate=False)
    out=io.BytesIO();w.write(out)
    return out.getvalue()

def verify(data, **overrides):
    plan={"profile":"isolated-ascii-geometry-v1","name":"code","expected":VALUE,"rect":[40,102,190,120],"cells":5,"page":1}
    plan.update(overrides)
    raw=json.dumps(plan).encode()
    return verify_file(data,raw,hashlib.sha256(raw).hexdigest())

@unittest.skipUnless(HAVE_DEPS,"PDF dependencies required")
class GeometryTests(unittest.TestCase):
    def test_isolation_and_mixed_glyphs(self):
        for size,matched in [(0,False),(12,True)]:
            result=verify(fixture(size))
            self.assertIs(result["matched"],matched)
            self.assertTrue(result["approved_value_matched"])
            self.assertTrue(result["glyph_identity_matched"])
            self.assertFalse(result["visibility_verified"])
            self.assertNotIn(VALUE,str(result))
    def test_wrong_approved_location_and_value(self):
        data=fixture(12)
        for args in ({"page":0},{"rect":[41,102,191,120]},{"name":"other"},{"cells":4},{"profile":"unknown"}):
            with self.assertRaises(ValueError):verify(data,**args)
        self.assertFalse(verify(data,expected="XM0a7")["matched"])
    def test_single_page(self):
        self.assertTrue(verify(fixture(12,1),page=0)["matched"])

if __name__=="__main__":unittest.main()
