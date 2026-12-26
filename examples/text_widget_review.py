"""Compare explicitly selected reported PDF text-widget values without revealing them."""
import argparse
import json
from pathlib import Path


def inventory(path, names):
    import pymupdf
    if not path.is_file() or path.stat().st_size>32*1024*1024:
        raise ValueError("expected a trusted local PDF of at most 32 MiB")
    found={}
    count=0
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or doc.page_count>1000:
            raise ValueError("accessible bounded PDF required")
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
                found[name]=widget.field_value
    return found


def compare(before,after,names):
    if (not names or len(names)>32 or any(not isinstance(n,str) or not n or len(n)>256 for n in names)
            or len(set(names))!=len(names)):
        raise ValueError("expected 1..32 distinct explicitly named text widgets")
    a,b=inventory(before,names),inventory(after,names)
    if set(a)!=set(names):
        raise ValueError("requested reference widget unavailable")
    rows=[{"field":n,"status":"missing" if n not in b else "same" if a[n]==b[n] else "changed"}
          for n in names]
    return {"scope":"selected_reported_text_widget_values","matches":all(r["status"]=="same" for r in rows),
            "fields":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path)
    p.add_argument("--field",action="append",required=True)
    args=p.parse_args()
    try:
        import pymupdf
    except ImportError as exc:
        p.error(str(exc))
    try:
        result=compare(args.before,args.after,args.field)
    except (OSError,ValueError,RuntimeError,TypeError,pymupdf.FileDataError) as exc:
        # Do not disclose values from source/parser exceptions.
        p.error("text widget review unavailable ("+type(exc).__name__+")")
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
