"""Export independently checked expanded PNG samples; never change source PDF."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re

from examples.pdf_image_sample_receipt import read,qualify,MAX_SAMPLES

def decode(packed,w,h,channels,bits,predictor):
    if (bits not in (1,2,4,8) or channels not in (1,3) or predictor not in (1,2,15)
        or type(w)!=int or type(h)!=int or not 1<=w*h*channels<=MAX_SAMPLES or w<1 or h<1):
        raise ValueError("unsupported sample shape")
    n=w*channels;stride=(n*bits+7)//8;mask=(1<<bits)-1
    if predictor==15:
        if len(packed)!=(stride+1)*h:raise ValueError("unexpected filtered samples")
        bpp=(channels*bits+7)//8
        previous=bytearray(stride);restored=bytearray()
        for y in range(h):
            offset=y*(stride+1);kind=packed[offset]
            if kind>4:raise ValueError("unsupported PNG row filter")
            current=bytearray(stride)
            for i,diff in enumerate(packed[offset+1:offset+1+stride]):
                left=current[i-bpp] if i>=bpp else 0
                up=previous[i]
                upper_left=previous[i-bpp] if i>=bpp else 0
                if kind==0:prediction=0
                elif kind==1:prediction=left
                elif kind==2:prediction=up
                elif kind==3:prediction=(left+up)//2
                else:
                    estimate=left+up-upper_left
                    dl,du,dc=abs(estimate-left),abs(estimate-up),abs(estimate-upper_left)
                    prediction=left if dl<=du and dl<=dc else up if du<=dc else upper_left
                current[i]=(diff+prediction)&255
            restored.extend(current);previous=current
        packed=bytes(restored);predictor=1
    if len(packed)!=stride*h:raise ValueError("unexpected packed samples")
    out=bytearray()
    for y in range(h):
        previous=[0]*channels
        for i in range(n):
            value=(packed[y*stride+i*bits//8]>>(8-bits-i*bits%8))&mask
            channel=i%channels
            if predictor==2:value=(value+previous[channel])&mask
            previous[channel]=value
            out.append(value*255//mask)
    return bytes(out)

def extract(source,xref,pin,out):
    from PIL import Image
    raw=read(source);digest=hashlib.sha256(raw).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or digest!=pin:raise ValueError("source PDF pin mismatch")
    _,packed,native,shape=qualify(raw,xref)
    width,height,channels,bits,predictor=shape
    independent=decode(packed,width,height,channels,bits,predictor)
    if independent!=native:
        return {"matched":False,"exported":False,"pdf_sha256":digest,"xref":xref,
                "different_samples":sum(a!=b for a,b in zip(independent,native))}
    buffer=BytesIO()
    mode="L" if channels==1 else "RGB"
    Image.frombytes(mode,(width,height),independent).save(buffer,format="PNG")
    payload=buffer.getvalue()
    with Image.open(BytesIO(payload)) as check:
        if check.mode!=mode or check.size!=(width,height) or check.tobytes()!=independent:
            raise ValueError("PNG round-trip mismatch")
    # Exclusive creation, after independent validation and exact round-trip.
    with Path(out).open("xb") as f:f.write(payload)
    return {"matched":True,"exported":True,"pdf_sha256":digest,"xref":xref,"width":width,"height":height,
            "channels":channels,"bits":bits,"predictor":predictor,"sample_count":len(independent),
            "samples_sha256":hashlib.sha256(independent).hexdigest(),"png_sha256":hashlib.sha256(payload).hexdigest(),
            "scope":"selected expanded samples; no page rendering, color management or producer-original claim"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("--xref",type=int,required=True)
    p.add_argument("--require-source-sha256",required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:r=extract(a.source,a.xref,a.require_source_sha256,a.out)
    except Exception as error:p.exit(2,"image sample extraction unavailable: "+type(error).__name__+"\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
