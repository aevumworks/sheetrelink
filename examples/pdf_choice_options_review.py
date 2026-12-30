"""Verify explicitly approved ordered PDF choice option export/display pairs."""
import argparse
import hashlib
import json
from pathlib import Path
from examples.pdf_choice_flag_review import unique


def options(values):
    if not isinstance(values,(list,tuple)) or not 1<=len(values)<=256:
        raise ValueError("bounded explicit options required")
    result=[]
    for pair in values:
        if not isinstance(pair,(list,tuple)) or len(pair)!=2 or any(
                not isinstance(v,str) or not 1<=len(v)<=256 for v in pair):
            raise ValueError("explicit export/display pairs required")
        result.append(tuple(pair))
    if len({p[0] for p in result})!=len(result):
        raise ValueError("ambiguous export values")
    return result


def review(pdf, contract, pin):
    import pymupdf
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject,TextStringObject
    with Path(contract).open("rb") as f: raw=f.read(65537)
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("approved contract pin")
    expected=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if not isinstance(expected,dict) or not 1<=len(expected)<=32:
        raise ValueError("bounded selected fields")
    plan={}
    for name,entry in expected.items():
        if not name or len(name)>256 or not isinstance(entry,dict) or set(entry)!={"options","value"}:
            raise ValueError("field declaration")
        pairs=options(entry["options"])
        if entry["value"] not in {p[0] for p in pairs}:raise ValueError("approved selected export required")
        plan[name]=(pairs,entry["value"])
    pdf=Path(pdf)
    if not pdf.is_file() or pdf.stat().st_size>32*1024*1024:raise ValueError("bounded PDF")
    reader=PdfReader(pdf)
    result={};count=0
    with pymupdf.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or reader.is_encrypted or len(doc)>1000 or len(reader.pages)!=len(doc):
            raise ValueError("accessible matching page inventory")
        for page in doc:
            for widget in page.widgets():
                count+=1
                if count>10000:raise ValueError("widget budget")
                name=widget.field_name
                if name not in plan:continue
                if name in result:raise ValueError("ambiguous name")
                refs=[r for r in reader.pages[page.number].get("/Annots",[]) if getattr(r,"idnum",None)==widget.xref]
                if len(refs)!=1:raise ValueError("widget identity")
                a=refs[0].get_object()
                if ("/Parent" in a or "/Kids" in a or a.get("/Subtype")!="/Widget" or
                    a.get("/FT")!="/Ch" or a.get("/T")!=name or
                    doc.xref_get_key(widget.xref,"FT")!=("name","/Ch")):
                    raise ValueError("standalone choice widget required")
                raw_opt=a.raw_get("/Opt")
                if not isinstance(raw_opt,ArrayObject) or any(not isinstance(p,ArrayObject) or
                       any(type(v) is not TextStringObject for v in p) for p in raw_opt):
                    raise ValueError("direct text option pairs required")
                native_pairs=options(raw_opt);value=a.raw_get("/V")
                if type(value) is not TextStringObject or value not in {p[0] for p in native_pairs}:
                    raise ValueError("one explicit valid selected export required")
                if options(widget.choice_values)!=native_pairs or widget.field_value!=value:
                    raise ValueError("parser disagreement")
                target,selected=plan[name]
                result[name]=dict(name=name,options_match=native_pairs==target,value_matches=value==selected)
    fields=[result.get(n,dict(name=n,options_match=False,value_matches=False)) for n in plan]
    return dict(scope="direct_choice_widget_ordered_export_display",matched=all(
        f["options_match"] and f["value_matches"] for f in fields),fields=fields)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("pdf");p.add_argument("contract")
    p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:r=review(a.pdf,a.contract,a.require_contract_sha256)
    except Exception as e:p.exit(2,"choice option evidence unavailable ("+type(e).__name__+")\n")
    print(json.dumps(r,ensure_ascii=True,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
