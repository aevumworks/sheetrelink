"""Independent single-page numeric comb field extraction and cell-position receipt."""
import math


def _ink_cells(pixels, bare, width, height, channels, raster_x, x0, step, cells):
    # A byte-identical row cannot contain newly darkened foreground.
    # Cache the exact original column-to-cell mapping and stop only when
    # every Boolean cell result has already become true.
    if not width or not height:
        return [False]*cells
    stride=width*channels
    columns=[int(((raster_x+col+.5)/2-x0)/step) for col in range(width)]
    populated=[False]*cells
    remaining=cells
    for start in range(0,height*stride,stride):
        stop=start+stride
        if pixels[start:stop]==bare[start:stop]:
            continue
        for col,i in enumerate(columns):
            if not 0<=i<cells or populated[i]:
                continue
            offset=start+col*channels
            if max(pixels[offset:offset+3])<100 and max(bare[offset:offset+3])>=100:
                populated[i]=True
                remaining-=1
                if not remaining:
                    return populated
    return populated

def review(data, name, expected, rect, cells):
    import fitz
    if type(data) is not bytes or not 1<=len(data)<=32*1024*1024 or type(name) is not str or not 1<=len(name)<=256:
        raise ValueError("bounded PDF and field name required")
    if type(expected) is not str or not expected.isascii() or not expected.isdigit() or type(cells) is not int or cells!=len(expected) or not 1<=cells<=32:
        raise ValueError("fully occupied numeric comb policy")
    if len(rect)!=4 or not all(type(v) in (float,int) and math.isfinite(v) for v in rect):
        raise ValueError("approved rectangle")
    x0,y0,x1,y1=rect
    if not 4<x1-x0<=4096 or not 4<y1-y0<=512:raise ValueError("approved rectangle")
    step=(x1-x0)/cells
    with fitz.open(stream=data,filetype="pdf") as doc:
        if len(doc)!=1 or doc[0].rotation:raise ValueError("single unrotated page")
        page=doc[0]
        if not page.rect.contains(fitz.Rect(rect)):raise ValueError("approved rectangle outside page")
        all_widgets=list(page.widgets())
        widgets=[w for w in all_widgets if w.field_name==name]
        if len(widgets)!=1:raise ValueError("unique widget required")
        widget=widgets[0]
        target=fitz.Rect(rect)
        if any(w.xref!=widget.xref and w.rect.intersects(target) for w in all_widgets):
            raise ValueError("overlapping widgets")
        if any(a.rect.intersects(target) for a in (page.annots() or ())):
            raise ValueError("overlapping annotation")
        declaration=(widget.field_value==expected and bool(widget.field_flags & (1<<24)) and widget.text_maxlen==cells
                     and all(abs(a-b)<=.1 for a,b in zip(widget.rect,rect)))
        slots=[[] for _ in range(cells)]
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines",[]):
                for span in line["spans"]:
                    for ch in span["chars"]:
                        left,top,right,bottom=ch["bbox"];cx=(left+right)/2;cy=(top+bottom)/2
                        if x0<=cx<x1 and y0<=cy<y1 and not ch["c"].isspace():
                            i=int((cx-x0)/step)
                            slots[i].append((ch["c"],abs(cx-(x0+(i+.5)*step))<=step*.15 and left>=x0+i*step-.1 and right<=x0+(i+1)*step+.1))
        correct=[v==[(c,True)] for v,c in zip(slots,expected)]
        # Raster corroboration: independent dark foreground per cell, excluding border.
        raster=page.get_pixmap(matrix=fitz.Matrix(2,2),clip=fitz.Rect(x0+2,y0+2,x1-2,y1-2),alpha=False,annots=True)
        background=page.get_pixmap(matrix=fitz.Matrix(2,2),clip=fitz.Rect(x0+2,y0+2,x1-2,y1-2),alpha=False,annots=False)
        if (background.x,background.y,background.width,background.height,background.n)!=(raster.x,raster.y,raster.width,raster.height,raster.n):
            raise ValueError("raster geometry differs")
        populated=_ink_cells(raster.samples,background.samples,raster.width,raster.height,
                             raster.n,raster.x,x0,step,cells)
        return {"matched":declaration and all(correct) and all(populated),"stored_value_matches":declaration,
                "correct_cells":sum(correct),"cells":cells,"extracted_digits":"".join(c for slot in slots for c,_ in slot),
                "ink_cells":sum(populated)}


def verify_file(data, plan_bytes, pin):
    import hashlib,json
    if type(plan_bytes) is not bytes or not 1<=len(plan_bytes)<=8192 or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved policy digest")
    def unique(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    def invalid(_):raise ValueError("nonfinite JSON")
    plan=json.loads(plan_bytes.decode("utf8"),object_pairs_hook=unique,parse_constant=invalid)
    if type(plan) is not dict or type(plan.get("rect")) is not list:
        raise ValueError("approved field policy")
    if set(plan)=={"name","expected","rect","cells"}:
        report=review(data,**plan)
        # Do not expose user digits in CLI output.
        del report["extracted_digits"]
    elif set(plan)=={"profile","name","expected","rect","cells","page"} and plan["profile"]=="isolated-ascii-geometry-v1":
        from .pdf_comb_geometry import review as geometry
        report=geometry(data,**{k:v for k,v in plan.items() if k!="profile"})
    else:
        raise ValueError("approved field policy")
    return report|{"approved_sha256":pin,"pdf_sha256":hashlib.sha256(data).hexdigest()}

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("approved",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        with a.pdf.open("rb") as f:data=f.read(32*1024*1024+1)
        with a.approved.open("rb") as f:plan=f.read(8193)
        r=verify_file(data,plan,a.require_approved_sha256)
    except (ValueError,TypeError,OSError,RuntimeError,ImportError,OverflowError,RecursionError,KeyError,IndexError):
        p.exit(2,"PDF comb appearance evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])

if __name__=="__main__":
    raise SystemExit(main())
