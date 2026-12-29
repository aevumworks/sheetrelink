"""Verify typed choice-widget preparation before writing, then inspect saved bytes."""
from io import BytesIO
import hashlib,json
from pathlib import Path
from tempfile import TemporaryDirectory
import pypdf
from examples.pdf_choice_flag_replay import make,fill
from examples.pdf_choice_flag_review import review

def replay():
    rows=[]
    for value in (0,1,2,4,131072,2097152):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            approved=json.dumps({"Option":value}).encode()
            contract=root/"approval.json";contract.write_bytes(approved)
            for mode in ("plain","prepared"):
                writer,raw=make(value,mode)
                pdf=root/(mode+".pdf");pdf.write_bytes(raw)
                checked=review(pdf,contract,hashlib.sha256(approved).hexdigest())
                memory=fill(writer)
                reopened=fill(pypdf.PdfWriter(clone_from=pypdf.PdfReader(BytesIO(raw))))
                if pdf.read_bytes()!=raw or contract.read_bytes()!=approved:raise ValueError("input modified")
                rows.append({"value":value,"mode":mode,"memory":memory,"reopened":reopened,
                             "saved_flag_matched":checked["matched"]})
    return {"version":pypdf.__version__,"rows":rows}

if __name__=="__main__":print(json.dumps(replay(),indent=2))
