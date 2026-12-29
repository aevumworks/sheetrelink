"""Second-renderer calibration of the crop-marker fixture; synthetic PDFs only."""
import json
from pathlib import Path
import subprocess
import tempfile
from PIL import Image
import pymupdf as pm
from pdf_crop_rect_replay import create,coordinate_receipt

def observe():
    version=subprocess.run(["pdftoppm","-v"],capture_output=True,text=True,check=True).stderr.splitlines()[0]
    layouts={"zero":((0,0,400,600),(0,0,400,600)),
             "positive":((10,100,410,700),(10,100,410,700)),
             "negative":((-50,-70,350,530),(-50,-70,350,530)),
             "inset":((10,100,410,700),(30,140,380,650))}
    counts={"native":0,"native_wrong":0,"explicit":0,"explicit_wrong":0}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"fixture.pdf";out=Path(tmp)/"pixels"
        for name,(m,c) in layouts.items():
            for rot in (0,90):
                rect=(60,160,110,260)
                expected=coordinate_receipt(m,c,rect,rot)
                with pm.open(stream=create(m,c,rot),filetype="pdf") as d:
                    d[0].draw_rect(pm.Rect(rect),color=None,fill=(1,0,0),width=0)
                    native=d.tobytes()
                for label,raw in (("native",native),("explicit",create(m,c,rot,expected["pdf_re"]))):
                    path.write_bytes(raw)
                    subprocess.run(["pdftoppm","-cropbox","-r","72","-singlefile",str(path),str(out)],check=True,capture_output=True,timeout=10)
                    with Image.open(str(out)+".ppm") as img:
                        img=img.convert("RGB")
                        data=img.tobytes(); w,h=img.size; points=[]
                        for i in range(0,len(data),3):
                            if data[i:i+3]==b"\xff\x00\x00":
                                n=i//3;points.append((n%w,n//w))
                        bbox=[min(x for x,y in points),min(y for x,y in points),max(x for x,y in points)+1,max(y for x,y in points)+1] if points else None
                        match=list(img.size)==expected["raster_size"] and bbox==expected["raster_bbox"] and len(points)==(rect[2]-rect[0])*(rect[3]-rect[1])
                    counts[label]+=1;counts[label+"_wrong"]+=not match
                    assert match==(label=="explicit" or name=="zero" or rot==0),(name,rot,label,bbox)
    return {"pymupdf":pm.VersionBind,"poppler":version,**counts}
if __name__=="__main__":print(json.dumps(observe(),sort_keys=True,indent=2))
