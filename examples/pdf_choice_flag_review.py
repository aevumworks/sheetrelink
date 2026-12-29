"""Read-only check of explicitly approved standalone choice-widget /Ff integers."""
import argparse
import hashlib
import json
from pathlib import Path
import re

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate approved name")
        result[k]=v
    return result

def review(pdf,contract,pin):
    import pymupdf
    with Path(contract).open("rb") as f: raw=f.read(16385)
    if len(raw)>16384 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved contract pin")
    expected=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if type(expected) is not dict or not 1<=len(expected)<=32 or any(
        not isinstance(k,str) or not k or len(k)>256 or type(v) is not int or not 0<=v<=0xffffffff
        for k,v in expected.items()):
        raise ValueError("approved field-name to explicit integer flag map required")
    pdf=Path(pdf)
    if not pdf.is_file() or pdf.stat().st_size>32*1024*1024:
        raise ValueError("bounded PDF required")
    observed={};count=0
    with pymupdf.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or doc.page_count>1000:
            raise ValueError("bounded accessible PDF required")
        for page in doc:
            for widget in page.widgets():
                count+=1
                if count>10000:raise ValueError("widget budget")
                name=widget.field_name
                if name not in expected:continue
                if name in observed:raise ValueError("ambiguous widget name")
                keys=doc.xref_get_keys(widget.xref)
                if "Parent" in keys or doc.xref_get_key(widget.xref,"FT")!=("name","/Ch"):
                    raise ValueError("only standalone directly typed choice widgets supported")
                kind,value=doc.xref_get_key(widget.xref,"Ff")
                if "Ff" not in keys:status="absent_default" # legal default, not explicit
                elif kind!="int" or not re.fullmatch(r"[+-]?[0-9]{1,11}",value):
                    status="not_integer"
                elif int(value)!=expected[name]:status="different"
                else:status="matched"
                observed[name]=status
    fields=[{"name":name,"status":observed.get(name,"missing")} for name in expected]
    return {"scope":"explicit_standalone_choice_widget_flag_integer","matched":all(
        row["status"]=="matched" for row in fields),"fields":fields}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("contract",type=Path)
    p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:result=review(a.pdf,a.contract,a.require_contract_sha256)
    except Exception as error:p.exit(2,"choice flag review unavailable ("+type(error).__name__+")\n")
    print(json.dumps(result,ensure_ascii=True,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
