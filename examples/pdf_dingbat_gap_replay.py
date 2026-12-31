import io,json,itertools
from decimal import Decimal
from collections import defaultdict
import pypdf,fitz
from examples.pdf_extracted_text_review import review, sha
from reportlab.pdfbase import _fontdata
from reportlab.pdfbase.rl_codecs import RL_Codecs
RL_Codecs.register()
CODES=(33,34,35,42,53,70,75,90,100,120,161,200)
FONT=fitz.Font(fontname="zadb")
def synthetic_pdf(code,size,gap,declared,unicode_map=False,literal_space=False):
    glyph=bytes([code]).decode("zapfdingbats")
    width=_fontdata.widthsByFontGlyph["ZapfDingbats"][_fontdata.encodings["ZapfDingbatsEncoding"][code]]
    if abs(FONT.glyph_advance(ord(glyph))*1000-width)>=.001:raise ValueError("independent font metrics disagree")
    x=Decimal(36)+Decimal(width*size)/1000+Decimal(gap)
    explicit=literal_space and gap>0
    word_x=x-(Decimal(278*size)/1000 if explicit else 0)
    word=" Violet" if explicit else "Violet"
    content=f"BT /Mark {size} Tf 36 150 Td <{code:02x}> Tj ET\nBT /Word {size} Tf {word_x} 150 Td ({word}) Tj ET\n"
    extra=f" /FirstChar {code} /LastChar {code} /Widths [{width}]" if declared else ""
    if unicode_map:extra+=" /ToUnicode 7 0 R"
    objects=[
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /Mark 5 0 R /Word 6 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content.encode('ascii'))} >>\nstream\n{content}endstream".encode(),
        f"<< /Type /Font /Subtype /Type1 /BaseFont /ZapfDingbats{extra} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    if unicode_map:
        cmap=("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
              "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
              "/CMapName /MarkerUnicode def\n/CMapType 2 def\n"
              "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
              f"1 beginbfchar\n<{code:02X}> <{glyph.encode('utf-16-be').hex().upper()}>\nendbfchar\n"
              "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n").encode("ascii")
        objects.append(f"<< /Length {len(cmap)} >>\nstream\n".encode()+cmap+b"endstream")
    raw=bytearray(b"%PDF-1.4\n")
    offsets=[]
    for i,o in enumerate(objects,1):
        offsets.append(len(raw));raw+=f"{i} 0 obj\n".encode()+o+b"\nendobj\n"
    xref=len(raw);raw+=f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    for n in offsets:raw+=f"{n:010d} 00000 n \n".encode()
    raw+=f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(raw),glyph,width,float(x)

def run():
    stats=defaultdict(lambda:dict(calls=0,wrong=0,geometry_wrong=0,wrong_glyph=0,dual_receipt_rejected=0,mupdf_text_wrong=0))
    examples=[]; controls=[]
    for code,size,gap,declared in itertools.product(CODES,(10,18),(0,6,12),(False,True)):
        raw,glyph,width,x=synthetic_pdf(code,size,gap,declared)
        want=glyph+(" " if gap else "")+"Violet"
        actual=pypdf.PdfReader(io.BytesIO(raw)).pages[0].extract_text()
        doc=fitz.open(stream=raw,filetype="pdf")
        trace=doc[0].get_texttrace()
        geometry=(len(trace)==2 and len(trace[0]["chars"])==1 and len(trace[1]["chars"])==6
                  and trace[0]["chars"][0][1]==FONT.has_glyph(ord(glyph))
                  and abs(trace[0]["chars"][0][2][0]-36)<.0001
                  and abs(trace[0]["chars"][0][3][2]-(36+width*size/1000))<.0001
                  and trace[1]["chars"][0][0]==ord("V")
                  and abs(trace[1]["chars"][0][2][0]-x)<.0001)
        raw_mupdf_text=doc[0].get_text(sort=False)
        doc.close()
        key=("declared" if declared else "bare")+f"/gap{gap}"
        s=stats[key];s['calls']+=1;s['wrong']+=actual!=want;s['wrong_glyph']+=not actual.startswith(glyph);s['geometry_wrong']+=not geometry
        approved=json.dumps({"pdf_sha256":sha(raw),"pages":[{"page":1,"space_width":None,"expected":want}]},sort_keys=True,ensure_ascii=False).encode("utf-8")
        result=review(raw,approved,sha(approved))
        if result["pages"][0]["pypdf_matches"]!=(actual==want):raise ValueError("text receipt mismatch")
        s["dual_receipt_rejected"]+=not result["matched"]
        s["mupdf_text_wrong"]+=not result["pages"][0]["mupdf_matches"]
        if code==70 and size==10:
            controls.append(dict(code=code,gap=gap,declared=declared,expected=want,pypdf_text=actual,
                                 mupdf_text=raw_mupdf_text,geometry=geometry))
        if actual!=want and len(examples)<12:examples.append(dict(code=code,glyph=glyph,width=width,size=size,gap=gap,declared=declared,expected=want,actual=actual,origin=x,geometry=geometry))
    return dict(pypdf=pypdf.__version__,mupdf=fitz.VersionBind,counts=dict(stats),examples=examples,controls=controls)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2,ensure_ascii=False))
