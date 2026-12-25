"""Explicit reviewer-declared PDF pair; no automatic match or approval."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import re

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageDraw

from pair_receipt import digests
from pair_pixel_overlay import draw_mask, compose, COLORS
from pixel_registration_replay import register

SCHEMA = "manual-overlay-v1"
OUTPUTS = ("manual-overlay.png","manual-overlay.json")


def write_json(path, value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2)
        f.write("\n")


def crop_mask(mask, box):
    if not isinstance(box, (list, tuple)) or len(box) != 4 or any(type(v) is not int for v in box):
        raise ValueError("region requires four integer pixel coordinates x0 y0 x1 y1")
    x0,y0,x1,y1=box
    h,w=mask.shape
    if not (0<=x0<x1<=w and 0<=y0<y1<=h):
        raise ValueError("region outside rendered page or empty")
    return mask[y0:y1,x0:x1]


def region_context(old_mask,new_mask,old_box,new_box,overlay):
    # Keep page context in the image itself, so a shared crop cannot be confused
    # with the whole-sheet overlay. Counts refer only to the selected crop.
    thumbnails=[]
    for mask,box,color in ((old_mask,old_box,(190,45,54)),(new_mask,new_box,(35,101,190))):
        h,w=mask.shape
        ratio=min(1,520/w)
        thumb=Image.fromarray(np.where(mask,0,255).astype(np.uint8)).convert("RGB")
        thumb=thumb.resize((max(1,round(w*ratio)),max(1,round(h*ratio))),Image.Resampling.LANCZOS)
        scale_x,scale_y=thumb.width/w,thumb.height/h
        x0,y0,x1,y1=box
        draw=ImageDraw.Draw(thumb)
        l=min(thumb.width-1,round(x0*scale_x))
        t=min(thumb.height-1,round(y0*scale_y))
        r=max(l,min(thumb.width-1,round(x1*scale_x)-1))
        b=max(t,min(thumb.height-1,round(y1*scale_y)-1))
        draw.rectangle((l,t,r,b),outline=color,width=3)
        thumbnails.append(thumb)
    margin=20
    row_w=sum(im.width for im in thumbnails)+margin
    row_h=max(im.height for im in thumbnails)
    width=max(760,row_w+2*margin,overlay.width+2*margin)
    height=margin+52+row_h+54+overlay.height+margin
    canvas=Image.new("RGB",(width,height),"white")
    draw=ImageDraw.Draw(canvas)
    draw.text((margin,margin),"SELECTED REGIONS ONLY - manual comparison, not whole-page changes",fill=(25,35,45))
    draw.text((margin,margin+14),f"Compared {overlay.width*overlay.height:,} pixels of {old_mask.size:,} per page; all others unexamined.",fill=(25,35,45))
    x=margin
    for label,thumb,box in zip(("BEFORE","AFTER"),thumbnails,(old_box,new_box)):
        draw.text((x,margin+28),f"{label} box {tuple(box)}",fill=(25,35,45))
        canvas.paste(thumb,(x,margin+52))
        x+=thumb.width+margin
    y=margin+52+row_h+13
    draw.text((margin,y),"CROP OVERLAY - red: old only; blue: new only; dark: shared ink",fill=(25,35,45))
    canvas.paste(overlay,(margin,y+30))
    return canvas


def run(before,after,out,i,j,*,rotation=0,ignore_annotations=False,dy=0,dx=0,
        before_box=None,after_box=None):
    if rotation not in (0,90,180,270) or type(i) is not int or type(j) is not int:
        raise ValueError("explicit integer page numbers and quarter-turn rotation required")
    if (before_box is None)!=(after_box is None):
        raise ValueError("declare both regions, or neither")
    if before_box is not None and (dx or dy):
        raise ValueError("region coordinates already declare correspondence; do not also shift")
    if out.exists():
        raise ValueError("choose a new output directory")
    inputs={"before":before,"after":after}
    source_digests=digests(inputs)
    with pdfium.PdfDocument(before) as a,pdfium.PdfDocument(after) as b:
        counts=[len(a),len(b)]
        if not 1<=i<=counts[0] or not 1<=j<=counts[1]:
            raise ValueError("declared page number outside input PDF")
        with closing(a[i-1]) as old,closing(b[j-1]) as new:
            size,new_size=old.get_size(),new.get_size()
            rotated=new_size[::-1] if rotation in (90,270) else new_size
            if size!=rotated or not all(math.isfinite(x) and x>0 for x in size):
                raise ValueError("reported page dimensions differ after declared rotation")
            scale=min(2,1200/max(size))
            old_mask=draw_mask(old,scale,not ignore_annotations)
            new_mask=np.rot90(draw_mask(new,scale,not ignore_annotations),rotation//90)
    candidate=register(old_mask,new_mask)
    region=None
    if before_box is None:
        image,ink=compose(old_mask,new_mask,dy,dx)
    else:
        a_crop=crop_mask(old_mask,before_box)
        b_crop=crop_mask(new_mask,after_box)
        if a_crop.shape!=b_crop.shape:
            raise ValueError("declared regions must have the same raster dimensions")
        cropped,ink=compose(a_crop,b_crop,0,0)
        image=region_context(old_mask,new_mask,before_box,after_box,cropped)
        region={"before_xyxy":list(before_box),"after_xyxy":list(after_box),
                "raster_width_height":[old_mask.shape[1],old_mask.shape[0]],
                "compared_pixels":int(a_crop.size),
                "unexamined_pixels_per_page":int(old_mask.size-a_crop.size),
                "coordinates":"rendered pixels; after declared rotation; half-open boxes",
                "origin":"reviewer_declared"}
    if digests(inputs)!=source_digests:
        raise ValueError("input bytes changed during rendering")
    result={"schema":SCHEMA,"pair_origin":"reviewer_declared","manual_review_required":True,
            "before_page":i,"after_page":j,"input_page_counts":counts,
            "rotate_after_ccw":rotation,"manual_shift_pixels":{"dy":dy,"dx":dx},
            "draw_annots":not ignore_annotations,"pdfium_scale":scale,"ink_threshold":170,
            "candidate_registration":candidate,"color_counts":ink,"legend_rgb":COLORS,
            "scope":"declared pair only; rendered binary ink, not automatic match or design approval"}
    if region is not None:
        result["region"]=region
        result["candidate_registration_scope"]="full_page_not_applied_to_region"
        result["scope"]="reviewer-declared selected regions only; no whole-page or design-change conclusion"
    out.mkdir(exist_ok=False)
    image.save(out/OUTPUTS[0])
    write_json(out/OUTPUTS[1],result)
    # Recheck immediately before making the receipt authoritative.
    if digests(inputs)!=source_digests:
        raise ValueError("input bytes changed; overlay not receipted")
    write_json(out/"receipt.json",{"schema":SCHEMA,
              "sha256":{**source_digests,**digests({n:out/n for n in OUTPUTS})}})
    return result


def verify(before,after,out):
    saved=json.loads((out/"receipt.json").read_text(encoding="utf-8"))
    paths={"before":before,"after":after,**{n:out/n for n in OUTPUTS}}
    if not isinstance(saved,dict) or saved.get("schema")!=SCHEMA:
        raise ValueError("invalid manual overlay receipt")
    expected=saved.get("sha256")
    if (not isinstance(expected,dict) or set(expected)!=set(paths)
            or any(not isinstance(v,str) or not re.fullmatch(r"[0-9a-f]{64}",v) for v in expected.values())):
        raise ValueError("invalid receipt roles or digests")
    current=digests(paths)
    return [key for key in paths if current[key]!=expected[key]]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("run","verify"):
        parser=sub.add_parser(action)
        parser.add_argument("before",type=Path)
        parser.add_argument("after",type=Path)
        parser.add_argument("--out",required=True,type=Path)
        if action=="run":
            parser.add_argument("--before-page",required=True,type=int)
            parser.add_argument("--after-page",required=True,type=int)
            parser.add_argument("--rotate-after-ccw",type=int,choices=(0,90,180,270),default=0)
            parser.add_argument("--ignore-pdf-annotations",action="store_true")
            parser.add_argument("--dy",type=int,default=0)
            parser.add_argument("--dx",type=int,default=0)
            parser.add_argument("--before-box",type=int,nargs=4,metavar=("X0","Y0","X1","Y1"))
            parser.add_argument("--after-box",type=int,nargs=4,metavar=("X0","Y0","X1","Y1"))
    a=p.parse_args()
    try:
        if a.action=="run":
            print(json.dumps(run(a.before,a.after,a.out,a.before_page,a.after_page,
                                 rotation=a.rotate_after_ccw,ignore_annotations=a.ignore_pdf_annotations,
                                 dy=a.dy,dx=a.dx,before_box=a.before_box,after_box=a.after_box),indent=2))
            return 0
        changed=verify(a.before,a.after,a.out)
        print(json.dumps({"changed":changed,"matched":not changed},indent=2))
        return int(bool(changed))
    except (OSError,ValueError,TypeError,KeyError,pdfium.PdfiumError) as e:
        p.exit(2,f"Cannot finalize declared-pair overlay: {e}\n")


if __name__=="__main__":
    raise SystemExit(main())
