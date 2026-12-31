"""Compare actual plain text extraction against independently approved page text."""
import argparse
import hashlib
import io
import json
from pathlib import Path

MAX_PDF=32*1024*1024
MAX_PLAN=2*1024*1024
MAX_TEXT=1_000_000

def sha(raw):return hashlib.sha256(raw).hexdigest()

def load(raw,pin):
    if len(raw)>MAX_PLAN or sha(raw)!=pin:raise ValueError("approved plan pin or extent")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate plan key")
            out[k]=v
        return out
    p=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if (type(p) is not dict or set(p)!={"pdf_sha256","pages"} or type(p["pdf_sha256"]) is not str
        or len(p["pdf_sha256"])!=64 or any(c not in "0123456789abcdef" for c in p["pdf_sha256"])
        or type(p["pages"]) is not list or not 1<=len(p["pages"])<=128):raise ValueError("plan fields")
    seen=set()
    for row in p["pages"]:
        if type(row) is not dict or set(row)!={"page","space_width","expected"}:raise ValueError("page fields")
        no,width,value=(row[k] for k in ("page","space_width","expected"))
        if (type(no) is not int or not 1<=no<=512 or (width is not None and (type(width) is not int or not 1<=width<=2000))
            or type(value) is not str or len(value)>MAX_TEXT or (no,width) in seen):
            raise ValueError("unsupported or duplicate page configuration")
        seen.add((no,width))
    return p

def line_end(text):
    # One reader appends a terminal newline. Preserve all internal whitespace,
    # leading/trailing spaces and repeated terminal newlines beyond one.
    text=text.replace("\r\n","\n")
    return text[:-1] if text.endswith("\n") else text

def review(pdf,plan,pin):
    p=load(plan,pin)
    if not 0<len(pdf)<=MAX_PDF or sha(pdf)!=p["pdf_sha256"]:raise ValueError("PDF pin or extent")
    from pypdf import PdfReader, __version__
    from pypdf.errors import PyPdfError
    import pymupdf
    try:reader=PdfReader(io.BytesIO(pdf),strict=True)
    except PyPdfError as exc:raise ValueError('PDF parser unavailable') from exc
    if reader.is_encrypted or not 1<=len(reader.pages)<=512:raise ValueError("PDF unavailable")
    rows=[]
    with pymupdf.open(stream=pdf,filetype="pdf") as mu:
        if mu.needs_pass or len(mu)!=len(reader.pages):raise ValueError("reader page count disagreement")
        for row in p["pages"]:
            k=row["page"]-1;width=row["space_width"]
            if k>=len(reader.pages):raise ValueError("requested page missing")
            opts={} if width is None else {"space_width":width}
            try:a=reader.pages[k].extract_text(**opts)
            except PyPdfError as exc:raise ValueError('text extraction unavailable') from exc
            b=mu[k].get_text(sort=False)
            e=row["expected"]
            if max(len(a),len(b))>MAX_TEXT:raise ValueError("text budget")
            a,b,e=map(line_end,(a,b,e))
            rows.append({"page":k+1,"space_width":width,"pypdf_matches":a==e,
                         "mupdf_matches":b==e,"readers_agree":a==b})
    return {"matched":all(r["pypdf_matches"] and r["mupdf_matches"] for r in rows),
            "pdf_sha256":p["pdf_sha256"],"plan_sha256":pin,"pages":rows,
            "pypdf_version":__version__,"mupdf_version":pymupdf.VersionBind}

def read(path,limit):
    with path.open("rb") as f:return f.read(limit+1)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf",type=Path);ap.add_argument("plan",type=Path)
    ap.add_argument("--require-plan-sha256",required=True);a=ap.parse_args()
    try:r=review(read(a.pdf,MAX_PDF),read(a.plan,MAX_PLAN),a.require_plan_sha256)
    except (ValueError,OSError,TypeError,RuntimeError,ImportError,RecursionError,OverflowError):ap.exit(2,"extraction evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
