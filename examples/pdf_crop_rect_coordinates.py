"""Exact PDF placement of an integer crop-local rectangle (default user unit).

Top-left crop-local coordinates before rotation, PDF lower-left user space.
No arbitrary CTM, inherited box resolution, UserUnit or annotation editing.
"""
def integer_box(values):
    if type(values) not in (tuple,list) or len(values)!=4 or any(type(v) is not int for v in values):
        raise ValueError("four integer coordinates required")
    x0,y0,x1,y1=values
    if x0>=x1 or y0>=y1:raise ValueError("nonempty box required")
    return x0,y0,x1,y1

def coordinate_receipt(media,crop,rect,rotation):
    mx0,my0,mx1,my1=integer_box(media)
    cx0,cy0,cx1,cy1=integer_box(crop)
    x0,y0,x1,y1=integer_box(rect)
    w,h=cx1-cx0,cy1-cy0
    if not (mx0<=cx0<cx1<=mx1 and my0<=cy0<cy1<=my1 and 0<=x0<x1<=w and 0<=y0<y1<=h):
        raise ValueError("crop and rectangle must be contained")
    if type(rotation) is not int or rotation not in (0,90,180,270):
        raise ValueError("right-angle rotation required")
    pdf=[cx0+x0,cy1-y1,x1-x0,y1-y0]
    visual={0:[x0,y0,x1,y1],90:[h-y1,x0,h-y0,x1],
            180:[w-x1,h-y1,w-x0,h-y0],270:[y0,w-x1,y1,w-x0]}[rotation]
    return {"pdf_re":pdf,"raster_bbox":visual,"raster_size":[w,h] if rotation in (0,180) else [h,w]}
