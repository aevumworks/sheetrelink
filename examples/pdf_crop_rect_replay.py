"""Reproduce native draw_rect on rotated offset pages with independent PDF and raster checks."""
import io
import itertools
import json
import pymupdf as pm
import pypdf
from pypdf.generic import NameObject,NumberObject,RectangleObject,DecodedStreamObject
from pdf_crop_rect_coordinates import coordinate_receipt

def create(media,crop,rot,expected=None):
    w=pypdf.PdfWriter()
    p=w.add_blank_page(width=media[2]-media[0],height=media[3]-media[1])
    p.mediabox=RectangleObject(media);p.cropbox=RectangleObject(crop)
    p[NameObject("/Rotate")]=NumberObject(rot)
    if expected is not None:
        stream=DecodedStreamObject()
        stream.set_data(("q 1 0 0 rg "+" ".join(map(str,expected))+" re f Q\n").encode("ascii"))
        p[NameObject("/Contents")]=w._add_object(stream)
    f=io.BytesIO();w.write(f);return f.getvalue()

def actual(raw):
    r=pypdf.PdfReader(io.BytesIO(raw)).pages[0]
    operands=[list(map(float,args)) for args,op in r.get_contents().operations if op==b"re"]
    assert len(operands)==1
    with pm.open(stream=raw,filetype="pdf") as doc:
        pix=doc[0].get_pixmap(matrix=pm.Matrix(1,1),alpha=False,colorspace=pm.csRGB)
        w,h=pix.width,pix.height
        data=pix.samples
        points=[]
        # Red pixels exactly; integer boundaries and zero stroke.
        for i in range(0,len(data),3):
            if data[i:i+3]==b"\xff\x00\x00":
                n=i//3;points.append((n%w,n//w))
        bbox=([min(x for x,y in points),min(y for x,y in points),
               max(x for x,y in points)+1,max(y for x,y in points)+1] if points else None)
    return {"pdf_re":operands[0],"raster_bbox":bbox,"raster_size":[w,h]}

def observe():
    layouts={
        "zero":((0,0,400,600),(0,0,400,600)),
        "positive":((10,100,410,700),(10,100,410,700)),
        "negative":((-50,-70,350,530),(-50,-70,350,530)),
        "inset":((10,100,410,700),(30,140,380,650)),
    }
    rects=((20,30,70,80),(60,160,110,260),(30,350,80,450))
    results={}
    for name,(media,crop) in layouts.items():
        for rot in (0,90,180,270):
            counts={"cases":0,"native_pdf_wrong":0,"native_raster_wrong":0,"explicit_wrong":0}
            for rect in rects:
                expected=coordinate_receipt(media,crop,rect,rot)
                raw=create(media,crop,rot)
                with pm.open(stream=raw,filetype="pdf") as doc:
                    doc[0].draw_rect(pm.Rect(rect),color=None,fill=(1,0,0),width=0)
                    native=actual(doc.tobytes())
                explicit=actual(create(media,crop,rot,expected["pdf_re"]))
                counts["cases"]+=1
                counts["native_pdf_wrong"]+=native["pdf_re"]!=expected["pdf_re"]
                counts["native_raster_wrong"]+=native["raster_bbox"]!=expected["raster_bbox"] or native["raster_size"]!=expected["raster_size"]
                counts["explicit_wrong"]+=explicit!=expected
            results[f"{name}/{rot}"]=counts
    return {"pymupdf":pm.VersionBind,"pypdf":pypdf.__version__,"cases":results}

if __name__=="__main__":print(json.dumps(observe(),sort_keys=True,indent=2))
