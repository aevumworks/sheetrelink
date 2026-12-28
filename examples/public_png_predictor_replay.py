"""Compare public unfiltered/PNG predictor PDF sample pairs on exact bytes."""
import hashlib
import json
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from PIL import Image
from examples.pdf_image_sample_receipt import qualify,unpack
from examples.pdf_image_sample_extract import decode,extract

ROOT=Path(__file__).resolve().parents[1]

def replay(folder):
    pins=json.loads((ROOT/"examples/public-pdf-image-inventory-pins.json").read_text())
    rows=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,pairs in (("png-predictors.pdf",[(6,7)]),("png-predictors-low-bit-depth.pdf",[(6,7),(10,11),(14,15)])):
            pin=next(p for p in pins if Path(p["path"]).name==name)
            source=folder/name;raw=source.read_bytes()
            if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:raise ValueError("public source pin mismatch")
            for plain,filtered in pairs:
                ref,ref_packed,ref_native,ref_shape=qualify(raw,plain)
                obj,packed,native,shape=qualify(raw,filtered)
                assert ref_shape[:4]==shape[:4] and ref_shape[4]==1 and shape[4]==15
                # Expected samples derive directly from the unpredicted packed stream.
                expected=unpack(ref_packed,shape[0],shape[1],shape[3],shape[2])
                assert expected==ref_native==native==decode(packed,*shape)
                assert unpack(ref.get_data(),shape[0],shape[1],shape[3],shape[2])==expected
                sdk=unpack(obj.get_data(),shape[0],shape[1],shape[3],shape[2])
                out=root/f"{name}-{filtered}.png"
                receipt=extract(source,filtered,pin["sha256"],out)
                assert receipt["exported"]
                with Image.open(out) as img:assert img.tobytes()==expected
                rows.append({"path":pin["path"],"plain_xref":plain,"png_xref":filtered,"bits":shape[3],"channels":shape[2],
                             "sample_count":len(expected),"pypdf_wrong_samples":sum(a!=b for a,b in zip(sdk,expected)),
                             "native_wrong_samples":0,"independent_wrong_samples":0,"export_correct":True})
    return {"cases":rows,"public_repository_commit":"ef81aaf7595f8662f063375a9cd5cb6671ffb295","network_in_replay":False}
if __name__=="__main__":print(json.dumps(replay(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
