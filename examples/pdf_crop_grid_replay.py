"""Synthetic whole-cell crop comparisons using two native PDF reader versions."""
import io,json
from itertools import product
from examples.pdf_crop_grid_receipt import review
def pdf_bytes(rows,cols,style,blank,window=None):
    from reportlab.pdfgen.canvas import Canvas
    f=io.BytesIO()
    c=Canvas(f,pagesize=(400,400))
    # Row and column indices remain tied to the original source grid.
    r0,r1,k0,k1=window or (0,rows,0,cols)
    x=lambda k: 50+55*k
    y=lambda r: 300-40*r
    xs=[x(k) for k in range(k0,k1+1)]
    ys=[y(r) for r in range(r1,r0-1,-1)]
    if style=="lines":
        for X in xs:c.line(X,ys[0],X,ys[-1])
        for Y in ys:c.line(xs[0],Y,xs[-1],Y)
    else:
        p=c.beginPath()
        p.moveTo(xs[0],ys[0]);p.lineTo(xs[-1],ys[0]);p.lineTo(xs[-1],ys[-1]);p.lineTo(xs[0],ys[-1]);p.lineTo(xs[0],ys[0])
        for X in xs[1:-1]:
            p.lineTo(X,ys[0]);p.lineTo(X,ys[-1]);p.lineTo(xs[0],ys[-1]);p.lineTo(xs[0],ys[0])
        for Y in ys[1:-1]:
            p.lineTo(xs[0],Y);p.lineTo(xs[-1],Y);p.lineTo(xs[0],Y);p.lineTo(xs[0],ys[0])
        c.drawPath(p)
    for r in range(r0,r1):
        for k in range(k0,k1):
            label=cell(r,k,blank)
            if label:c.drawString(x(k)+8,y(r+1)+12,label)
    c.save()
    return f.getvalue()
def cell(r,k,blank):return "" if blank and (r+k)%3==1 else f"R{r}C{k}"
def bounds(window):
    r0,r1,k0,k1=window
    return (50+55*k0,100+40*r0,50+55*k1,100+40*r1)
def observe(page,expected,crop):
    tables=page.extract_tables()
    edges=[(e["x0"],e["top"],e["x1"],e["bottom"]) for e in page.edges]
    return review(expected,tables,crop,edges),tables
def replay():
    import pdfplumber,reportlab
    result={style:{"cases":0,"exact_grid":0,"cases_with_escaped_edges":0,"accepted":0,"equal_counts_wrong":0} for style in ("lines","connected","redrawn")}
    examples=[]
    for (rows,cols),blank in product(((3,3),(3,4)),(False,True)):
        docs={style:pdfplumber.open(io.BytesIO(pdf_bytes(rows,cols,style,blank))) for style in ("lines","connected")}
        try:
            for r0,r1,k0,k1 in product(range(rows),range(1,rows+1),range(cols),range(1,cols+1)):
                if r1<=r0 or k1<=k0 or (r1-r0)*(k1-k0)<2:continue
                window=(r0,r1,k0,k1)
                expected=[[cell(r,k,blank) for k in range(k0,k1)] for r in range(r0,r1)]
                crop=bounds(window)
                for style in result:
                    if style=="redrawn":
                        with pdfplumber.open(io.BytesIO(pdf_bytes(rows,cols,"lines",blank,window))) as d:
                            receipt,tables=observe(d.pages[0],expected,crop)
                    else:
                        receipt,tables=observe(docs[style].pages[0].crop(crop),expected,crop)
                    counts=result[style]
                    counts["cases"]+=1
                    counts["exact_grid"]+=receipt["exact_cell_grid"]
                    counts["cases_with_escaped_edges"]+=receipt["escaped_edges"]>0
                    counts["accepted"]+=receipt["accepted"]
                    counts["equal_counts_wrong"]+=not receipt["exact_cell_grid"] and sum(len(row) for tb in tables for row in tb)==len(expected)*len(expected[0])
                    if style=="connected" and not receipt["accepted"] and len(examples)<4:
                        examples.append({"shape":[rows,cols],"blank":blank,"window":window,"expected":expected,"observed":tables,"receipt":receipt})
        finally:
            for d in docs.values():d.close()
    return {"pdfplumber":pdfplumber.__version__,"reportlab":reportlab.Version,"results":result,"examples":examples}
if __name__=="__main__": print(json.dumps(replay(),sort_keys=True))
