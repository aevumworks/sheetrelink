"""Replay the pinned GeoTopo PDF locally; no sample bundled, fetched or rendered."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from pypdf import PdfWriter,__version__
import pymupdf

PIN="a0b9242aef9b5a2c4850160cc9aaf64f5c7b8be705d6872ae28aebf5ab512540"
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def replay(source):
    source=source.resolve(strict=True)
    if source.stat().st_size>32*1024*1024 or sha(source)!=PIN:raise ValueError("unexpected sample")
    rows=[]
    with TemporaryDirectory() as d:
        root=Path(d)
        for count in (1,2):
            candidate=root/f"merged-{count}.pdf";plan=root/f"plan-{count}.json"
            w=PdfWriter()
            for _ in range(count):w.append(source)
            with candidate.open("wb") as f:w.write(f)
            plan.write_text(json.dumps([{"id":f"source-{i+1}","path":source.name,"sha256":PIN} for i in range(count)]),encoding="utf8")
            cmd=[sys.executable,"-B","-m","examples.pdf_merge_navigation_review",str(plan),str(source.parent),str(candidate),
                 "--require-manifest-sha256",sha(plan),"--local-navigation-only"]
            p=subprocess.run(cmd,capture_output=True,timeout=60)
            assert p.returncode==count-1,p.stderr
            result=json.loads(p.stdout)
            contract=root/f"contract-{count}.json"
            prefix=[sys.executable,"-B","-m","examples.pdf_merge_navigation_contract"]
            q=subprocess.run(prefix+["capture",str(plan),str(source.parent),"--require-manifest-sha256",sha(plan),
                                      "--out",str(contract),"--local-navigation-only"],capture_output=True,timeout=60)
            assert q.returncode==0,q.stderr
            pin=sha(contract)
            verify=prefix+["verify",str(contract),str(candidate),"--require-contract-sha256",pin]
            assert subprocess.run(verify,capture_output=True,timeout=60).returncode==2
            q=subprocess.run(verify+["--local-navigation-only"],capture_output=True,timeout=60)
            assert q.returncode==count-1,q.stderr
            compact=json.loads(q.stdout);assert compact.pop("contract_sha256")==pin and compact==result
            assert contract.stat().st_size<source.stat().st_size
            rows.append({"copies":count,"pages":result["received_pages"],"bookmark_differences":len(result["bookmark_differences"]),
                         "local_link_differences":len(result["link_differences"]),"excluded_uri_links":result["excluded_candidate_uri_links"],
                         "changed_link_source_ids":sorted({x["source_id"] for x in result["link_differences"]}),
                         "rendered_pages_match":result["rendered_pages_match"],"matched":result["matches"],
                         "compact_contract_bytes":contract.stat().st_size,"compact_review_matches_direct":True})
            assert sha(source)==PIN
        assert rows[0]["pages"]==117 and rows[0]["bookmark_differences"]==rows[0]["local_link_differences"]==0
        assert rows[1]["pages"]==234 and rows[1]["bookmark_differences"]==35 and rows[1]["local_link_differences"]==480
        assert rows[1]["changed_link_source_ids"]==["source-2"]
        return {"pypdf":__version__,"mupdf":pymupdf.VersionBind,"sample_sha256":PIN,"cases":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("sample",type=Path);a=p.parse_args()
    print(json.dumps(replay(a.sample),sort_keys=True))
