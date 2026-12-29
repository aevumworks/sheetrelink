"""Check literal PDF table export cells against an independently approved grid."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_PDF=32*1024*1024
MAX_JSON=2*1024*1024
MAX_CELLS=10000

def sha(raw):return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def refuse(_):raise ValueError("non-JSON constant")

def load(raw):
    if type(raw) is not bytes or not 0<len(raw)<=MAX_JSON:raise ValueError("bounded JSON required")
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=refuse)
    if (type(obj) is not dict or set(obj)!={"pdf_sha256","rows"} or type(obj["pdf_sha256"]) is not str
        or not re.fullmatch("[0-9a-f]{64}",obj["pdf_sha256"]) or type(obj["rows"]) is not list or not 0<len(obj["rows"])<=MAX_CELLS):
        raise ValueError("explicit source identity and rows required")
    rows=obj["rows"]
    if type(rows[0]) is not list or not rows[0]:raise ValueError("nonempty grid")
    width=len(rows[0])
    if width*len(rows)>MAX_CELLS:raise ValueError("cell budget")
    if any(type(r) is not list or len(r)!=width or any(type(v) is not str or len(v)>8192 for v in r) for r in rows):
        raise ValueError("rectangular literal Unicode grid required")
    for row in rows:
        for value in row:value.encode("utf8") # reject unpaired surrogate escapes
    return obj

def review(pdf,approved,observed,pin):
    if type(pdf) is not bytes or not 0<len(pdf)<=MAX_PDF or not pdf.startswith(b"%PDF-"):
        raise ValueError("bounded PDF bytes required")
    if sha(approved)!=pin:raise ValueError("approved plan digest")
    a,b=load(approved),load(observed);source=sha(pdf)
    if source!=a["pdf_sha256"]:raise ValueError("approved PDF source digest mismatch")
    av,bv=a["rows"],b["rows"]
    same_shape=(len(av),len(av[0]))==(len(bv),len(bv[0]))
    changed=[{"row":i+1,"column":j+1} for i,(x,y) in enumerate(zip(av,bv))
             for j,(u,v) in enumerate(zip(x,y)) if u!=v]
    matched=same_shape and not changed and b["pdf_sha256"]==source
    return {"matched":matched,"source_matched":b["pdf_sha256"]==source,"shape_matched":same_shape,
            "different_cells":changed,"approved_pdf_sha256":source,"approved_plan_sha256":pin,
            "observed_sha256":sha(observed),"approved_shape":[len(av),len(av[0])],"observed_shape":[len(bv),len(bv[0])]}

def read(path,limit):
    with path.open("rb") as f:return f.read(limit+1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("pdf","approved","observed"):p.add_argument(k,type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.pdf,MAX_PDF),read(a.approved,MAX_JSON),read(a.observed,MAX_JSON),a.require_approved_sha256)
    except (OSError,ValueError,UnicodeError,RecursionError,TypeError):p.exit(2,"literal table evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
