"""Read-only exact PDF text-span paint-mode evidence, not a visibility oracle."""
import argparse
import json
import math
from pathlib import Path
import sys


def span_modes(spans,label):
    if not isinstance(label,str) or not label or not label.isascii() or not label.isprintable() or len(label)>128:
        raise ValueError("expected a short exact printable ASCII label")
    counts={"ignored_text":0,"zero_opacity":0,"paint_mode_candidate":0,"unclassified":0}
    for i,span in enumerate(spans):
        if i>=100000:
            raise ValueError("span budget exceeded")
        chars=span.get("chars",())
        if len(chars)!=len(label):continue
        try:
            text="".join(chr(ch[0]) for ch in chars)
        except (ValueError,TypeError,IndexError):
            continue
        if text!=label:continue
        mode=span.get("type");opacity=span.get("opacity")
        if mode==3:
            counts["ignored_text"]+=1
        elif isinstance(opacity,(float,int)) and math.isfinite(opacity) and opacity==0:
            counts["zero_opacity"]+=1
        elif mode in (0,1) and isinstance(opacity,(float,int)) and math.isfinite(opacity) and 0<opacity<=1:
            counts["paint_mode_candidate"]+=1
        else:
            counts["unclassified"]+=1
    return {"exact_span_count":sum(counts.values()),**counts,"visibility_certified":False}


def review(path,page,label):
    import pymupdf
    if not path.is_file() or path.stat().st_size>64*1024*1024:
        raise ValueError("expected small trusted local PDF")
    with pymupdf.open(path) as document:
        if not document.is_pdf or document.needs_pass or type(page) is not int or not 1<=page<=document.page_count:
            raise ValueError("unsupported PDF or page")
        return {"page":page,**span_modes(document[page-1].get_texttrace(),label)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("--page",type=int,required=True)
    p.add_argument("--label",required=True)
    a=p.parse_args()
    try:
        import pymupdf
        result=review(a.pdf,a.page,a.label)
    except (ImportError,OSError,ValueError,RuntimeError) as exc:
        print(f"Review unavailable: {type(exc).__name__}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2));return 0


if __name__=="__main__":
    raise SystemExit(main())
