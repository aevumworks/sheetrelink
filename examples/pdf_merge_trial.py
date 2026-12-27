"""Native PDF merge trial with disposable synthetic documents and receipts."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.pdf_merge_fixture import make_source
from examples.pdf_merge_navigation_review import digest


def run():
    from pypdf import PdfWriter
    results=[]
    with TemporaryDirectory(prefix="pdf-merge-trial-") as tmp:
        root=Path(tmp)
        for style in ("action","dest"):
            case=root/style;case.mkdir()
            sources=case/"approved";sources.mkdir()
            a=sources/"a.pdf";b=sources/"b.pdf"
            a.write_bytes(make_source("A",1,"section.1",style))
            b.write_bytes(make_source("B",2,"section.1",style))
            source_bytes=[a.read_bytes(),b.read_bytes()]
            good=case/"good.pdf";bad=case/"bad.pdf"

            def merge(source_data,path):
                writer=PdfWriter()
                for data in source_data:writer.append(BytesIO(data))
                with path.open("wb") as f:writer.write(f)

            merge(source_bytes,bad)
            merge([make_source("A",1,"a-section.1",style),
                   make_source("B",2,"b-section.1",style)],good)
            manifest=case/"source-list.json";contract=case/"navigation.json"
            manifest.write_text(json.dumps([
                {"id":"book-a","path":a.name,"sha256":digest(source_bytes[0])},
                {"id":"book-b","path":b.name,"sha256":digest(source_bytes[1])}]),encoding="utf8")

            def cli(mode,args,expected):
                proc=subprocess.run([sys.executable,"-B","-m","examples.pdf_merge_navigation_contract",
                                     mode,*map(str,args)],capture_output=True,timeout=30)
                if proc.returncode!=expected:
                    raise RuntimeError(f"expected exit {expected}, got {proc.returncode}: {proc.stderr!r}")
                return json.loads(proc.stdout) if proc.stdout else None

            created=cli("capture",[manifest,sources,"--require-manifest-sha256",
                                   digest(manifest.read_bytes()),"--out",contract],0)
            pin=created["contract_sha256"]
            if digest(contract.read_bytes())!=pin:raise RuntimeError("incorrect contract pin")
            archive=case/"archived"
            sources.rename(archive)
            manifest.rename(case/"archived-list.json")
            if sources.exists() or manifest.exists():raise RuntimeError("source not archived")
            for label,pdf,code in [("namespaced",good,0),("collision",bad,1)]:
                result=cli("verify",[contract,pdf,"--require-contract-sha256",pin],code)
                if (not result["rendered_pages_match"] or result["matches"]!=(code==0)
                        or result["expected_pages"]!=6 or result["received_pages"]!=6):
                    raise RuntimeError("unexpected page or navigation result")
                if code==1:
                    links=result["link_differences"]
                    if [(x["source_page"],x["expected_target"],x["received_target"]) for x in links]!=[(4,6,2)]:
                        raise RuntimeError("unexpected colliding link")
                    expected_bookmarks=[{"bookmark_ordinal":2,"expected_target":6,
                                         "received_target":2}] if style=="action" else []
                    if result["bookmark_differences"]!=expected_bookmarks:
                        raise RuntimeError("unexpected colliding bookmark")
                results.append({"style":style,"case":label,"exit":code,
                                "rendered_pages_match":result["rendered_pages_match"],
                                "bookmark_differences":result["bookmark_differences"],
                                "link_differences":result["link_differences"]})
            cli("verify",[contract,good,"--require-contract-sha256","0"*64],2)
            if [ (archive/name).read_bytes() for name in ("a.pdf","b.pdf") ]!=source_bytes:
                raise RuntimeError("source modified")
    return {"fictional":True,"original_sources_archived":True,"wrong_pins_refused":2,
            "cases":results}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    result=run()
    if args.json:print(json.dumps(result,sort_keys=True,indent=2))
    else:
        print("Fictional PDFs only; no original documents or external calls.")
        for row in result["cases"]:
            print(f"{row['style']} / {row['case']}: exit {row['exit']}; "
                  f"equal page rasters={row['rendered_pages_match']}; "
                  f"bookmark differences={len(row['bookmark_differences'])}; "
                  f"link differences={len(row['link_differences'])}")
        print("All four merge cases and two incorrect-pin controls matched.")
