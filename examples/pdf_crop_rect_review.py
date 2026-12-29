"""Read-only verifier for trusted single-marker PDFs, not arbitrary page content."""
import argparse
from decimal import Decimal,InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import re
import pymupdf as pm
import pypdf
from pdf_crop_rect_coordinates import coordinate_receipt

MAX_BYTES=2*1024*1024
MAX_PIXELS=2*1024*1024

def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file size limit")
    return raw
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out
def nonfinite(_):raise ValueError("nonfinite")
def number(v):
    if not isinstance(v,(pypdf.generic.NumberObject,pypdf.generic.FloatObject)):
        raise ValueError("PDF numeric operand required")
    n=Decimal(str(v))
    if not n.is_finite():raise ValueError("nonfinite operand")
    return n

def pixels(raw,expected_size):
    with pm.open(stream=raw,filetype="pdf") as doc:
        if len(doc)!=1:raise ValueError("single page required")
        pix=doc[0].get_pixmap(matrix=pm.Matrix(1,1),alpha=False,colorspace=pm.csRGB)
        w,h=pix.width,pix.height
        if [w,h]!=expected_size:raise ValueError("unexpected raster dimensions")
        data=pix.samples
        count=other=0;lo_x=w;lo_y=h;hi_x=hi_y=-1
        for i in range(0,len(data),3):
            px=data[i:i+3]
            if px==b"\xff\x00\x00":
                n=i//3;x=n%w;y=n//w
                count+=1;lo_x=min(lo_x,x);lo_y=min(lo_y,y);hi_x=max(hi_x,x);hi_y=max(hi_y,y)
            elif px!=b"\xff\xff\xff":other+=1
        return {"bbox":[lo_x,lo_y,hi_x+1,hi_y+1] if count else None,"red_pixels":count,"other_pixels":other}

def review(plan_raw,approved_sha,raw):
    if not re.fullmatch("[0-9a-f]{64}",approved_sha) or sha(plan_raw)!=approved_sha:
        raise ValueError("unapproved plan")
    plan=json.loads(plan_raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=nonfinite)
    if type(plan) is not dict or set(plan)!={"schema","media","crop","rect","rotation"} or plan["schema"]!="pdf-crop-marker-v1":
        raise ValueError("unsupported plan")
    expected=coordinate_receipt(plan["media"],plan["crop"],plan["rect"],plan["rotation"])
    w,h=expected["raster_size"]
    if w*h>MAX_PIXELS or max(w,h)>4096:raise ValueError("raster budget")
    reader=pypdf.PdfReader(io.BytesIO(raw),strict=True)
    if reader.is_encrypted or len(reader.pages)!=1:raise ValueError("one unencrypted page required")
    page=reader.pages[0]
    if any(k in page for k in ("/Annots","/AA","/Thumb","/PieceInfo")):
        raise ValueError("unsupported extra page content")
    if page.get("/Resources") is not None and page["/Resources"]:
        raise ValueError("no page resources supported")
    if page.get("/UserUnit",1)!=1:raise ValueError("default UserUnit required")
    report={"plan_sha256":approved_sha,"pdf_sha256":sha(raw),"matches":False}
    if ([number(x) for x in page.mediabox]!=plan["media"] or
        [number(x) for x in page.cropbox]!=plan["crop"] or page.rotation!=plan["rotation"]):
        return {**report,"reason":"page_geometry_mismatch"}
    ops=page.get_contents().operations
    pattern=[op for args,op in ops]
    if pattern not in ([b"q",b"rg",b"re",b"f",b"Q"],[b"q",b"re",b"h",b"rg",b"f",b"Q"]):
        raise ValueError("only a single solid red path supported")
    for args,op in ops:
        if op==b"rg" and [number(x) for x in args]!=[1,0,0]:raise ValueError("expected pure red fill")
        if op==b"re":
            if len(args)!=4:raise ValueError("invalid rectangle")
            coords=[number(x) for x in args]
        elif op!=b"rg" and args:raise ValueError("unexpected operator operands")
    operand_match=coords==expected["pdf_re"]
    rendered=pixels(raw,expected["raster_size"])
    x0,y0,x1,y1=expected["raster_bbox"]
    raster_match=(rendered["bbox"]==expected["raster_bbox"] and rendered["red_pixels"]==(x1-x0)*(y1-y0) and rendered["other_pixels"]==0)
    return {**report,"matches":operand_match and raster_match,"reason":"match" if operand_match and raster_match else "marker_mismatch",
            "operands_match":operand_match,"raster_match":raster_match,"observed_raster":rendered,"expected_raster_bbox":expected["raster_bbox"]}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("pdf");p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        r=review(read(a.plan),a.require_plan_sha256,read(a.pdf))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,InvalidOperation,RecursionError,pypdf.errors.PdfReadError,RuntimeError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
