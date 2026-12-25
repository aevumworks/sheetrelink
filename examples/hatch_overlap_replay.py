"""Controlled vector-PDF replay: flattened hatch can conceal a genuine edit."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from reportlab.pdfgen.canvas import Canvas

from pair_pixel_overlay import draw_mask, compose
from revision_review_packet import packet

SIZE = (600,400)
WINDOW = (100,100,300,220)


def drawing(path, moved, hatched):
    c=Canvas(str(path),pagesize=SIZE,invariant=True,pageCompression=1)
    c.setLineWidth(1)
    c.rect(25,25,550,350)
    c.setFont("Helvetica",12)
    c.drawString(45,350,"FICTIONAL PLAN / FIXED REFERENCE")
    for x in (45,340,460):
        c.rect(x,70,85,230)
        c.circle(x+42,185,18)
        c.line(x,110,x+85,110)
    c.setLineWidth(2)
    c.line(100,95,300,95)
    c.line(100,225,300,225)
    # A discrete geometry mark moves; no other geometry changes.
    c.rect(180+(30 if moved else 0),120,4,83,stroke=0,fill=1)
    if hatched:
        x0,y0,x1,y1=WINDOW
        c.saveState()
        region=c.beginPath();region.rect(x0,y0,x1-x0,y1-y0)
        c.clipPath(region,stroke=0,fill=0)
        c.setLineWidth(.8)
        for x in range(x0-(y1-y0),x1,6):
            c.line(x,y0,x+(y1-y0),y1)
        c.restoreState()
    c.showPage();c.save()


def mask(path,draw_annots):
    with pdfium.PdfDocument(path) as d,closing(d[0]) as page:
        return draw_mask(page,2,draw_annots)


def replay(out):
    out.mkdir(exist_ok=False)
    paths={}
    for name,moved,hatched in (("base",False,False),("move",True,False),
                               ("hatch",False,True),("both",True,True)):
        paths[name]=out/(name+".pdf")
        drawing(paths[name],moved,hatched)
    masks={name:mask(p,True) for name,p in paths.items()}
    if not all(np.array_equal(v,mask(paths[k],False)) for k,v in masks.items()):
        raise ValueError("unexpected annotation-render difference in flattened fixture")
    base=masks["base"]
    deltas={k:base^v for k,v in masks.items()}
    geometry=deltas["move"]
    both=deltas["both"]
    hh=masks["hatch"]^masks["both"]
    yy,xx=np.indices(base.shape)
    x=(xx+.5)/2; y=SIZE[1]-(yy+.5)/2
    x0,y0,x1,y1=WINDOW
    inside=(x>=x0)&(x<x1)&(y>=y0)&(y<y1)
    counts={k:int(v.sum()) for k,v in deltas.items()}
    for name,v in masks.items():
        image,_=compose(base,v,0,0)
        image.save(out/(name+"-overlay.png"))
    # Exercise the unchanged delivered pipeline, not just its primitive.
    p=packet(paths["base"],paths["both"],out/"packet")
    mapping=json.loads((out/"packet"/"mapping"/"pairs.json").read_text())
    candidate=mapping["before"][0]
    final=None
    if p["overlays"]:
        overlay=json.loads((out/"packet"/p["overlays"][0]["json"]).read_text())
        final={"different_pixels":overlay["color_counts"]["old_only"]+overlay["color_counts"]["new_only"],
               "rotation":overlay["rotate_after_ccw"],"manual_shift":overlay["manual_shift_pixels"]}
    return {"raster_size":list(base.shape[::-1]),
            "base_relative_changed_pixels":counts,
            "geometry_change_pixels_hidden_in_combined_overlay":int((geometry&~both).sum()),
            "geometry_change_pixels_outside_hatch_window":int((geometry&~inside).sum()),
            "geometry_change_pixels_when_both_versions_hatched":int(hh.sum()),
            "ignore_pdf_annotations_changes_any_mask":False,
            "packet_status":p["status"],"packet_overlay":final,
            "default_pair_state":candidate["state"],
            "default_pair_score":candidate["candidates"][0]["score"],
            "default_min_score":mapping["thresholds"]["score"],
            "scope":"fictional plot and rendered ink only; no general CAD semantic classification"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    print(json.dumps(replay(args.out),indent=2))
