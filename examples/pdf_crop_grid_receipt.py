"""Independent row/column and edge-containment receipt for ordinary PDF grids."""
import math

def review(expected, tables, crop, edges, *, tolerance=1e-6):
    if not expected or not expected[0] or any(len(row)!=len(expected[0]) for row in expected):
        raise ValueError("expected nonempty rectangular grid")
    if any(type(value) is not str for row in expected for value in row):
        raise ValueError("expected text cells, use empty string for intended blanks")
    if len(crop)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in crop):
        raise ValueError("invalid crop bounds")
    if not math.isfinite(tolerance) or tolerance<0:
        raise ValueError("invalid tolerance")
    x0,y0,x1,y1=crop
    if x0>=x1 or y0>=y1: raise ValueError("crop must have positive area")
    escaped=0
    for edge in edges:
        if len(edge)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in edge):
            raise ValueError("invalid edge bounds")
        a,b,c,d=edge
        if a>c or b>d: raise ValueError("reversed edge bounds")
        escaped+=a<x0-tolerance or b<y0-tolerance or c>x1+tolerance or d>y1+tolerance
    exact=tables==[expected]
    return {"accepted":exact and not escaped,"exact_cell_grid":exact,"escaped_edges":escaped}
