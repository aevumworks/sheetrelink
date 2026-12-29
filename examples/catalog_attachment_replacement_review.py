"""Review an explicit catalog attachment replacement using two PDF readers."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path

MAX_PDF=32*1024*1024
MAX_PAYLOAD=16*1024*1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(raw):
    import pymupdf
    from pypdf import PdfReader
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_PDF:
        raise ValueError("bounded PDF required")
    result={}
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        if not doc.is_pdf or doc.needs_pass:raise ValueError("accessible PDF required")
        names=doc.embfile_names()
        if len(names)>32 or len(set(names))!=len(names) or doc.embfile_count()!=len(names):
            raise ValueError("ambiguous catalog inventory")
        total=0
        for i,name in enumerate(names):
            info=doc.embfile_info(i)
            size=info.get("size")
            if (info.get("name")!=name or type(size) is not int or size<0 or total+size>MAX_PAYLOAD or
                any(not isinstance(info.get(k),str) for k in ("filename","ufilename","description"))):
                raise ValueError("unsupported attachment declaration")
            p=doc.embfile_get(i)
            if len(p)!=size:raise ValueError("declared attachment size differs")
            total+=size
            result[name]={"filename":info["filename"],"ufilename":info["ufilename"],"description":info["description"],
                          "size":size,"sha256":digest(p)}
    # Separate decoder and catalog enumeration. No alias-by-filename mapping.
    reader=PdfReader(BytesIO(raw))
    independent={}
    for attachment in reader.attachment_list:
        if attachment.name in independent or attachment.name not in result:
            raise ValueError("independent catalog roster differs")
        candidate=result[attachment.name]
        if attachment.size!=candidate["size"]:raise ValueError("independent declared size differs")
        if attachment.alternative_name!=candidate["ufilename"] or attachment.description!=candidate["description"]:
            raise ValueError("independent attachment metadata differs")
        data=attachment.content
        if len(data)!=candidate["size"] or digest(data)!=candidate["sha256"]:
            raise ValueError("independent attachment bytes differ")
        independent[attachment.name]=True
    if set(independent)!=set(result):raise ValueError("independent attachment roster differs")
    return result


def review(source,candidate,replacement,source_pin,replacement_pin,name,description):
    if (not isinstance(source,bytes) or len(source)>MAX_PDF or digest(source)!=source_pin or
        not isinstance(replacement,bytes) or len(replacement)>MAX_PAYLOAD or digest(replacement)!=replacement_pin):
        raise ValueError("approved source and replacement digest required")
    if not isinstance(name,str) or not name or not isinstance(description,str):
        raise ValueError("explicit target and description required")
    expected=inventory(source)
    if name not in expected:raise ValueError("target absent from source")
    expected[name]=dict(expected[name],size=len(replacement),sha256=replacement_pin,description=description)
    actual=inventory(candidate)
    left,right=set(expected),set(actual)
    target_matches=name in actual and actual[name]==expected[name]
    unrelated=sum(expected[k]!=actual[k] for k in left&right if k!=name)
    return {"matched":target_matches and not unrelated and left==right,
            "target_matches":target_matches,"missing_entries":len(left-right),
            "unexpected_entries":len(right-left),"changed_other_entries":unrelated,
            "independent_readers_agree":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("candidate",type=Path);p.add_argument("replacement",type=Path)
    p.add_argument("--source-sha256",required=True);p.add_argument("--replacement-sha256",required=True)
    p.add_argument("--name",required=True);p.add_argument("--description",required=True)
    a=p.parse_args()
    def read(path,limit):
        with path.open("rb") as f:data=f.read(limit+1)
        if len(data)>limit:raise ValueError("file exceeds budget")
        return data
    try:r=review(read(a.source,MAX_PDF),read(a.candidate,MAX_PDF),read(a.replacement,MAX_PAYLOAD),
                 a.source_sha256,a.replacement_sha256,a.name,a.description)
    except (ValueError,OSError,ImportError,RuntimeError,KeyError,TypeError) as exc:p.exit(2,f"Review unavailable: {type(exc).__name__}\n")
    print(json.dumps(r,sort_keys=True,indent=2))
    return 0 if r["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
