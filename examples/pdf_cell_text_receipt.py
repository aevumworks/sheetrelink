"""Two-reader check of explicitly approved, axis-aligned numeric PDF cells."""
import argparse
from contextlib import closing
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
import re

MAX_PDF=32*1024*1024
MAX_PLAN=256*1024
MAX_CELLS=1000
SCHEMA="sheetrelink.numeric-cell-text.v1"


def sha(raw):return hashlib.sha256(raw).hexdigest()


def load(plan,pin):
    if len(plan)>MAX_PLAN or sha(plan)!=pin:raise ValueError("approved plan pin/extent")
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate member")
            d[k]=v
        return d
    obj=json.loads(plan.decode("utf8"),object_pairs_hook=unique)
    if (type(obj) is not dict or set(obj)!={"schema","cells"} or obj["schema"]!=SCHEMA
            or type(obj["cells"]) is not list or not 1<=len(obj["cells"])<=MAX_CELLS):
        raise ValueError("cell plan schema")
    seen=set();by_page={}
    for cell in obj["cells"]:
        if type(cell) is not dict or set(cell)!={"id","page","box","expected"}:
            raise ValueError("cell fields")
        i,p,b,e=[cell[k] for k in ("id","page","box","expected")]
        if (type(i) is not str or not re.fullmatch("[A-Za-z0-9_-]{1,128}",i) or i in seen
            or type(p) is not int or not 1<=p<=512 or type(b) is not list or len(b)!=4
            or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=100000 for x in b)
            or not (b[0]<b[2] and b[1]<b[3])
            or type(e) is not str or not re.fullmatch(r"[+-]?[0-9][0-9,.]{0,63}",e)):
            raise ValueError("numeric cell contract")
        seen.add(i)
        for other in by_page.setdefault(p,[]):
            if max(b[0],other[0])<min(b[2],other[2]) and max(b[1],other[1])<min(b[3],other[3]):
                raise ValueError("overlapping cells")
        by_page[p].append(b)
    return obj["cells"]


def same_box(a,b):
    return len(a)==len(b)==4 and all(abs(x-y)<=0.001 for x,y in zip(a,b))


def review(pdf,plan,pin):
    cells=load(plan,pin)
    if len(pdf)>MAX_PDF:raise ValueError("PDF byte budget")
    import pymupdf
    import pypdfium2 as pdfium
    results=[]
    with pymupdf.open(stream=pdf,filetype="pdf") as mu, pdfium.PdfDocument(pdf) as fi:
        if mu.needs_pass or mu.page_count!=len(fi) or not 1<=mu.page_count<=512:
            raise ValueError("document extent or reader disagreement")
        # Consecutive cells on one declared page share reader text pages.
        # Keep original order and only one native page/textpage pair open;
        # a return to an earlier page starts a new group.
        for page_number,group in groupby(enumerate(cells),key=lambda pair:pair[1]["page"]):
            index=page_number-1
            if index>=mu.page_count:raise ValueError("missing declared page")
            m=mu[index]
            with closing(fi[index]) as f:
                w,h=f.get_size();target=(0,0,w,h)
                if (m.rotation!=0 or f.get_rotation()!=0 or not same_box(tuple(m.rect),target)
                    or not same_box(tuple(m.mediabox),target) or not same_box(tuple(m.cropbox),target)
                    or not same_box(f.get_mediabox(),target) or not same_box(f.get_cropbox(),target)):
                    raise ValueError("ordinary unrotated full media/crop page required")
                primary=m.get_textpage()
                with closing(f.get_textpage()) as t:
                    for ordinal,cell in group:
                        x0,y0,x1,y1=cell["box"]
                        if x1>w or y1>h:raise ValueError("cell outside page")
                        a=m.get_textbox(pymupdf.Rect(x0,y0,x1,y1),textpage=primary).strip(" \t\r\n")
                        b=t.get_text_bounded(x0,h-y1,x1,h-y0,errors="strict").strip(" \t\r\n")
                        if a!=b:status="reader_disagreement"
                        elif a!=cell["expected"]:status="different"
                        else:status="matched"
                        results.append({"approved_cell_ordinal":ordinal,"status":status})
                del primary
    unavailable=any(r["status"]=="reader_disagreement" for r in results)
    matched=all(r["status"]=="matched" for r in results)
    return {"matched":None if unavailable else matched,"pdf_sha256":sha(pdf),"plan_sha256":pin,"cells":results}


def read(p,limit):
    with p.open("rb") as f:return f.read(limit+1)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("pdf",type=Path);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.pdf,MAX_PDF),read(a.plan,MAX_PLAN),a.require_plan_sha256)
    except (OSError,ValueError,TypeError,RuntimeError,ImportError,RecursionError,OverflowError):p.exit(2,"numeric-cell evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return 2 if r["matched"] is None else int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
