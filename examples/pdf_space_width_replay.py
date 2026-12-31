"""Synthetic fixed-width PDF text extraction, independently measured glyph origins."""
import itertools,io,json
import hashlib
from pypdf import PdfReader,__version__
import pymupdf

def pdf(content):
    stream=content.encode("ascii")
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",
          b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
          b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
          b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream",
          b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    out=bytearray(b"%PDF-1.4\n");offsets=[]
    for i,obj in enumerate(objs,1):
        offsets.append(len(out));out+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    t=len(out);out+=f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()
    out+=b"".join(f"{v:010d} 00000 n \n".encode() for v in offsets)
    out+=f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{t}\n%%EOF\n".encode()
    return bytes(out)

def run():
    results=[]
    for spaces,gap in itertools.product([0,1,3,7],[0,4,8]):
        run=" ".join("ABCDEFGH"[:spaces+1]);advance=6*len(run)
        raw=pdf(f"BT /F1 10 Tf 72 700 Td ({run}) Tj {advance+gap} 0 Td (Z) Tj ET")
        with pymupdf.open(stream=raw,filetype="pdf") as doc:
            chars=[c for b in doc[0].get_text("rawdict")["blocks"] if b["type"]==0 for l in b["lines"] for s in l["spans"] for c in s["chars"]]
            end=next(c for c in chars if c["c"]==run[-1]);z=next(c for c in chars if c["c"]=="Z")
            observed_gap=round(z["origin"][0]-end["origin"][0]-6,3)
            assert observed_gap==gap,(observed_gap,gap)
            fitz_text=doc[0].get_text().strip().replace("\n"," ")
        expected=run+(" " if gap else "")+"Z"
        pin=hashlib.sha256(raw).hexdigest()
        for width in [None,250,400,600,800]:
            kwargs={} if width is None else {"space_width":width}
            actual=PdfReader(io.BytesIO(raw)).pages[0].extract_text(**kwargs)
            results.append({"pdf_sha256":pin,"spaces":spaces,"gap_pt":gap,"measured_gap_pt":observed_gap,"width":width,"expected":expected,"pypdf":actual,"mupdf":fitz_text,"match":actual==expected})
    return {"pypdf":__version__,"mupdf":pymupdf.VersionBind,"cases":results}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
