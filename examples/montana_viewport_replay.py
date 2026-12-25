"""Quantify manually selected fixed map crops; no automatic registration."""
import argparse
import hashlib
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing
import numpy as np
from PIL import Image
from scipy.signal import correlate
import pypdfium2 as pdfium
import subprocess

def pdfium_mask(path,page):
    with pdfium.PdfDocument(path) as doc, closing(doc[page-1]) as p:
        with closing(p.render(scale=1200/max(p.get_size()),grayscale=True,draw_annots=True)) as bm:
            return np.array(bm.to_pil().convert("L"))<170

def poppler_mask(path,page):
    with TemporaryDirectory() as directory:
        stem=Path(directory)/"page"
        subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-scale-to","1200","-gray","-singlefile",str(path),str(stem)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with Image.open(stem.with_suffix(".pgm")) as image:
            return np.array(image.convert("L"))<170

# Chosen from visual review before computing any shift, in 1200px rendered coordinates.
# Two disjoint map sections plus a fixed title block region.
regions={"upper_map":(420,70,835,365), "lower_map":(445,385,825,660), "title":(450,700,860,747)}
max_x,max_y=150,25
def compare(a,b,box,dx,dy):
    x0,y0,x1,y1=box
    t=a[y0:y1,x0:x1]
    u=b[y0+dy:y1+dy,x0+dx:x1+dx]
    assert t.shape==u.shape
    inter=int(np.count_nonzero(t&u)); union=int(np.count_nonzero(t|u))
    return {"different":int(np.count_nonzero(t^u)), "compared":t.size,"iou":inter/union if union else None,"shared":inter,"union":union}

def find(a,b,box):
    x0,y0,x1,y1=box
    t=a[y0:y1,x0:x1].astype(np.float64)
    s=b[y0-max_y:y1+max_y,x0-max_x:x1+max_x].astype(np.float64)
    # exact integer counts recovered from FFT convolution.
    inter=np.rint(correlate(s,t,mode="valid",method="fft")).astype(np.int64)
    n=np.rint(correlate(s,np.ones_like(t),mode="valid",method="fft")).astype(np.int64)
    den=int(t.sum())+n-inter
    score=np.divide(inter,den,out=np.zeros_like(inter,dtype=float),where=den!=0)
    idx=np.unravel_index(np.argmax(score),score.shape)
    dy,dx=int(idx[0])-max_y,int(idx[1])-max_x
    v=compare(a,b,box,dx,dy)
    # Independent direct slicing at top-five FFT candidates, verifies exact integer counts.
    for i in np.argsort(score,axis=None)[-5:]:
        yi,xi=np.unravel_index(i,score.shape)
        check=compare(a,b,box,int(xi)-max_x,int(yi)-max_y)
        assert check["shared"]==inter[yi,xi] and check["union"]==den[yi,xi]
    return {"dx":dx,"dy":dy,"aligned":v,"raw":compare(a,b,box,0,0),"tie_count":int(np.count_nonzero(score==score[idx]))}

EXPECTED = (
    "f778f37aac361598725c9b505a802332232674e73c4e5bfbc5c8c1d7d7f2fb00",
    "1c61a2a13c4288fb69b96d9ac41a9ba425a29614445cb72e5d7f4fd223b0512e",
)

def replay(before, after):
    if tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (before, after)) != EXPECTED:
        raise ValueError("This case requires the exact pinned public PDFs.")
    reports={}
    for name,read in [("pdfium",pdfium_mask),("poppler",poppler_mask)]:
        a=read(before,5); b=read(after,7)
        if a.shape!=b.shape or a.shape!=(777,1200):
            raise ValueError(f"Unexpected raster size: {name}, {a.shape}, {b.shape}")
        result={key:find(a,b,box) for key,box in regions.items()}
        control=find(a,a,regions["upper_map"])
        assert (control["dx"],control["dy"],control["aligned"]["different"])==(0,0,0)
        u=result["upper_map"]
        result["lower_using_upper_shift"]=compare(a,b,regions["lower_map"],u["dx"],u["dy"])
        result["title_using_upper_shift"]=compare(a,b,regions["title"],u["dx"],u["dy"])
        result["same_source_control"]=control
        reports[name]=result
    if tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (before, after)) != EXPECTED:
        raise ValueError("Source changed during the replay.")
    return {"regions_xyxy":regions,"search":{"dx":150,"dy":25},"reports":reports}

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before",type=Path)
    parser.add_argument("after",type=Path)
    args=parser.parse_args()
    print(json.dumps(replay(args.before,args.after),indent=2))
