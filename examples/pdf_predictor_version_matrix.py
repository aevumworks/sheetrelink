"""Replay independently supplied trusted pypdf release and exact source checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
UPSTREAM="94bc845ca04d1cf417a27fecad2a6352a4d71d2a"
# Pinned source checkout, not its package version string (both say 7.4.2).
def probe(folder):
    from examples.public_png_predictor_replay import replay
    from examples.pdf_sample_predictor_replay import trial
    import pypdf
    location=Path(pypdf.__file__).resolve().parent
    expected=Path(os.environ["PDF_MATRIX_EXPECTED_PATH"]).resolve()
    if not location.is_relative_to(expected):raise ValueError("unexpected module import origin")
    public=replay(folder)
    synthetic=trial()
    tiff=synthetic["cases"]
    png=public["cases"]
    return {"reported_version":pypdf.__version__,
            "png_public_pairs":len(png),"png_public_failed_pairs":sum(c["pypdf_wrong_samples"]>0 for c in png),
            "png_public_wrong_samples":sum(c["pypdf_wrong_samples"] for c in png),
            "png_pair_counts":[{"bits":c["bits"],"pypdf_wrong_samples":c["pypdf_wrong_samples"]} for c in png],
            "tiff_synthetic_cases":len(tiff),"tiff_synthetic_failed_cases":sum(c["pypdf_wrong_samples"]>0 for c in tiff),
            "tiff_synthetic_wrong_samples":sum(c["pypdf_wrong_samples"] for c in tiff),
            "native_png_wrong_samples":sum(c["native_wrong_samples"] for c in png),
            "native_tiff_wrong_samples":sum(c["native_wrong_samples"] for c in tiff),
            "decoder_source_sha256":hashlib.sha256((location/("_codecs/_predictors.py" if (location/"_codecs/_predictors.py").is_file() else "filters.py")).read_bytes()).hexdigest()}

def run(folder,release,source):
    revision=subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True,timeout=10).strip()
    if revision!=UPSTREAM or subprocess.check_output(["git","-C",str(source),"status","--porcelain"],text=True,timeout=10).strip():
        raise ValueError("exact clean trusted upstream checkout required")
    def invoke(path):
        # Explicitly choose each import path instead of letting ambient
        # PYTHONPATH select an unintended installed version.
        env={**os.environ,"PYTHONPATH":str(path),"PDF_MATRIX_EXPECTED_PATH":str(path)}
        r=subprocess.run([sys.executable,"-B","-m","examples.pdf_predictor_version_matrix","--probe",str(folder)],
                         cwd=ROOT,env=env,capture_output=True,timeout=90)
        if r.returncode!=0:raise ValueError("native version probe unavailable")
        return json.loads(r.stdout)
    old,new=invoke(release),invoke(source)
    if old["reported_version"]!="7.4.2" or old["decoder_source_sha256"]!="39932880113c9cb672a4f610a5d967d3b4115d6d5afe1220a8267b2535dc278f":
        raise ValueError("exact observed release decoder required")
    if new["decoder_source_sha256"]!="4309a86b43f4c1b3e020988443c9ca84fa2d3a48336df2047f8fe35223a6959c":
        raise ValueError("exact observed upstream decoder required")
    return {"release":old,"upstream_commit":revision,"upstream":new,"network_in_replay":False,
            "note":"same reported package version does not identify the same decoder source"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--probe",type=Path)
    p.add_argument("--pdfs",type=Path)
    p.add_argument("--release-dir",type=Path)
    p.add_argument("--upstream-dir",type=Path)
    a=p.parse_args()
    if a.probe:result=probe(a.probe.resolve())
    else:
        if not(a.pdfs and a.release_dir and a.upstream_dir):p.error("explicit PDFs, release and upstream paths required")
        result=run(a.pdfs.resolve(),a.release_dir.resolve(),a.upstream_dir.resolve())
    print(json.dumps(result,sort_keys=True,indent=2))
