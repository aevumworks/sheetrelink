"""Explicit reviewer-declared PDF pair; no automatic match or approval."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import re

import numpy as np
import pypdfium2 as pdfium

from pair_receipt import digests
from pair_pixel_overlay import draw_mask, compose, COLORS
from pixel_registration_replay import register

SCHEMA = "manual-overlay-v1"
OUTPUTS = ("manual-overlay.png","manual-overlay.json")


def write_json(path, value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2)
        f.write("\n")


def run(before,after,out,i,j,*,rotation=0,ignore_annotations=False,dy=0,dx=0):
    if rotation not in (0,90,180,270) or type(i) is not int or type(j) is not int:
        raise ValueError("explicit integer page numbers and quarter-turn rotation required")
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
    image,ink=compose(old_mask,new_mask,dy,dx)
    if digests(inputs)!=source_digests:
        raise ValueError("input bytes changed during rendering")
    result={"schema":SCHEMA,"pair_origin":"reviewer_declared","manual_review_required":True,
            "before_page":i,"after_page":j,"input_page_counts":counts,
            "rotate_after_ccw":rotation,"manual_shift_pixels":{"dy":dy,"dx":dx},
            "draw_annots":not ignore_annotations,"pdfium_scale":scale,"ink_threshold":170,
            "candidate_registration":candidate,"color_counts":ink,"legend_rgb":COLORS,
            "scope":"declared pair only; rendered binary ink, not automatic match or design approval"}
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
    a=p.parse_args()
    try:
        if a.action=="run":
            print(json.dumps(run(a.before,a.after,a.out,a.before_page,a.after_page,
                                 rotation=a.rotate_after_ccw,ignore_annotations=a.ignore_pdf_annotations,
                                 dy=a.dy,dx=a.dx),indent=2))
            return 0
        changed=verify(a.before,a.after,a.out)
        print(json.dumps({"changed":changed,"matched":not changed},indent=2))
        return int(bool(changed))
    except (OSError,ValueError,TypeError,KeyError,pdfium.PdfiumError) as e:
        p.exit(2,f"Cannot finalize declared-pair overlay: {e}\n")


if __name__=="__main__":
    raise SystemExit(main())
