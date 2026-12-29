"""Independent single-page numeric comb field extraction and cell-position receipt."""
import math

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
        widgets=[w for w in page.widgets() if w.field_name==name]
        if len(widgets)!=1:raise ValueError("unique widget required")
        widget=widgets[0]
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
        pixels=raster.samples; populated=[False]*cells
        for row in range(raster.height):
            for col in range(raster.width):
                offset=(row*raster.width+col)*raster.n
                if max(pixels[offset:offset+3])<100:
                    pos=(raster.x+col+.5)/2
                    i=int((pos-x0)/step)
                    if 0<=i<cells:populated[i]=True
        return {"matched":declaration and all(correct) and all(populated),"stored_value_matches":declaration,
                "correct_cells":sum(correct),"cells":cells,"extracted_digits":"".join(c for slot in slots for c,_ in slot),
                "ink_cells":sum(populated)}
