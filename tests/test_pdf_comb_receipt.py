import hashlib,importlib.util,json,runpy,subprocess,sys,tempfile,unittest
from pathlib import Path
from io import BytesIO
from sheetrelink.pdf_comb_receipt import review,verify_file

ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("fitz","pypdf","reportlab")),"optional native PDF tools")
class CombReceiptTests(unittest.TestCase):
    def test_native_saved_and_policy(self):
        fixture=runpy.run_path(str(ROOT/"examples/pdf-comb-replay.py"))["fixture"]
        good,_=fixture(5,150,12);bad,_=fixture(5,150,0)
        plan=json.dumps({"name":"code","expected":"12345","rect":[40,74,190,92],"cells":5}).encode()
        pin=hashlib.sha256(plan).hexdigest()
        self.assertTrue(verify_file(good,plan,pin)["matched"])
        self.assertFalse(verify_file(bad,plan,pin)["matched"])
        self.assertNotIn("extracted_digits",verify_file(good,plan,pin))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"approved.json";p.write_bytes(plan);pdf=Path(d)/"delivered.pdf"
            for data,key,exitcode in ((good,pin,0),(bad,pin,1),(good,"0"*64,2),(b"bad",pin,2)):
                pdf.write_bytes(data)
                r=subprocess.run([sys.executable,"-B","-m","sheetrelink.pdf_comb_receipt",str(pdf),str(p),"--require-approved-sha256",key],cwd=ROOT,capture_output=True)
                self.assertEqual(r.returncode,exitcode,r.stderr)
                self.assertEqual(pdf.read_bytes(),data);self.assertEqual(p.read_bytes(),plan)
    def test_large_actual_form_all_cells(self):
        from reportlab.pdfgen import canvas
        from pypdf import PdfReader,PdfWriter
        b=BytesIO();c=canvas.Canvas(b,pagesize=(1500,600))
        c.drawString(40,560,"Synthetic field")
        c.acroForm.textfield(name="code",x=40,y=100,width=1200,height=250,
                             maxlen=8,fontSize=12,fieldFlags="comb")
        c.save()
        w=PdfWriter(clone_from=PdfReader(BytesIO(b.getvalue())))
        w.update_page_form_field_values(w.pages[0],{"code":"12345678"},auto_regenerate=False)
        out=BytesIO();w.write(out)
        r=review(out.getvalue(),"code","12345678",(40,250,1240,500),8)
        self.assertEqual(r,{"matched":True,"stored_value_matches":True,
                            "correct_cells":8,"cells":8,"extracted_digits":"12345678","ink_cells":8})

    def test_background_digits_cannot_supply_widget_ink(self):
        from reportlab.pdfgen import canvas
        from pypdf import PdfReader,PdfWriter

        b=BytesIO();c=canvas.Canvas(b,pagesize=(612,792));c.setFont("Helvetica",12)
        # These are page text, not widget appearance content.
        for i,digit in enumerate("12345"):c.drawCentredString(55+30*i,704.692,digit)
        c.acroForm.textfield(name="code",x=40,y=700,width=150,height=18,maxlen=5,fontSize=12,fieldFlags="comb")
        c.save();w=PdfWriter(clone_from=PdfReader(BytesIO(b.getvalue())))
        w.update_page_form_field_values(w.pages[0],{"code":"12345"},auto_regenerate=False)
        widget=w.pages[0]["/Annots"][0].get_object()
        appearance=widget["/AP"]["/N"].get_object()
        # Replace appearance content by an empty stream, preserving the form metadata.
        appearance.set_data(b"")
        out=BytesIO();w.write(out)
        r=review(out.getvalue(),"code","12345",(40,74,190,92),5)
        self.assertTrue(r["stored_value_matches"])
        self.assertFalse(r["matched"])
        self.assertEqual(r["correct_cells"],5)
        self.assertEqual(r["ink_cells"],0)


class InkComparisonTests(unittest.TestCase):
    def test_row_skip_and_exact_cell_oracle(self):
        import random
        from sheetrelink.pdf_comb_receipt import _ink_cells
        rng=random.Random(441)
        for width,height,channels in ((0,1,3),(1,0,3),(1,1,3),(13,7,3),(31,19,4)):
            for cells in (1,3,8):
                for raster_x,x0,step in ((0,0,1.5),(7,3.2,1.7),(-8,-2.5,0.75)):
                    for mode in ("same","sparse","dense"):
                        bare=bytes(rng.randrange(256) for _ in range(width*height*channels))
                        pixels=bytearray(bare)
                        if mode!="same":
                            for k in range(0,len(pixels),channels):
                                if mode=="dense" or rng.randrange(7)==0:
                                    pixels[k:k+3]=bytes([rng.choice((0,99,100,255))]*3)
                        expected=[False]*cells
                        for row in range(height):
                            for col in range(width):
                                offset=(row*width+col)*channels
                                if max(pixels[offset:offset+3])<100 and max(bare[offset:offset+3])>=100:
                                    i=int(((raster_x+col+.5)/2-x0)/step)
                                    if 0<=i<cells:expected[i]=True
                        self.assertEqual(_ink_cells(bytes(pixels),bare,width,height,channels,
                                                    raster_x,x0,step,cells),expected)
