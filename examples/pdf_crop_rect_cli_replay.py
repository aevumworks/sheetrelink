"""Actual saved PDF files passed through the crop-marker review CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import pymupdf as pm
from pdf_crop_rect_replay import create,coordinate_receipt

ROOT=Path(__file__).resolve().parent

def encode(plan):return (json.dumps(plan,sort_keys=True)+"\n").encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def run():
    layouts={"zero":((0,0,400,600),(0,0,400,600)),
             "positive":((10,100,410,700),(10,100,410,700)),
             "negative":((-50,-70,350,530),(-50,-70,350,530)),
             "inset":((10,100,410,700),(30,140,380,650))}
    cases={}
    with tempfile.TemporaryDirectory() as tmp:
        a=Path(tmp)/"plan.json";b=Path(tmp)/"candidate.pdf"
        def cli(label,plan,pdf,expected,pin=None):
            raw=plan if isinstance(plan,bytes) else encode(plan)
            a.write_bytes(raw);b.write_bytes(pdf)
            proc=subprocess.run([sys.executable,"-B",str(ROOT/"pdf_crop_rect_review.py"),str(a),str(b),
                  "--require-plan-sha256",pin or sha(raw)],capture_output=True,text=True)
            if proc.returncode!=expected:raise AssertionError((label,proc.returncode,proc.stdout,proc.stderr))
            result=json.loads(proc.stdout)
            cases[label]={"exit":proc.returncode,"reason":result.get("reason",result.get("status"))}
            if b.read_bytes()!=pdf or a.read_bytes()!=raw:raise AssertionError("modified evidence")
        for name,(m,c) in layouts.items():
            for rot in (0,90):
                rect=(60,160,110,260)
                plan=dict(schema="pdf-crop-marker-v1",media=m,crop=c,rect=rect,rotation=rot)
                expected=coordinate_receipt(m,c,rect,rot)
                explicit=create(m,c,rot,expected["pdf_re"])
                with pm.open(stream=create(m,c,rot),filetype="pdf") as doc:
                    doc[0].draw_rect(pm.Rect(rect),color=None,fill=(1,0,0),width=0)
                    native=doc.tobytes()
                cli(f"{name}/{rot}/native",plan,native,int(name!="zero" and rot!=0))
                cli(f"{name}/{rot}/explicit",plan,explicit,0)
        cli("wrong-rotation",dict(plan,rotation=0),explicit,1)
        cli("stale-approval",plan,explicit,2,pin="0"*64)
        cli("missing-marker",plan,create(m,c,rot),2)
        cli("malformed-plan",b'{"schema":"x","schema":"y"}',explicit,2)
        cli("not-a-pdf",plan,b"not a pdf",2)
    return {"pymupdf":pm.VersionBind,"cases":cases}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
