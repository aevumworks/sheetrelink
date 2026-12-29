from io import BytesIO
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reportlab.pdfgen import canvas
from reportlab import Version
from pypdf import PdfReader,PdfWriter,__version__
from sheetrelink.pdf_comb_receipt import review
import fitz
def fixture(cells,width,font):
    b=BytesIO();c=canvas.Canvas(b,pagesize=(612,792));c.drawString(40,760,"Comb field below")
    c.acroForm.textfield(name="code",x=40,y=700,width=width,height=18,maxlen=cells,fontSize=font,fieldFlags="comb");c.save()
    w=PdfWriter(clone_from=PdfReader(BytesIO(b.getvalue())));digits="123456789"[:cells]
    w.update_page_form_field_values(w.pages[0],{"code":digits},auto_regenerate=False)
    out=BytesIO();w.write(out);return out.getvalue(),digits
def replay():
    cases=[]
    for n in (3,5,8):
        for width in (80,120,150):
            for font in (0,12):
                data,digits=fixture(n,width,font)
                cases.append({"width":width,"font":font,**review(data,"code",digits,(40,74,40+width,92),n)})
    return {"pypdf":__version__,"pymupdf":fitz.VersionBind,"reportlab":Version,"cases":cases}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
