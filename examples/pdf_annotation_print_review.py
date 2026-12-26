"""Compare one explicitly selected PDF page in PDFium screen and printing-flag rasters."""
import argparse
import json
import math
from pathlib import Path

MAX_BYTES=32*1024*1024


def render(path,number):
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    import numpy as np
    if not path.is_file() or type(number) is not int or number<1:
        raise ValueError("expected bounded local PDF and physical page number")
    with path.open("rb") as stream:
        data=stream.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("PDF exceeds review budget")
    result={}
    with pdfium.PdfDocument(data) as doc:
        if len(doc)>1000 or number>len(doc):
            raise ValueError("page unavailable or document outside scope")
        page=doc[number-1]
        try:
            w,h=page.get_width(),page.get_height()
            if not all(math.isfinite(v) and 0<v<=2048 for v in (w,h)):
                raise ValueError("page dimension outside 72-DPI raster budget")
            for name,annots,flags in (("screen_base",False,0),("screen",True,0),
                                      ("printing_base",False,raw.FPDF_PRINTING),
                                      ("printing",True,raw.FPDF_PRINTING)):
                bitmap=page.render(scale=1,draw_annots=annots,extra_flags=flags,may_draw_forms=False)
                try:
                    result[name]=np.array(bitmap.to_pil().convert("RGB"),copy=True)
                finally:
                    bitmap.close()
        finally:
            page.close()
    return result


def difference(a,b):
    import numpy as np
    if a.shape!=b.shape:
        return {"matches":False,"different_pixels":None}
    count=int(np.count_nonzero(np.any(a!=b,axis=2)))
    return {"matches":count==0,"different_pixels":count}


def compare(before,after,reference_page,delivered_page,scope):
    if scope not in ("screen","printing","both"):
        raise ValueError("choose explicit comparison scope")
    a,b=render(before,reference_page),render(after,delivered_page)
    modes={name:difference(a[name],b[name]) for name in a}
    return {"scope":scope,"reference_page":reference_page,"delivered_page":delivered_page,
            "raster_dpi_nominal":72,"modes":modes,
            "reference_annotation_delta":{k:difference(a[k+"_base"],a[k]) for k in ("screen","printing")},
            "delivered_annotation_delta":{k:difference(b[k+"_base"],b[k]) for k in ("screen","printing")},
            "matches":modes[scope]["matches"] if scope!="both" else
            modes["screen"]["matches"] and modes["printing"]["matches"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path)
    p.add_argument("--reference-page",required=True,type=int)
    p.add_argument("--delivered-page",required=True,type=int)
    p.add_argument("--scope",required=True,choices=("screen","printing","both"))
    a=p.parse_args()
    try:
        from pypdfium2 import PdfiumError
    except ImportError:
        p.exit(2,"optional PDFium unavailable\n")
    try:r=compare(a.before,a.after,a.reference_page,a.delivered_page,a.scope)
    except (OSError,ValueError,TypeError,ImportError,PdfiumError,RuntimeError):
        p.exit(2,"PDF raster review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
