"""Recover selected image samples from original synthetic PDF fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from PIL import Image
from examples.pdf_sample_predictor_replay import fixture,pdf
from examples.pdf_image_sample_extract import decode

ROOT=Path(__file__).resolve().parents[1]
def trial():
    generated=0;results=[]
    for width in (1,2,3,7,8,9,13,31):
        for height in (1,2,7):
            for bits in (1,2,4,8):
                for c in (1,3):
                    raw,encoded,expected=fixture(width,height,bits,c)
                    for predictor in (1,2):
                        assert decode(raw if predictor==1 else encoded,width,height,c,bits,predictor)==expected
                        generated+=1
    with TemporaryDirectory() as tmp:
        root=Path(tmp);source=root/"image.pdf"
        for bits in (1,2,4,8):
            for c in (1,3):
                for pred in (1,2):
                    width,height=13,7
                    raw,encoded,expected=fixture(width,height,bits,c)
                    original=pdf(width,height,bits,c,raw if pred==1 else encoded,pred)
                    source.write_bytes(original);pin=hashlib.sha256(original).hexdigest()
                    png=root/f"{bits}-{c}-{pred}.png"
                    prefix=[sys.executable,"-B","-m","examples.pdf_image_sample_extract",str(source),"--xref","4",
                            "--require-source-sha256"]
                    def call(p,n,status):
                        r=subprocess.run(prefix+[p,"--out",str(n)],cwd=ROOT,capture_output=True,timeout=30)
                        assert r.returncode==status,(r.returncode,r.stderr,r.stdout)
                        return json.loads(r.stdout) if r.stdout else None
                    receipt=call(pin,png,0)
                    with Image.open(png) as img:
                        assert img.tobytes()==expected and img.size==(width,height)
                    assert receipt["samples_sha256"]==hashlib.sha256(expected).hexdigest()
                    assert source.read_bytes()==original
                    results.append({"bits":bits,"channels":c,"predictor":pred,"samples":len(expected),"match":True})
        preserved=png.read_bytes();call(pin,png,2);assert png.read_bytes()==preserved
        refused=root/"wrong.png";call("0"*64,refused,2);assert not refused.exists()
        assert source.read_bytes()==original
    return {"cases":results,"generated_decoder_shapes":generated,"wrong_pin_exit":2,
            "existing_output_exit":2,"source_unchanged":True}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
