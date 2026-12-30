"""Compare explicit PDF page presentation timing and transition declarations."""
import argparse,hashlib,json,re
from decimal import Decimal,InvalidOperation
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import DictionaryObject,NameObject,NumberObject,FloatObject
from examples.pdf_catalog_language_review import read

def seconds(obj,key):
    if key not in obj:return None
    v=obj[key]
    if not isinstance(v,(NumberObject,FloatObject)):raise ValueError("explicit numeric timing required")
    d=Decimal(str(v))
    if not d.is_finite() or not 0<=d<=86400:raise ValueError("timing outside scope")
    return format(d.normalize(),"f")

def inspect(raw,index):
    r=PdfReader(BytesIO(raw),strict=True)
    if r.is_encrypted or not 1<=len(r.pages)<=1000 or type(index) is not int or not 0<=index<len(r.pages):raise ValueError("bounded explicit page required")
    p=r.pages[index];advance=seconds(p,"/Dur");trans=None
    if "/Trans" in p:
        obj=p["/Trans"]
        if not isinstance(obj,DictionaryObject) or set(obj)-{"/Type","/S","/D","/Di"}:raise ValueError("unsupported transition dictionary")
        if "/Type" in obj and obj["/Type"]!=NameObject("/Trans"):raise ValueError("unexpected transition type")
        style=obj.get("/S")
        if not isinstance(style,NameObject) or style not in ("/Dissolve","/Wipe","/R"):raise ValueError("unsupported explicit transition style")
        direction=None
        if "/Di" in obj:
            if style!="/Wipe" or not isinstance(obj["/Di"],NumberObject) or int(obj["/Di"]) not in (0,90,180,270):raise ValueError("unsupported direction")
            direction=int(obj["/Di"])
        trans={"style":str(style),"duration":seconds(obj,"/D"),"direction":direction}
    return {"advance_duration":advance,"transition":trans}

def compare(approved,delivered,pin,ai,bi):
    a,b=read(approved),read(delivered);da,db=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    if not isinstance(pin,str) or not re.fullmatch(r"[a-f0-9]{64}",pin) or da!=pin:raise ValueError("approved source digest mismatch")
    x,y=inspect(a,ai),inspect(b,bi);changes=[k for k in x if x[k]!=y[k]]
    return {"matches":not changes,"changed":changes,"approved":x,"delivered":y,"approved_sha256":da,"delivered_sha256":db,"playback_checked":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--approved-page",type=int,required=True);p.add_argument("--delivered-page",type=int,required=True);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.require_approved_sha256,a.approved_page,a.delivered_page)
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,PdfReadError,RecursionError,InvalidOperation):p.exit(2,"presentation evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
