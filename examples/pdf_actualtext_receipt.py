"""Compare direct-page marked-content ActualText declarations against a pinned PDF."""
import argparse
import hashlib
import io
import json
from pathlib import Path

MAX_BYTES=64*1024*1024
MAX_OPERATORS=1_000_000
MAX_TEXT=1_000_000

def declarations(data):
    from pypdf import PdfReader
    from pypdf.generic import DictionaryObject,NameObject,TextStringObject
    if not 0<len(data)<=MAX_BYTES:raise ValueError("file budget")
    r=PdfReader(io.BytesIO(data),strict=True)
    if r.is_encrypted or not 0<len(r.pages)<=2000:raise ValueError("unsupported page tree")
    rows=[];ops=0;total_text=0
    for page_no,page in enumerate(r.pages,1):
        content=page.get_contents()
        if content is None:continue
        resources=page.get("/Resources");properties=None
        if resources is not None:
            resources=resources.get_object()
            if not isinstance(resources,DictionaryObject):raise ValueError("invalid resources")
            properties=resources.get("/Properties")
            if properties is not None:
                properties=properties.get_object()
                if not isinstance(properties,DictionaryObject):raise ValueError("invalid Properties")
        stack=[];ordinal=0
        for args,operator in content.operations:
            ops+=1
            if ops>MAX_OPERATORS:raise ValueError("operator budget")
            if operator in (b"BMC",b"BDC"):
                if len(args)!=(1 if operator==b"BMC" else 2) or not isinstance(args[0],NameObject):raise ValueError("malformed marked-content start")
                ordinal+=1;stack.append(ordinal)
                if operator==b"BDC":
                    prop=args[1]
                    if isinstance(prop,NameObject):
                        prop=properties.get(prop) if properties is not None else None
                        if prop is None:raise ValueError("missing named property")
                    prop=prop.get_object()
                    if not isinstance(prop,DictionaryObject):raise ValueError("malformed property dictionary")
                    if "/ActualText" in prop:
                        value=prop["/ActualText"].get_object()
                        if not isinstance(value,TextStringObject):raise ValueError("unsupported replacement string")
                        text=str(value);total_text+=len(text)
                        if len(text)>MAX_TEXT or total_text>MAX_TEXT:raise ValueError("text budget")
                        rows.append({"page":page_no,"ordinal":ordinal,"depth":len(stack),"tag":str(args[0]),"text":text})
            elif operator==b"EMC":
                if args or not stack:raise ValueError("unbalanced marked-content end")
                stack.pop()
        if stack:raise ValueError("unbalanced marked-content start")
    return {"pages":len(r.pages),"direct_page_actualtext":rows}

def review(approved,received,pin):
    sha=hashlib.sha256(approved).hexdigest()
    if not isinstance(pin,str) or pin!=sha:raise ValueError("approved PDF pin mismatch")
    a,b=declarations(approved),declarations(received)
    def summary(value):
        return {"pages":value["pages"],"direct_page_actualtext":[
            {**{k:v for k,v in row.items() if k!="text"},
             "characters":len(row["text"]),"text_sha256":hashlib.sha256(row["text"].encode("utf-8")).hexdigest()}
            for row in value["direct_page_actualtext"]]}
    return {"scope":"direct_page_marked_content_actualtext","approved_sha256":sha,
            "received_sha256":hashlib.sha256(received).hexdigest(),"matched":a==b,
            "approved":summary(a),"received":summary(b),"form_streams_checked":False}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("approved",type=Path);ap.add_argument("received",type=Path);ap.add_argument("--require-approved-sha256",required=True)
    args=ap.parse_args()
    try:
        from pypdf.errors import PyPdfError
    except ImportError:ap.exit(2,"pypdf required\n")
    try:
        vals=[]
        for p in (args.approved,args.received):
            with p.open("rb") as f:vals.append(f.read(MAX_BYTES+1))
        result=review(*vals,args.require_approved_sha256)
    except (OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AttributeError,UnicodeError,PyPdfError):ap.exit(2,"unsupported or unreadable PDF; no acceptance finding\n")
    print(json.dumps(result,ensure_ascii=True,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
