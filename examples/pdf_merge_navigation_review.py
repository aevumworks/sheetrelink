"""Check page images and local navigation after concatenating pinned PDFs."""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path, PurePosixPath
import re

MAX_BYTES=32*1024*1024
MAX_PAGES=128
MAX_PIXELS=100_000_000
MAX_ROWS=32
HEX=re.compile(r"[0-9a-f]{64}\Z")
IDENT=re.compile(r"[A-Za-z0-9_-]{1,48}\Z")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded(path, limit=MAX_BYTES):
    path=Path(path)
    if not path.is_file():
        raise ValueError("trusted local regular file required")
    with path.open("rb") as f:
        raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file budget")
    return raw


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def read_plan(path,pin):
    raw=bounded(path,65536)
    if digest(raw)!=pin:raise ValueError("manifest hash mismatch")
    rows=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError("source roster budget")
    ids=set()
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"id","path","sha256"}:
            raise ValueError("invalid source row")
        if not isinstance(row["id"],str) or not IDENT.fullmatch(row["id"]) or row["id"] in ids:
            raise ValueError("invalid source identity")
        ids.add(row["id"])
        name=row["path"]
        if not isinstance(name,str) or "\\" in name or ":" in name or not name or name.startswith("/"):
            raise ValueError("safe relative POSIX source path required")
        parts=PurePosixPath(name).parts
        if not parts or any(x in ("",".","..") for x in name.split("/")):
            raise ValueError("unsafe source path")
        if not isinstance(row["sha256"],str) or not HEX.fullmatch(row["sha256"]):
            raise ValueError("source SHA-256 required")
    return rows


def inventory(raw,*,navigation_only=False):
    import pymupdf
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, IndirectObject, TextStringObject
    reader=PdfReader(BytesIO(raw),strict=True)
    if reader.is_encrypted or not 1<=len(reader.pages)<=(512 if navigation_only else MAX_PAGES):
        raise ValueError("accessible bounded PDF required")
    pages={}
    for i,p in enumerate(reader.pages,1):
        ref=p.indirect_reference
        if not isinstance(ref,IndirectObject) or (ref.idnum,ref.generation) in pages:
            raise ValueError("ambiguous page identity")
        pages[ref.idnum,ref.generation]=i
    def resolve(dest):
        if type(dest) is TextStringObject:
            named=reader.named_destinations.get(str(dest))
            if named is None:raise ValueError("unresolved named destination")
            page=reader.get_destination_page_number(named)
            if type(page) is not int or not 0<=page<len(pages):raise ValueError("invalid named target")
            return page+1
        if isinstance(dest,ArrayObject) and len(dest)>=2 and isinstance(dest[0],IndirectObject):
            target=pages.get((dest[0].idnum,dest[0].generation))
            if target is None:raise ValueError("unresolved explicit target")
            return target
        raise ValueError("unsupported local destination")
    links=[];uri_count=0
    for i,p in enumerate(reader.pages,1):
        annotations=p.get("/Annots",[])
        annotations=annotations.get_object() if hasattr(annotations,"get_object") else annotations
        if len(annotations)>3000:raise ValueError("annotation budget")
        boxes=set()
        for ref in annotations:
            a=ref.get_object()
            if a.get("/Subtype")!="/Link":continue
            if "/AA" in a:raise ValueError("additional link actions unsupported")
            rect=a.get("/Rect")
            rect=rect.get_object() if hasattr(rect,"get_object") else rect
            if not isinstance(rect,ArrayObject) or len(rect)!=4:raise ValueError("missing link rectangle")
            box=tuple(float(v) for v in rect)
            if not all(math.isfinite(v) for v in box) or box[0]>=box[2] or box[1]>=box[3] or box in boxes:
                raise ValueError("ambiguous link region")
            boxes.add(box)
            if "/Dest" in a and "/A" not in a:
                dest=a["/Dest"]
            elif "/A" in a and "/Dest" not in a:
                action=a["/A"]
                if navigation_only and action.get("/S")=="/URI" and "/Next" not in action:
                    uri_count+=1
                    if uri_count>10000:raise ValueError("excluded URI budget")
                    continue
                if action.get("/S")!="/GoTo" or "/Next" in action:
                    raise ValueError("unsupported link action")
                dest=action.get("/D")
            else:raise ValueError("unsupported link destination")
            links.append((i,box,resolve(dest)))
            if len(links)>10000:raise ValueError("link budget")
    outline=[]
    def flatten(items,level=1):
        if level>24:raise ValueError("outline depth")
        for item in items:
            if isinstance(item,list):
                flatten(item,level+1)
            else:
                target=reader.get_destination_page_number(item)
                title=item.title
                if type(target) is not int or not 0<=target<len(pages) or not isinstance(title,str):
                    raise ValueError("unresolved bookmark")
                outline.append((level,title,target+1))
                if len(outline)>10000:raise ValueError("outline budget")
    flatten(reader.outline)
    pixels=0
    rendered=[]
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        if doc.needs_pass or len(doc)!=len(pages):raise ValueError("reader page count disagreement")
        toc=[]
        for level,title,page,d in doc.get_toc(simple=False):
            if d.get("kind") not in (pymupdf.LINK_GOTO,pymupdf.LINK_NAMED) or type(page) is not int or not 1<=page<=len(doc):
                raise ValueError("unresolved bookmark in independent reader")
            native_page=d.get("page")
            # MuPDF reports explicit Fit destinations as a LINK_NAMED
            # one-based string page plus a view; the full page field and
            # independent pypdf outline must both agree.
            named_view=(d.get("kind")==pymupdf.LINK_NAMED and native_page==str(page)
                        and isinstance(d.get("view"),str) and not d.get("nameddest"))
            if not (type(native_page) is int and native_page==page-1 or named_view):
                raise ValueError("unresolved bookmark in independent reader")
            toc.append((level,title,page))
        if toc!=outline:raise ValueError("readers disagree on ordered bookmarks")
        independent=[];independent_uri=0
        for i,p in enumerate(doc,1):
            for link in p.get_links():
                if navigation_only and link.get("kind")==pymupdf.LINK_URI:
                    independent_uri+=1
                    continue
                page=link.get("page")
                if link.get("kind") not in (pymupdf.LINK_GOTO,pymupdf.LINK_NAMED) or type(page) is not int or not 0<=page<len(doc):
                    raise ValueError("unresolved or nonlocal link in independent reader")
                independent.append((i,page+1))
            if navigation_only:continue
            r=p.rect
            estimate=math.ceil(r.width)*math.ceil(r.height)
            if not 1<=estimate<=2_000_000:raise ValueError("page render budget")
            pixels+=estimate
            if pixels>MAX_PIXELS:raise ValueError("total render budget")
            pix=p.get_pixmap(alpha=False,annots=False)
            rendered.append((pix.width,pix.height,digest(pix.samples)))
        if Counter(independent)!=Counter((page,target) for page,_,target in links):
            raise ValueError("readers disagree on local link targets")
        if navigation_only and independent_uri!=uri_count:raise ValueError("readers disagree on excluded URI count")
    result={"page_count":len(pages),"rendered":rendered,"outline":outline,"links":sorted(links)}
    if navigation_only:result["excluded_uri_count"]=uri_count
    return result


def expected_sources(plan, source_root, candidate=None,*,navigation_only=False):
    source_root=Path(source_root).resolve(strict=True)
    source_cache={}
    baseline=[];outline=[];links=[];owners=[]
    offset=0;uri_count=0
    for row in plan:
        path=source_root
        for component in PurePosixPath(row["path"]).parts:
            path=path/component
            if path.is_symlink() or getattr(path,"is_junction",lambda:False)():
                raise ValueError("linked source path forbidden")
        path=path.resolve(strict=True)
        if not path.is_relative_to(source_root) or (candidate is not None and path==Path(candidate).resolve()):
            raise ValueError("unsafe source path")
        raw=bounded(path)
        if digest(raw)!=row["sha256"]:raise ValueError("source hash mismatch")
        if row["sha256"] not in source_cache:source_cache[row["sha256"]]=inventory(raw,navigation_only=navigation_only)
        doc=source_cache[row["sha256"]]
        if offset+doc["page_count"]>(512 if navigation_only else MAX_PAGES):raise ValueError("total source page budget")
        baseline.extend(doc["rendered"])
        outline.extend((level,digest(title.encode("utf8")),target+offset) for level,title,target in doc["outline"])
        links.extend((page+offset,box,target+offset) for page,box,target in doc["links"])
        owners.extend([row["id"]]*doc["page_count"])
        offset+=doc["page_count"]
        if navigation_only:uri_count+=doc["excluded_uri_count"]
    if not outline and not links:raise ValueError("approved navigation required")
    if len(outline)>10000 or len(links)>10000:raise ValueError("source navigation budget")
    result={"rendered":baseline,"outline":outline,"links":sorted(links),"owners":owners}
    if navigation_only:result["excluded_uri_count"]=uri_count
    return result


def compare_expected(expected, raw_candidate,*,navigation_only=False):
    baseline,outline,links,owners=(expected[k] for k in ("rendered","outline","links","owners"))
    offset=len(owners) if navigation_only else len(baseline)
    result=inventory(raw_candidate,navigation_only=navigation_only)
    result["outline"]=[(level,digest(title.encode("utf8")),target) for level,title,target in result["outline"]]
    image_match=baseline==result["rendered"]
    bookmark_match=outline==result["outline"]
    link_match=sorted(links)==result["links"]
    def diffs(wanted,actual):
        return [i+1 for i in range(max(len(wanted),len(actual)))
                if i>=len(wanted) or i>=len(actual) or wanted[i]!=actual[i]]
    expected_links={(page,box):target for page,box,target in links}
    received_links={(page,box):target for page,box,target in result["links"]}
    link_rows=[]
    for page,box in sorted(expected_links.keys()|received_links.keys()):
        a,b=expected_links.get((page,box)),received_links.get((page,box))
        if a!=b:
            link_rows.append({"source_page":page,"source_id":owners[page-1] if page<=len(owners) else None,
                              "expected_target":a,"received_target":b,"rectangle":list(box)})
    bookmark_rows=[]
    for i in diffs(outline,result["outline"]):
        a=outline[i-1] if i<=len(outline) else None
        b=result["outline"][i-1] if i<=len(result["outline"]) else None
        bookmark_rows.append({"bookmark_ordinal":i,"expected_target":a[2] if a else None,
                              "received_target":b[2] if b else None})
    report={"matches":image_match and bookmark_match and link_match,
            "expected_pages":offset,"received_pages":result["page_count"],
            "rendered_pages_match":image_match,"different_rendered_pages":diffs(baseline,result["rendered"]),
            "bookmarks_match":bookmark_match,"bookmark_differences":bookmark_rows,
            "links_match":link_match,"link_differences":link_rows,
            "scope":"whole-document-concatenation-local-navigation-and-72dpi-page-render"}
    if navigation_only:
        report.update(matches=offset==result["page_count"] and bookmark_match and link_match,
                      rendered_pages_match=None,different_rendered_pages=None,
                      excluded_source_uri_links=expected["excluded_uri_count"],
                      excluded_candidate_uri_links=result["excluded_uri_count"],
                      scope="whole-document-concatenation-local-navigation-only; no page render or external URI verification")
    return report


def review(plan, source_root, candidate,*,navigation_only=False):
    expected=expected_sources(plan, source_root, candidate,navigation_only=navigation_only)
    return compare_expected(expected,bounded(candidate),navigation_only=navigation_only)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("source_root",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--require-manifest-sha256",required=True)
    p.add_argument("--local-navigation-only",action="store_true",help="no page raster comparison; explicitly exclude URI links, up to 512 pages")
    args=p.parse_args()
    try:
        from pypdf.errors import PdfReadError
    except ImportError:
        p.exit(2,"merge navigation review unavailable\n")
    try:
        plan=read_plan(args.manifest,args.require_manifest_sha256)
        report=review(plan,args.source_root,args.candidate,navigation_only=args.local_navigation_only)
    except (ImportError,OSError,ValueError,TypeError,RuntimeError,AttributeError,KeyError,RecursionError,OverflowError,PdfReadError):
        p.exit(2,"merge navigation review unavailable\n")
    print(json.dumps(report,sort_keys=True))
    return int(not report["matches"])


if __name__=="__main__":raise SystemExit(main())
