"""Extract a pinned explicit PDF cell grid into a verified new literal JSON/CSV."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
from examples.pdf_table_export_receipt import load,review,sha,unique,refuse,MAX_PDF,MAX_JSON

MAX_GRID=1000

def enc(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf8")

def plan_grid(pdf,plan,pin):
    if type(plan) is not bytes or len(plan)>MAX_JSON or sha(plan)!=pin:
        raise ValueError("approved grid plan digest or budget")
    p=json.loads(plan,object_pairs_hook=unique,parse_constant=refuse)
    if (type(p) is not dict or set(p)!={"pdf_sha256","rows","page","boxes","trim"} or
        type(p["page"]) is not int or not 1<=p["page"]<=512 or p["trim"] not in ("ascii_edges","none")):
        raise ValueError("explicit grid, page and trim policy required")
    approved=enc({"pdf_sha256":p["pdf_sha256"],"rows":p["rows"]});a=load(approved)
    if len(pdf)>MAX_PDF or not pdf.startswith(b"%PDF-") or sha(pdf)!=a["pdf_sha256"]:
        raise ValueError("approved PDF bytes required")
    boxes=p["boxes"];rows=a["rows"]
    if type(boxes) is not list or len(boxes)!=len(rows) or len(rows)*len(rows[0])>MAX_GRID:
        raise ValueError("grid shape or budget")
    prior=[]
    for row in boxes:
        if type(row) is not list or len(row)!=len(rows[0]):raise ValueError("box grid shape")
        for box in row:
            if (type(box) is not list or len(box)!=4 or any(type(v) not in (int,float)
                or not math.isfinite(v) or not 0<=v<=100000 for v in box)
                or not (box[0]<box[2] and box[1]<box[3])):
                raise ValueError("ordinary cell rectangle required")
            for old in prior:
                if max(box[0],old[0])<min(box[2],old[2]) and max(box[1],old[1])<min(box[3],old[3]):
                    raise ValueError("overlapping cell rectangles")
            prior.append(box)
    return p,approved

def extract(pdf,plan,pin):
    p,approved=plan_grid(pdf,plan,pin)
    import pymupdf
    with pymupdf.open(stream=pdf,filetype="pdf") as doc:
        if doc.needs_pass or not 1<=p["page"]<=doc.page_count<=512:
            raise ValueError("page unavailable")
        page=doc[p["page"]-1];width,height=page.rect.width,page.rect.height
        target=(0,0,width,height)
        if page.rotation!=0 or any(any(abs(x-y)>0.001 for x,y in zip(rect,target))
                                    for rect in (page.rect,page.mediabox,page.cropbox)):
            raise ValueError("ordinary unrotated full media/crop page required")
        # All cells belong to the same immutable page. get_textbox uses
        # this exact default textpage when no explicit one is supplied.
        textpage=page.get_textpage()
        grid=[]
        for row in p["boxes"]:
            line=[]
            for box in row:
                if box[2]>width or box[3]>height:raise ValueError("cell outside page")
                value=page.get_textbox(pymupdf.Rect(*box),textpage=textpage)
                line.append(value.strip(" \t\r\n") if p["trim"]=="ascii_edges" else value)
            grid.append(line)
    data=enc({"pdf_sha256":sha(pdf),"rows":grid})
    r=review(pdf,approved,data,sha(approved))
    return data,r

def csv_bytes(rows):
    f=io.StringIO(newline="")
    csv.writer(f,lineterminator="\r\n").writerows(rows)
    return f.getvalue().encode("utf8")

def verify_output(pdf,plan,pin,raw,fmt):
    _,approved=plan_grid(pdf,plan,pin)
    if type(raw) is not bytes or not 0<len(raw)<=MAX_JSON:raise ValueError("output byte budget")
    if fmt=="csv":
        rows=list(csv.reader(io.StringIO(raw.decode("utf8"),newline=""),strict=True))
        # CSV alone has no embedded source identity. This is a comparison with
        # the separately pinned PDF/plan, not proof of export provenance.
        observed=enc({"pdf_sha256":sha(pdf),"rows":rows})
    elif fmt=="json":observed=raw
    else:raise ValueError("format")
    r=review(pdf,approved,observed,sha(approved))
    r.update({"grid_plan_sha256":pin,"output_sha256":sha(raw),"format":fmt,
              "publication_authorized":False})
    return r

def read(path,limit):
    with path.open("rb") as f:
        raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("byte budget")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("extract","verify"))
    p.add_argument("pdf",type=Path);p.add_argument("plan",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--format",choices=("json","csv"),required=True)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        pdf,plan=read(a.pdf,MAX_PDF),read(a.plan,MAX_JSON)
        if a.mode=="extract":
            raw,precheck=extract(pdf,plan,a.require_plan_sha256)
            if not precheck["matched"]:
                print(json.dumps({"matched":False,"different_cells":precheck["different_cells"],"candidate_created":False},sort_keys=True))
                return 1
            if a.format=="csv":raw=csv_bytes(load(raw)["rows"])
            r=verify_output(pdf,plan,a.require_plan_sha256,raw,a.format)
            if not r["matched"]:raise ValueError("prepublication review mismatch")
            # Only a newly named candidate is created, never the input or existing output.
            with a.output.open("xb") as f:f.write(raw)
            if read(a.output,MAX_JSON)!=raw:raise ValueError("candidate readback mismatch")
            r["candidate_created"]=True
        else:
            r=verify_output(pdf,plan,a.require_plan_sha256,read(a.output,MAX_JSON),a.format)
    except (ValueError,OSError,TypeError,UnicodeError,RecursionError,RuntimeError,ImportError,OverflowError,csv.Error):
        p.exit(2,"grid evidence unavailable; inspect any newly created output\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
