"""Capture or verify a compact pinned PDF concatenation navigation contract."""
import argparse
import json
import math
from pathlib import Path

from examples.pdf_merge_navigation_review import (
    HEX,IDENT,MAX_PAGES,MAX_PIXELS,bounded,digest,unique,read_plan,expected_sources,compare_expected,
)

SCHEMA="sheetrelink-pdf-merge-navigation-v1"
LOCAL_SCHEMA="sheetrelink-pdf-merge-local-navigation-v1"
MAX_CONTRACT=2*1024*1024


def capture(plan_path,source_root,pin,*,navigation_only=False):
    import pymupdf
    plan=read_plan(plan_path,pin)
    expected=expected_sources(plan,source_root,navigation_only=navigation_only)
    return {"schema":LOCAL_SCHEMA if navigation_only else SCHEMA,"approved_manifest_sha256":pin,
            "renderer":pymupdf.VersionBind,"expected":expected}


def validate(value,*,navigation_only=False):
    import pymupdf
    if (not isinstance(value,dict) or set(value)!={"schema","approved_manifest_sha256","renderer","expected"}
            or value["schema"]!=(LOCAL_SCHEMA if navigation_only else SCHEMA) or value["renderer"]!=pymupdf.VersionBind
            or not isinstance(value["approved_manifest_sha256"],str) or not HEX.fullmatch(value["approved_manifest_sha256"])):
        raise ValueError("unknown contract or incompatible renderer")
    data=value["expected"]
    keys={"rendered","outline","links","owners"}
    if navigation_only:keys.add("excluded_uri_count")
    if not isinstance(data,dict) or set(data)!=keys:
        raise ValueError("invalid expected inventory")
    if any(not isinstance(data[key],list) for key in ("rendered","outline","links","owners")):raise ValueError("invalid list")
    n=len(data["owners"]) if navigation_only else len(data["rendered"])
    if not 1<=n<=(512 if navigation_only else MAX_PAGES) or len(data["owners"])!=n:raise ValueError("invalid page roster")
    if navigation_only and (data["rendered"] or type(data["excluded_uri_count"]) is not int or not 0<=data["excluded_uri_count"]<=320000):
        raise ValueError("invalid navigation-only inventory")
    if any(not isinstance(x,str) or not IDENT.fullmatch(x) for x in data["owners"]):
        raise ValueError("invalid source identity")
    def is_hash(x):return isinstance(x,str) and bool(HEX.fullmatch(x))
    def valid_page(x):return type(x) is int and 1<=x<=n
    def row(x,size):
        if not isinstance(x,list) or len(x)!=size:raise ValueError("invalid inventory row")
    rendered=[];pixels=0
    for x in data["rendered"]:
        row(x,3);w,h,sha=x
        if type(w) is not int or type(h) is not int or not 1<=w*h<=2_000_000 or w<=0 or h<=0 or not is_hash(sha):
            raise ValueError("invalid raster receipt")
        pixels+=w*h
        if pixels>MAX_PIXELS:raise ValueError("total pixel budget")
        rendered.append((w,h,sha))
    if len(data["outline"])>10000 or len(data["links"])>10000 or not (data["outline"] or data["links"]):
        raise ValueError("navigation budget")
    outline=[];previous=0
    for x in data["outline"]:
        row(x,3);level,sha,page=x
        if type(level) is not int or not 1<=level<=previous+1 or not is_hash(sha) or not valid_page(page):
            raise ValueError("invalid bookmark receipt")
        previous=level;outline.append((level,sha,page))
    links=[];seen=set()
    for x in data["links"]:
        row(x,3);page,box,target=x;row(box,4)
        if (not valid_page(page) or not valid_page(target)
                or any(type(v) not in (int,float) or not math.isfinite(v) for v in box)
                or box[0]>=box[2] or box[1]>=box[3]):
            raise ValueError("invalid link receipt")
        key=(page,tuple(box))
        if key in seen:raise ValueError("duplicate link rectangle")
        seen.add(key);links.append((page,key[1],target))
    if links!=sorted(links):raise ValueError("noncanonical link order")
    result={"rendered":rendered,"outline":outline,"links":links,"owners":data["owners"]}
    if navigation_only:result["excluded_uri_count"]=data["excluded_uri_count"]
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    c=sub.add_parser("capture")
    c.add_argument("manifest",type=Path);c.add_argument("source_root",type=Path)
    c.add_argument("--require-manifest-sha256",required=True)
    c.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify")
    v.add_argument("contract",type=Path);v.add_argument("candidate",type=Path)
    v.add_argument("--require-contract-sha256",required=True)
    for command in (c,v):command.add_argument("--local-navigation-only",action="store_true",help="explicit weaker no-render navigation contract")
    args=p.parse_args()
    try:
        from pypdf.errors import PdfReadError
    except ImportError:p.exit(2,"PDF review unavailable\n")
    try:
        if args.mode=="capture":
            value=capture(args.manifest,args.source_root,args.require_manifest_sha256,navigation_only=args.local_navigation_only)
            data=(json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
            if len(data)>MAX_CONTRACT:raise ValueError("contract byte budget")
            # Check the serialized shape before producing the file.
            validate(json.loads(data),navigation_only=args.local_navigation_only)
            with args.out.open("xb") as f:f.write(data)
            print(json.dumps({"contract_sha256":digest(data),"pages":len(value["expected"]["owners"])}))
            return 0
        raw=bounded(args.contract,MAX_CONTRACT)
        pin=digest(raw)
        if pin!=args.require_contract_sha256:raise ValueError("contract pin mismatch")
        expected=validate(json.loads(raw.decode("utf8"),object_pairs_hook=unique),navigation_only=args.local_navigation_only)
        report=compare_expected(expected,bounded(args.candidate),navigation_only=args.local_navigation_only)
        report["contract_sha256"]=pin
    except (ImportError,OSError,ValueError,TypeError,RuntimeError,AttributeError,KeyError,RecursionError,OverflowError,PdfReadError):
        p.exit(2,"compact PDF merge review unavailable\n")
    print(json.dumps(report,sort_keys=True))
    return int(not report["matches"])


if __name__=="__main__":raise SystemExit(main())
