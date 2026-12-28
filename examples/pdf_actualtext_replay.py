"""Original marked-content fixtures, no actual document or external PDF."""
import io,hashlib,json
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject,TextStringObject
import pymupdf
from .pdf_actualtext_receipt import review

def create(kind,text):
    w=PdfWriter();page=w.add_blank_page(300,100)
    n=NameObject;D=DictionaryObject
    font=D({n("/Type"):n("/Font"),n("/Subtype"):n("/Type1"),n("/BaseFont"):n("/Helvetica")})
    resources=D({n("/Font"):D({n("/F1"):w._add_object(font)})})
    if kind=="named":
        resources[n("/Properties")]=D({n("/Alias"):D({n("/ActualText"):TextStringObject(text)})})
        prefix=b"/Span /Alias BDC\n"
    elif kind=="inline":
        prefix=b"/Span << /ActualText <"+(b"\xfe\xff"+text.encode("utf-16-be")).hex().encode()+b"> >> BDC\n"
    elif kind=="missing_end":prefix=b"/Span << /ActualText (TEST) >> BDC\n"
    elif kind=="missing_named":prefix=b"/Span /Missing BDC\n"
    else:prefix=b""
    page[n("/Resources")]=resources
    content=DecodedStreamObject();content.set_data(prefix+b"BT /F1 22 Tf 40 50 Td (VISIBLE TOKEN) Tj ET\n"+(b"EMC\n" if prefix and kind!="missing_end" else b""))
    page[n("/Contents")]=w._add_object(content)
    out=io.BytesIO();w.write(out);return out.getvalue()

def replay():
    approved=create("inline","APPROVED");pin=hashlib.sha256(approved).hexdigest();rows=[]
    with pymupdf.open(stream=approved,filetype="pdf") as doc:
        pixels=doc[0].get_pixmap(alpha=False).samples
    for name,kind,text in [('none','none',''),('approved','inline','APPROVED'),('changed','inline','WRONG'),('named','named','APPROVED'),('unicode','inline','精确编号')]:
        b=create(kind,text)
        with pymupdf.open(stream=b,filetype="pdf") as doc:
            same=doc[0].get_pixmap(alpha=False).samples==pixels
            mu=doc[0].get_text().strip()
        pu=PdfReader(io.BytesIO(b)).pages[0].extract_text().strip()
        result=review(approved,b,pin)
        rows.append({"case":name,"same_rendered_pixels":same,"pymupdf":mu,"pypdf":pu,"declaration_match":result["matched"]})
    assert all(r["same_rendered_pixels"] for r in rows)
    assert [r["declaration_match"] for r in rows]==[False,True,False,True,False]
    return {"pymupdf":pymupdf.__version__,"pypdf":__import__("pypdf").__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),ensure_ascii=True,indent=2,sort_keys=True))
