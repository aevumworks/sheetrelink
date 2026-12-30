"""Compare explicit PDF initial page layout and display mode declarations."""
import argparse,hashlib,json,re
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import NameObject
from examples.pdf_catalog_language_review import read

FIELDS={
    "/PageLayout":("/SinglePage","/OneColumn","/TwoColumnLeft","/TwoColumnRight","/TwoPageLeft","/TwoPageRight"),
    "/PageMode":("/UseNone","/UseOutlines","/UseThumbs","/FullScreen","/UseOC","/UseAttachments"),
}

def inspect(raw):
    r=PdfReader(BytesIO(raw),strict=True)
    if r.is_encrypted or not 1<=len(r.pages)<=1000:raise ValueError("bounded readable PDF required")
    root=r.root_object
    values={}
    for key,allowed in FIELDS.items():
        if key not in root:continue
        v=root[key]
        if not isinstance(v,NameObject) or v not in allowed:
            raise ValueError("unsupported explicit viewer declaration")
        values[key]=str(v)
    return values

def compare(approved,delivered,pin):
    a,b=read(approved),read(delivered)
    da,db=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    if not isinstance(pin,str) or not re.fullmatch(r"[a-f0-9]{64}",pin) or da!=pin:
        raise ValueError("approved source digest mismatch")
    x,y=inspect(a),inspect(b)
    fields=[{"field":key,"approved":x.get(key),"delivered":y.get(key),
             "status":"same" if x.get(key)==y.get(key) else "missing" if key not in y else "added" if key not in x else "changed"} for key in FIELDS]
    return {"scope":"explicit_catalog_initial_view","matches":all(f["status"]=="same" for f in fields),
            "fields":fields,"approved_sha256":da,"delivered_sha256":db,"viewer_behavior_checked":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.require_approved_sha256)
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,PdfReadError,RecursionError):
        p.exit(2,"explicit viewer declaration evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
