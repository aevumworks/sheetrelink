"""Compare explicitly selected reported PDF text-widget values and optional field flags/default values without revealing values."""
import argparse
import json
from pathlib import Path


def inventory(path, names, *, compare_flags=False, compare_stored_flags=False, compare_defaults=False):
    import pymupdf
    if not path.is_file() or path.stat().st_size>32*1024*1024:
        raise ValueError("expected a trusted local PDF of at most 32 MiB")
    found={}
    count=0
    # MuPDF can truncate a stored integer outside its native integer range.
    # For strict declarations compare the actual pypdf number object, using
    # MuPDF only for the selected widget identity and reported text value.
    reader=None
    if compare_stored_flags or compare_defaults:
        from pypdf import PdfReader
        from pypdf.generic import NumberObject, TextStringObject
        reader=PdfReader(path)
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or doc.page_count>1000:
            raise ValueError("accessible bounded PDF required")
        if reader is not None and (reader.is_encrypted or len(reader.pages)!=len(doc)):
            raise ValueError("PDF parser page inventory differs")
        for page in doc:
            for widget in page.widgets():
                count+=1
                if count>10000:
                    raise ValueError("widget inventory limit exceeded")
                name=widget.field_name
                if name not in names:
                    continue
                if name in found or widget.field_type!=pymupdf.PDF_WIDGET_TYPE_TEXT or not isinstance(widget.field_value,str):
                    raise ValueError("requested widget ambiguous or text value unavailable")
                flags=widget.field_flags if compare_flags else None
                if compare_flags and (type(flags) is not int or not 0<=flags<=0xffffffff):
                    raise ValueError("requested widget flags unavailable")
                stored=None
                default=None
                if compare_stored_flags or compare_defaults:
                    keys=doc.xref_get_keys(widget.xref)
                    if "Parent" in keys or "Kids" in keys or doc.xref_get_key(widget.xref,"FT")!=("name","/Tx"):
                        raise ValueError("only direct standalone text widgets supported")
                    annotations=reader.pages[page.number].get("/Annots",[])
                    matches=[ref for ref in annotations if getattr(ref,"idnum",None)==widget.xref]
                    if len(matches)!=1:
                        raise ValueError("selected widget identity differs between parsers")
                    annotation=matches[0].get_object()
                    if ("/Parent" in annotation or "/Kids" in annotation or
                        annotation.get("/Subtype")!="/Widget" or annotation.get("/FT")!="/Tx" or
                        annotation.get("/T")!=name):
                        raise ValueError("selected direct widget declaration differs")
                    if compare_defaults:
                        if "/DV" not in annotation:
                            default=("absent",None)
                        else:
                            value=annotation.raw_get("/DV")
                            if type(value) is not TextStringObject:
                                default=("not_direct_text",None)
                            else:
                                default=("text",str(value))
                    if compare_stored_flags:
                        if "/Ff" not in annotation:
                            stored=("absent_default",None)
                        else:
                            value=annotation.raw_get("/Ff")
                            if type(value) is not NumberObject:stored=("not_integer",None)
                            elif not 0<=int(value)<=0xffffffff:stored=("invalid_integer",None)
                            else:stored=("integer",int(value))
                found[name]=(widget.field_value,flags,stored,default) if compare_defaults else (widget.field_value,flags,stored) if compare_stored_flags else (widget.field_value,flags)
    return found


def compare(before,after,names,*,compare_flags=False,compare_stored_flags=False, compare_defaults=False):
    if (not names or len(names)>32 or any(not isinstance(n,str) or not n or len(n)>256 for n in names)
            or len(set(names))!=len(names)):
        raise ValueError("expected 1..32 distinct explicitly named text widgets")
    a,b=inventory(before,names,compare_flags=compare_flags,compare_stored_flags=compare_stored_flags,compare_defaults=compare_defaults),inventory(after,names,compare_flags=compare_flags,compare_stored_flags=compare_stored_flags,compare_defaults=compare_defaults)
    if set(a)!=set(names):
        raise ValueError("requested reference widget unavailable")
    if compare_stored_flags and any(a[n][2][0]!="integer" for n in names):
        raise ValueError("explicit integer reference flag required")
    if compare_defaults and any(a[n][3][0]!="text" for n in names):
        raise ValueError("explicit direct text reference default required")
    rows=[]
    for n in names:
        row={"field":n,"status":"missing" if n not in b else "same" if a[n][0]==b[n][0] else "changed"}
        if compare_flags:
            row["flags_status"]="missing" if n not in b else "same" if a[n][1]==b[n][1] else "changed"
        if compare_stored_flags:
            if n not in b: state="missing"
            elif b[n][2][0]!="integer": state=b[n][2][0]
            else: state="same" if a[n][2]==b[n][2] else "changed"
            row["stored_flags_status"]=state
        if compare_defaults:
            if n not in b:state="missing"
            elif b[n][3][0]!="text":state=b[n][3][0]
            else:state="same" if a[n][3]==b[n][3] else "changed"
            row["default_status"]=state
        rows.append(row)
    return {"scope":"selected_text_widget_values_and_explicit_default_text"+("_and_stored_flags" if compare_stored_flags else "")+("_and_reported_flags" if compare_flags else "") if compare_defaults else "selected_text_widget_values_and_reported_and_explicit_stored_flags" if compare_stored_flags and compare_flags else "selected_text_widget_values_and_explicit_stored_flags" if compare_stored_flags else "selected_reported_text_widget_values_and_flags" if compare_flags else "selected_reported_text_widget_values",
            "matches":all(r["status"]=="same" and r.get("flags_status","same")=="same" and r.get("stored_flags_status","same")=="same" and r.get("default_status","same")=="same" for r in rows),
            "fields":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path)
    p.add_argument("--field",action="append",required=True)
    p.add_argument("--compare-flags",action="store_true",help="also compare parser-reported field flags")
    p.add_argument("--compare-stored-flags",action="store_true",help="require explicit direct integer flags in reference and received PDF (standalone text fields only)")
    p.add_argument("--compare-defaults",action="store_true",help="also require exact explicitly stored direct default text (standalone text fields only)")
    args=p.parse_args()
    try:
        import pymupdf
    except ImportError as exc:
        p.error(str(exc))
    try:
        result=compare(args.before,args.after,args.field,compare_flags=args.compare_flags,compare_stored_flags=args.compare_stored_flags,compare_defaults=args.compare_defaults)
    except Exception as exc:
        # Do not disclose values from source/parser exceptions.
        p.error("text widget review unavailable ("+type(exc).__name__+")")
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
