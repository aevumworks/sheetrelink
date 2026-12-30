"""Generate and independently check 72 synthetic comb appearances per pypdf version."""
from io import BytesIO
import hashlib,json,sys
from pathlib import Path
from reportlab.pdfgen import canvas
from pypdf import PdfReader,PdfWriter
import pypdf,pymupdf
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sheetrelink.pdf_comb_receipt import verify_file

def main():
    counts={"auto":{"matched":0,"rejected":0},"fixed":{"matched":0,"rejected":0}}
    for n in (3,5,8):
        for width in (72,150,240):
            for height in (18,30):
                for mode in ("auto","fixed"):
                    size=0 if mode=="auto" else min(12,width/n-2)
                    for source in ("12345678","WMiX0a7b"):
                        value=source[:n]
                        b=BytesIO();c=canvas.Canvas(b,pagesize=(350,200))
                        c.acroForm.textfield(name="code",x=40,y=80,width=width,height=height,maxlen=n,fontSize=size,fieldFlags="comb")
                        c.drawString(48,90,"unrelated page text");c.showPage();c.save()
                        writer=PdfWriter(clone_from=PdfReader(BytesIO(b.getvalue())))
                        writer.update_page_form_field_values(writer.pages[0],{"code":value},auto_regenerate=False)
                        out=BytesIO();writer.write(out)
                        plan=json.dumps({"profile":"isolated-ascii-geometry-v1","name":"code","expected":value,"rect":[40,120-height,40+width,120],"cells":n,"page":0}).encode()
                        receipt=verify_file(out.getvalue(),plan,hashlib.sha256(plan).hexdigest())
                        assert receipt["approved_value_matched"] and receipt["glyph_identity_matched"],receipt
                        assert not receipt["visibility_verified"],receipt
                        assert receipt["matched"]==(mode=="fixed"),(n,width,height,mode,source,receipt)
                        counts[mode]["matched" if receipt["matched"] else "rejected"]+=1
    print(json.dumps({"pypdf":pypdf.__version__,"pymupdf":pymupdf.VersionBind,"counts":counts},sort_keys=True))
if __name__=="__main__":main()
