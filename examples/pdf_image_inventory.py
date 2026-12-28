"""Inventory bounded page-referenced image objects and narrow sample candidates."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path

from examples.pdf_image_sample_receipt import read,declared_parameters

MAX_PAGES=1000
MAX_XREFS=128
MAX_REFS=4096

def inventory_raw(raw):
    import pypdf
    import pymupdf
    from pypdf.generic import IndirectObject,DictionaryObject
    reader=pypdf.PdfReader(BytesIO(raw),strict=True)
    if reader.is_encrypted:raise ValueError("encrypted PDF outside scope")
    pages={}
    refs=0
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        if doc.needs_pass or not 1<=doc.page_count<=MAX_PAGES:raise ValueError("page inventory budget")
        total_pages=doc.page_count
        for page in doc:
            for row in page.get_images(full=True):
                xref=row[0]
                if type(xref)!=int or xref<1 or xref>10**6:raise ValueError("invalid image reference")
                pages.setdefault(xref,set()).add(page.number+1)
                refs+=1
                if refs>MAX_REFS or len(pages)>MAX_XREFS:raise ValueError("image reference inventory budget")
        result=[]
        for xref,locations in sorted(pages.items()):
            record={"xref":xref,"resource_pages":sorted(locations),"candidate":False,
                    "bits":None,"predictor":None,"low_bit_tiff_predictor":False,"filter":None}
            if not doc.xref_is_image(xref):
                record["status"]="native_reference_not_image"
                result.append(record);continue
            try:
                obj=reader.get_object(IndirectObject(xref,0,reader))
                if not isinstance(obj,DictionaryObject):raise ValueError("reference not a dictionary")
                bpc=obj.get("/BitsPerComponent")
                record["bits"]=int(bpc) if isinstance(bpc,int) and 0<bpc<=32 else None
                filter_=obj.get("/Filter")
                record["filter"]=str(filter_) if isinstance(filter_,str) and len(filter_)<=64 else "other"
                parms=obj.get("/DecodeParms")
                if isinstance(parms,DictionaryObject):
                    pred=parms.get("/Predictor")
                    record["predictor"]=int(pred) if isinstance(pred,int) and 0<pred<=32 else None
                record["low_bit_tiff_predictor"]=record["bits"] in (1,2,4) and record["predictor"]==2
                w,h,c,bits,pred=declared_parameters(obj)
                # Only declarative qualification; no stream/hash or native samples checked.
                record.update({"candidate":True,"status":"declaration_candidate","width":w,"height":h,"channels":c,"effective_predictor":pred})
            except Exception as error:
                # Keep unavailable objects distinct from a definitive supported/unsupported claim.
                record["status"]="outside_or_unavailable_declaration"
                record["error_type"]=type(error).__name__
            result.append(record)
    return {"pdf_sha256":hashlib.sha256(raw).hexdigest(),"pages":total_pages,
            "page_resource_references":refs,"distinct_image_xrefs":len(result),
            "declaration_candidates":sum(r["candidate"] for r in result),
            "low_bit_tiff_predictor_declarations":sum(r["low_bit_tiff_predictor"] for r in result),
            "images":result,"scope":"page-referenced image objects only; no display, inline image or decoder completeness claim"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("pdf",type=Path);a=p.parse_args()
    try:r=inventory_raw(read(a.pdf))
    except Exception as error:p.exit(2,"image inventory unavailable: "+type(error).__name__+"\n")
    print(json.dumps(r,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
