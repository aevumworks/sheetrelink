"""Inspect only a pinned, bounded set of public pypdf sample files."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from PIL import Image
from examples.pdf_image_inventory import inventory_raw
from examples.pdf_image_sample_extract import extract

ROOT=Path(__file__).resolve().parents[1]
COMMIT="ef81aaf7595f8662f063375a9cd5cb6671ffb295"
def trial(folder):
    pins=json.loads((ROOT/"examples/public-pdf-image-inventory-pins.json").read_text())
    rows=[]
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        for pin in pins:
            p=folder/Path(pin["path"]).name
            with p.open("rb") as f:raw=f.read(pin["bytes"]+1)
            if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
                raise ValueError("public source pin mismatch")
            result=inventory_raw(raw)
            verified=0
            for row in result["images"]:
                if not row["candidate"]:continue
                destination=out/(p.stem+"-"+str(row["xref"])+".png")
                evidence=extract(p,row["xref"],pin["sha256"],destination)
                assert evidence["exported"],(p,row)
                with Image.open(destination) as img:
                    assert hashlib.sha256(img.tobytes()).hexdigest()==evidence["samples_sha256"]
                verified+=1
            rows.append({"path":pin["path"],"pages":result["pages"],"references":result["page_resource_references"],
                         "distinct_objects":result["distinct_image_xrefs"],"declaration_candidates":result["declaration_candidates"],
                         "independent_exports_agree":verified,"low_bit_tiff_predictor_declarations":result["low_bit_tiff_predictor_declarations"],
                         "explicit_png_predictors_10_to_15":sum(i["predictor"] in range(10,16) for i in result["images"])})
    return {"public_repository_commit":COMMIT,"pdfs":len(rows),"total_bytes":sum(p["bytes"] for p in pins),
            "cases":rows,"external_files_redistributed":False,"network_in_replay":False}
if __name__=="__main__":print(json.dumps(trial(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
