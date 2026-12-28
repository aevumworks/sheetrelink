"""Independent packed-sample TIFF predictor fixtures for native PDF decoders."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import subprocess
import sys
import random
import zlib
import pypdf
import pymupdf

def pack(samples,bits):
    out=bytearray((len(samples)*bits+7)//8)
    for i,x in enumerate(samples):out[i*bits//8]|=x<<(8-bits-(i*bits%8))
    return bytes(out)

def fixture(width,height,bits,channels):
    rng=random.Random(91+bits*17+channels);mask=(1<<bits)-1
    rows=[[rng.randrange(mask+1) for _ in range(width*channels)] for _ in range(height)]
    raw=b"".join(pack(row,bits) for row in rows)
    encoded=b"".join(pack([(x-(row[i-channels] if i>=channels else 0))&mask for i,x in enumerate(row)],bits) for row in rows)
    expected=bytes(x*255//mask for row in rows for x in row)
    return raw,encoded,expected

def pdf(width,height,bits,channels,encoded,predictor):
    data=zlib.compress(encoded)
    cs=b"/DeviceGray" if channels==1 else b"/DeviceRGB"
    image=b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /BitsPerComponent %d /ColorSpace "%(width,height,bits)+cs+b" /Filter /FlateDecode /DecodeParms << /Predictor %d /Colors %d /Columns %d /BitsPerComponent %d >> /Length %d >>\nstream\n"%(predictor,channels,width,bits,len(data))+data+b"\nendstream"
    contents=b"q %d 0 0 %d 0 0 cm /Im Do Q"%(width,height)
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /XObject << /Im 4 0 R >> >> /Contents 5 0 R >>"%(width,height),
             image,b"<< /Length %d >>\nstream\n"%len(contents)+contents+b"\nendstream"]
    out=bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n");offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(out));out+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    xref=len(out);out+=b"xref\n0 6\n0000000000 65535 f \n"
    for pos in offsets[1:]:out+=f"{pos:010d} 00000 n \n".encode()
    out+=f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)

def trial():
    from PIL import Image
    from examples.pdf_image_sample_receipt import review,unpack
    result=[]
    for bits in (1,2,4,8):
        for channels in (1,3):
            for predictor in (1,2):
                width,height=13,7
                raw,encoded,expected=fixture(width,height,bits,channels)
                payload=pdf(width,height,bits,channels,encoded if predictor==2 else raw,predictor)
                reader=pypdf.PdfReader(BytesIO(payload))
                decoded=reader.pages[0]["/Resources"]["/XObject"]["/Im"].get_object().get_data()
                actual=unpack(decoded,width,height,bits,channels)
                with pymupdf.open(stream=payload,filetype="pdf") as doc:
                    pix=pymupdf.Pixmap(doc,4)
                    assert (pix.width,pix.height,pix.n,pix.alpha)==(width,height,channels,0)
                    other=bytes(pix.samples)
                with TemporaryDirectory() as tmp:
                    root=Path(tmp);png=root/"approved.png";path=root/"received.pdf"
                    Image.frombytes("L" if channels==1 else "RGB",(width,height),expected).save(png)
                    path.write_bytes(payload)
                    pin=hashlib.sha256(png.read_bytes()).hexdigest()
                    receipt=review(png,path,4,pin)
                    assert receipt["pypdf_wrong_samples"]==sum(a!=b for a,b in zip(actual,expected))
                    assert receipt["pymupdf_wrong_samples"]==0
                    assert receipt["matched"]==(predictor==1 or bits==8)
                result.append({"bits":bits,"channels":channels,"predictor":predictor,
                               "pypdf_wrong_samples":sum(a!=b for a,b in zip(actual,expected)),
                               "native_wrong_samples":sum(a!=b for a,b in zip(other,expected)),
                               "samples":len(expected)})
    return {"pypdf":pypdf.__version__,"pymupdf":pymupdf.__version__,"cases":result}
if __name__=="__main__":print(json.dumps(trial(),indent=2))
