"""Compare two native PDF image decoders against independently pinned PNG samples."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import zlib


MAX_BYTES=16*1024*1024
MAX_SAMPLES=2*1024*1024

def read(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if not raw or len(raw)>MAX_BYTES:raise ValueError("input budget")
    return raw

_EXPANSION = {
    bits:tuple(bytes(((byte>>shift)&((1<<bits)-1))*255//((1<<bits)-1)
                     for shift in range(8-bits,-1,-bits)) for byte in range(256))
    for bits in (1,2,4)
}

def unpack(raw,width,height,bits,channels):
    length=width*channels;stride=(length*bits+7)//8;mask=(1<<bits)-1
    if len(raw)!=stride*height:raise ValueError("packed length mismatch")
    if bits==8 and length>=0 and height>=0:
        return bytes(raw)
    if bits in _EXPANSION and length>=0 and height>=0:
        table=_EXPANSION[bits]
        expanded=bytearray()
        # With no pad bits, rows exactly concatenate. Otherwise discard
        # each row's tail independently. Bounded chunks avoid a huge list
        # of lookup references on a wide image.
        if length*bits%8==0:
            for start in range(0,len(raw),4096):
                expanded.extend(b"".join(table[b] for b in raw[start:start+4096]))
        else:
            for y in range(height):
                remaining=length
                for start in range(y*stride,(y+1)*stride,4096):
                    block=b"".join(table[b] for b in raw[start:min(start+4096,(y+1)*stride)])
                    expanded.extend(block[:remaining])
                    remaining-=len(block)
        return bytes(expanded)
    return bytes(((raw[y*stride+i*bits//8]>>(8-bits-i*bits%8))&mask)*255//mask
                 for y in range(height) for i in range(length))

def declared_parameters(obj):
    from pypdf.generic import EncodedStreamObject,DictionaryObject
    if not isinstance(obj,EncodedStreamObject) or obj.get("/Subtype")!="/Image" or obj.get("/Filter")!="/FlateDecode":
        raise ValueError("ordinary Flate image stream required")
    if any(k in obj for k in ("/Decode","/ImageMask","/SMask","/Mask","/Alternates","/SMaskInData")):
        raise ValueError("unsupported mask or decode mapping")
    width,height=obj.get("/Width"),obj.get("/Height")
    colorspace=obj.get("/ColorSpace")
    if colorspace not in ("/DeviceGray","/DeviceRGB") or not isinstance(width,int) or not isinstance(height,int) or width<1 or height<1:
        raise ValueError("ordinary grayscale/RGB dimensions required")
    channels=1 if colorspace=="/DeviceGray" else 3
    if width*height*channels>MAX_SAMPLES:raise ValueError("sample budget")
    bits=obj.get("/BitsPerComponent")
    if not isinstance(bits,int) or bits not in (1,2,4,8):raise ValueError("packed bits per sample")
    if "/DecodeParms" not in obj:
        # For a plain Flate stream without DecodeParms, Predictor defaults to 1.
        return int(width),int(height),channels,int(bits),1
    parms=obj.get("/DecodeParms")
    if not isinstance(parms,DictionaryObject) or set(parms)!={"/Predictor","/Colors","/Columns","/BitsPerComponent"}:
        raise ValueError("explicit predictor declaration required")
    if parms.get("/Predictor") not in (1,2,15) or (parms.get("/Colors"),parms.get("/Columns"),parms.get("/BitsPerComponent"))!=(channels,width,bits):
        raise ValueError("inconsistent predictor declarations")
    return int(width),int(height),channels,int(bits),int(parms.get("/Predictor"))

def qualify(original,xref):
    import pypdf
    import pymupdf
    from pypdf.generic import IndirectObject
    reader=pypdf.PdfReader(BytesIO(original),strict=True)
    if reader.is_encrypted or type(xref)!=int or not 1<=xref<=10**6:raise ValueError("ordinary generation-zero image reference")
    obj=reader.get_object(IndirectObject(xref,0,reader))
    width,height,channels,bits,predictor=declared_parameters(obj)
    stride=(width*channels*bits+7)//8
    packed_length=(stride+int(predictor==15))*height
    raw=obj._data
    # Qualify the plain zlib stream before library decompression. This is
    # not a general sandbox or malicious-PDF validator.
    dec=zlib.decompressobj();packed=dec.decompress(raw,packed_length+1)
    if len(packed)!=packed_length or not dec.eof or dec.unconsumed_tail or dec.unused_data:
        raise ValueError("unexpected compressed sample length or trailing data")
    if predictor==15 and any(packed[i]>4 for i in range(0,len(packed),stride+1)):
        raise ValueError("unsupported PNG row filter")
    with pymupdf.open(stream=original,filetype="pdf") as doc:
        if doc.needs_pass or not doc.xref_is_image(xref) or doc.xref_stream_raw(xref)!=raw:
            raise ValueError("independent image stream reference mismatch")
        pix=pymupdf.Pixmap(doc,xref)
        if (pix.width,pix.height,pix.n,pix.alpha)!=(width,height,channels,0):
            raise ValueError("independent sample shape mismatch")
        native=bytes(pix.samples)
    if len(native)!=width*height*channels:raise ValueError("native sample length mismatch")
    return obj,packed,native,(int(width),int(height),channels,int(bits),int(predictor))

def review(approved,pdf,xref,pin):
    from PIL import Image
    source=read(approved);original=read(pdf)
    digest=hashlib.sha256(source).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or digest!=pin:raise ValueError("approved PNG pin mismatch")
    if source[:8]!=b"\x89PNG\r\n\x1a\n" or source[12:16]!=b"IHDR" or source[24:25]!=b"\x08" or source[25:26] not in (b"\x00",b"\x02"):
        raise ValueError("explicit 8-bit grayscale/RGB PNG header required")
    with Image.open(BytesIO(source)) as img:
        if img.format!="PNG" or img.mode not in ("L","RGB") or img.n_frames!=1:
            raise ValueError("single ordinary 8-bit grayscale or RGB PNG required")
        width,height=img.size;channels=1 if img.mode=="L" else 3
        if not 1<=width*height*channels<=MAX_SAMPLES:raise ValueError("sample budget")
        expected=img.tobytes()
    obj,packed,native,shape=qualify(original,xref)
    if shape[:3]!=(width,height,channels):raise ValueError("approved sample shape mismatch")
    _,_,_,bits,predictor=shape
    pypdf_samples=unpack(obj.get_data(),width,height,bits,channels)
    if len(native)!=len(expected) or len(pypdf_samples)!=len(expected):raise ValueError("sample length mismatch")
    errors=lambda actual:0 if actual==expected else sum(x!=y for x,y in zip(actual,expected))
    a,b=errors(pypdf_samples),errors(native)
    return {"matched":a==b==0,"approved_png_sha256":digest,"pdf_sha256":hashlib.sha256(original).hexdigest(),
            "xref":xref,"width":width,"height":height,"channels":channels,"bits":bits,"predictor":predictor,
            "sample_count":len(expected),"pypdf_wrong_samples":a,"pymupdf_wrong_samples":b,
            "pypdf_matches":a==0,"pymupdf_matches":b==0,
            "decoders_agree":pypdf_samples==native,"scope":"selected image XObject raw 8-bit expanded samples, not page appearance"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("pdf",type=Path);p.add_argument("--xref",type=int,required=True)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(a.approved,a.pdf,a.xref,a.require_approved_sha256)
    except Exception as error:p.exit(2,"image sample evidence unavailable: "+type(error).__name__+"\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
