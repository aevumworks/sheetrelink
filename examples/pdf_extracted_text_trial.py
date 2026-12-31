"""Actual CLI review of fictional positioned text, plus explicit invalid evidence."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from pypdf import __version__
import pymupdf
from examples.pdf_space_width_replay import pdf

ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def enc(v):return json.dumps(v,sort_keys=True,separators=(",",":")).encode()

def run():
    records=[]
    with TemporaryDirectory(prefix="PDF 字间距 trial ") as td:
        root=Path(td);source=root/"原始 PDF.pdf";plan=root/"approved plan.json"
        for name,advance,expected,width,modern in (
            ("zero_control",42,"A B C DZ",600,0),
            ("zero_gap",42,"A B C DZ",250,1),
            ("gap_control",46,"A B C D Z",600,0),
            ("real_gap",46,"A B C D Z",800,1),
            ("bad_approval",42,"A B C D Z",600,1),
            ("wrong_plan_pin",42,"A B C DZ",600,2),
            ("wrong_pdf_pin",42,"A B C DZ",600,2),
        ):
            raw=pdf(f"BT /F1 10 Tf 72 700 Td (A B C D) Tj {advance} 0 Td (Z) Tj ET")
            source.write_bytes(raw)
            p={"pdf_sha256":"0"*64 if name=="wrong_pdf_pin" else sha(raw),
               "pages":[{"page":1,"space_width":width,"expected":expected}]}
            approved=enc(p);plan.write_bytes(approved)
            q=subprocess.run([sys.executable,"-B","-m","examples.pdf_extracted_text_review",str(source),str(plan),
                              "--require-plan-sha256","0"*64 if name=="wrong_plan_pin" else sha(approved)],
                             cwd=ROOT,capture_output=True,timeout=30)
            code=modern if name not in ("zero_gap","real_gap") or __version__=="7.4.2" else 0
            if __version__ not in ("6.21.4","7.4.2"):raise ValueError("use a reviewed version")
            if q.returncode!=code or source.read_bytes()!=raw or plan.read_bytes()!=approved:
                raise ValueError("verdict or input mismatch")
            result=json.loads(q.stdout) if code!=2 else None
            if result is not None and (result["pypdf_version"]!=__version__ or result["mupdf_version"]!=pymupdf.VersionBind):
                raise ValueError("receipt version mismatch")
            r=result["pages"][0] if result else None
            records.append({"case":name,"exit":code,"pypdf_matches":r["pypdf_matches"] if r else None,
                            "mupdf_matches":r["mupdf_matches"] if r else None,"readers_agree":r["readers_agree"] if r else None})
    return {"pypdf_version":__version__,"mupdf_version":pymupdf.VersionBind,"inputs_unchanged":True,"cases":records}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
