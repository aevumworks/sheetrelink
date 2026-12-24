"""Replay one public teaching CAD change case using a fixed local PDF plot."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

import ezdxf
from ezdxf import bbox
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import Configuration, ColorPolicy, BackgroundPolicy
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from revision_review_packet import packet

ARCHIVE = "aaff4471f822874cec8990f7a0c1a0658f611ed001275009e09dff51d2d48085"
MEMBERS = {
    "阀井会签·改前.dxf": ("old", "fe761131c0de070c78fed551d65b42f4ce5e5679d6f5c96ea0cc44c9ba769d37"),
    "阀井会签·改后.dxf": ("new", "b24c271b7866181476e1b8dd3d43de89bd36d26cf9747f901ed8175fd216d004"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def signature(entity):
    # Narrow model-space comparison for this pinned fixture only. Ignore
    # bookkeeping handles, but include actual polyline vertex data.
    attrs = entity.dxfattribs().copy()
    attrs.pop("handle", None)
    attrs.pop("owner", None)
    points = (tuple(tuple(float(x) for x in p) for p in entity.get_points())
              if entity.dxftype() == "LWPOLYLINE" else ())
    return entity.dxftype(), tuple(sorted((k, repr(v)) for k,v in attrs.items())), points


def plot(document, path):
    fig = plt.figure(figsize=(10,5.2), dpi=120, facecolor="white")
    try:
        ax = fig.add_axes([0,0,1,1])
        Frontend(RenderContext(document), MatplotlibBackend(ax),
                 Configuration(color_policy=ColorPolicy.BLACK,
                               background_policy=BackgroundPolicy.WHITE)).draw_layout(
                                   document.modelspace(), finalize=True)
        # Restore identical physical page size and limits after backend autosizing.
        fig.set_size_inches(10,5.2)
        ax.set_position([0,0,1,1])
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(-5,95)
        ax.set_ylim(-3,49)
        ax.set_axis_off()
        fig.canvas.draw()
        if (tuple(ax.get_xlim()) != (-5.,95.) or tuple(ax.get_ylim()) != (-3.,49.)
                or not np.allclose(ax.transData.transform([[-5,-3],[95,49]]), [[0,0],[1200,624]])):
            raise ValueError("plot transform differs from the declared fixture extent")
        fig.savefig(path, format="pdf", facecolor="white",
                    metadata={"CreationDate":None,"ModDate":None})
    finally:
        plt.close(fig)


def replay(source, out):
    # This is not a general archive extractor. Only known bytes are accepted.
    if source.stat().st_size > 1_000_000 or digest(source.read_bytes()) != ARCHIVE:
        raise ValueError("unexpected teaching ZIP digest")
    out.mkdir(exist_ok=False)
    docs = {}
    with zipfile.ZipFile(source) as z:
        if sorted(z.namelist()) != sorted(MEMBERS):
            raise ValueError("unexpected archive member set")
        for filename,(name,sha) in MEMBERS.items():
            data = z.read(filename)
            if digest(data) != sha:
                raise ValueError("unexpected DXF digest")
            path = out / (name+".dxf")
            path.write_bytes(data)
            docs[name] = ezdxf.readfile(path)
            plot(docs[name], out / (name+".pdf"))
    old,new = [list(docs[n].modelspace()) for n in ("old","new")]
    a,b = Counter(map(signature,old)),Counter(map(signature,new))
    added = []
    remaining = b-a
    for entity in new:
        key=signature(entity)
        if remaining[key]:
            added.append(entity)
            remaining[key]-=1
    if (sum((a&b).values()),sum((a-b).values()),len(added)) != (28,0,4):
        raise ValueError("unexpected model-space fixture change")
    review = packet(out/"old.pdf",out/"new.pdf",out/"packet")
    if review["status"] != "review_packet_created" or len(review["overlays"])!=1:
        raise ValueError("one-page overlay not created")
    root = out/"packet"
    for file,sha in review["artifact_sha256"].items():
        if digest((root/file).read_bytes()) != sha:
            raise ValueError("packet digest mismatch")
    o = json.loads((root/review["overlays"][0]["json"]).read_text())
    with Image.open(root/review["overlays"][0]["png"]) as im:
        img = np.array(im.convert("RGB"))
    h,w = img.shape[:2]
    if (w,h)!=(1200,624) or o["manual_shift_pixels"]!={"dy":0,"dx":0}:
        raise ValueError("unexpected overlay dimensions or shift")
    mask=np.all(img==o["legend_rgb"]["new_only"],axis=2)
    yy,xx=np.indices(mask.shape)
    x=-5+(xx+.5)*100/w
    y=49-(yy+.5)*52/h
    union=np.zeros_like(mask)
    observations=[]
    for entity in added:
        bounds=bbox.extents([entity])
        lo,hi=bounds.extmin,bounds.extmax
        # Allow 0.2 drawing units for raster strokes and antialiasing.
        inside=(x>=lo.x-.2)&(x<=hi.x+.2)&(y>=lo.y-.2)&(y<=hi.y+.2)
        union |= inside
        observations.append({"type":entity.dxftype(),"layer":entity.dxf.layer,
                             "new_ink_inside_expanded_bounds":int((mask&inside).sum())})
    return {"unchanged_modelspace_signatures":sum((a&b).values()),
            "removed_modelspace_signatures":sum((a-b).values()),
            "added_modelspace_signatures":len(added),
            "added_entity_bound_observations":observations,
            "overlay_size":[w,h],"new_ink":int(mask.sum()),
            "old_only_ink":o["color_counts"]["old_only"],
            "new_ink_outside_union_of_expanded_bounds":int((mask&~union).sum()),
            "packet_artifacts_verified":len(review["artifact_sha256"]),
            "scope":"overlapping bounds are not entity attribution; no vendor software test"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip",type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    print(json.dumps(replay(args.zip,args.out),indent=2))
