"""Independent local copy experiment: catalog behavior differs despite equal page pixels."""
import hashlib,io,json,tempfile
from pathlib import Path
import fitz
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject
from examples.pdf_view_layout_review import compare

def fixture(layout,mode):
    with fitz.open() as d:
        p=d.new_page(width=180,height=120);p.insert_text((15,50),"Synthetic booklet")
        raw=d.tobytes()
    w=PdfWriter(clone_from=io.BytesIO(raw))
    for k,v in (("/PageLayout",layout),("/PageMode",mode)):
        w.root_object[NameObject(k)]=NameObject(v)
    b=io.BytesIO();w.write(b);return b.getvalue()

def run():
    rows=[]
    with tempfile.TemporaryDirectory(prefix="PDF viewer ") as td:
        a,b=Path(td)/"approved.pdf",Path(td)/"delivered.pdf"
        for layout,mode in (("/TwoPageLeft","/UseOutlines"),("/OneColumn","/UseThumbs"),("/SinglePage","/FullScreen")):
            raw=fixture(layout,mode);a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for route in ("clone","add_page","insert_pdf"):
                if route=="insert_pdf":
                    with fitz.open(stream=raw,filetype="pdf") as src,fitz.open() as dest:
                        dest.insert_pdf(src);out=dest.tobytes()
                else:
                    if route=="clone":w=PdfWriter(clone_from=io.BytesIO(raw))
                    else:
                        r=PdfReader(io.BytesIO(raw));w=PdfWriter();w.add_page(r.pages[0])
                    stream=io.BytesIO();w.write(stream);out=stream.getvalue()
                b.write_bytes(out)
                with fitz.open(stream=raw,filetype="pdf") as src,fitz.open(stream=out,filetype="pdf") as dest:
                    text_equal=src[0].get_text()==dest[0].get_text()
                    pixels_equal=src[0].get_pixmap().samples==dest[0].get_pixmap().samples
                r=compare(a,b,pin)
                rows.append({"layout":layout,"mode":mode,"route":route,"matched":r["matches"],"states":[x["status"] for x in r["fields"]],"text_equal":text_equal,"pixels_equal":pixels_equal})
            assert a.read_bytes()==raw
    return {"cases":rows,"viewer_behavior_checked":False}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
