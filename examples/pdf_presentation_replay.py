"""Native static PDF page comparisons after two transfer methods."""
import hashlib,json,tempfile
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject,DictionaryObject,NumberObject,FloatObject
from examples.pdf_presentation_review import compare

def run():
    import fitz,pypdf
    rows=[]
    with tempfile.TemporaryDirectory(prefix="presentation-replay-") as td:
        d=Path(td);base=d/"base.pdf";doc=fitz.open();pg=doc.new_page(width=180,height=120);pg.insert_text((12,40),"Page 1");doc.save(base);doc.close()
        for label,advance,style,duration,direction in [
            ("none",None,None,None,None),("advance",5,None,None,None),("dissolve",None,"/Dissolve",1.25,None),
            ("both",8,"/Dissolve",2,None),("wipe",3,"/Wipe",0.5,90)]:
            a=d/"source.pdf";w=PdfWriter();w.append(base);p=w.pages[0]
            if advance is not None:p[NameObject("/Dur")]=NumberObject(advance)
            if style is not None:
                trans=DictionaryObject({NameObject("/S"):NameObject(style),NameObject("/D"):FloatObject(duration)})
                if direction is not None:trans[NameObject("/Di")]=NumberObject(direction)
                p[NameObject("/Trans")]=trans
            w.write(a);pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for route in ("pypdf","pymupdf"):
                b=d/(route+".pdf")
                if route=="pypdf":
                    w=PdfWriter();w.append(a);w.write(b)
                else:
                    with fitz.open(a) as src,fitz.open() as dst:dst.insert_pdf(src);dst.save(b)
                r=compare(a,b,pin,0,0)
                with fitz.open(a) as src,fitz.open(b) as dst:
                    p,q=src[0],dst[0]
                    text=p.get_text()==q.get_text();pixels=p.get_pixmap().samples==q.get_pixmap().samples
                rows.append({"case":label,"route":route,"matched":r["matches"],"changed":r["changed"],"text_equal":text,"pixels_equal":pixels})
    return {"pypdf":pypdf.__version__,"pymupdf":fitz.VersionBind,"cases":rows}
if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True))
