"""Review explicit PDF logical page labels using two independent native readers."""
import argparse
from collections import Counter
import json
import io
from pathlib import Path


READER_PAIRS=("pypdf-pymupdf","pypdf-pdfium")

def inventory(path,reader_pair=READER_PAIRS[0]):
    import pymupdf
    from pypdf import PdfReader
    path=Path(path)
    if not path.is_file() or reader_pair not in READER_PAIRS:
        raise ValueError("expected local PDF and supported reader pair")
    with path.open("rb") as source:raw=source.read(64*1024*1024+1)
    if len(raw)>64*1024*1024:raise ValueError("PDF byte budget")
    return inventory_bytes(raw,reader_pair)


def inventory_bytes(raw,reader_pair=READER_PAIRS[0]):
    import pymupdf
    from pypdf import PdfReader
    if type(raw) is not bytes or len(raw)>64*1024*1024 or reader_pair not in READER_PAIRS:
        raise ValueError("bounded PDF bytes and reader pair required")
    # Each reader sees the same captured bytes, not a separately reopened path.
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        r=PdfReader(io.BytesIO(raw),strict=True)
        if not doc.is_pdf or doc.needs_pass or r.is_encrypted or not 1<=doc.page_count<=2000:
            raise ValueError("unsupported PDF")
        count=len(r.pages)
        if count!=doc.page_count:raise ValueError("page count disagreement")
        pypdf_declared="/PageLabels" in r.trailer["/Root"]
        mupdf_declared=doc.xref_get_key(doc.pdf_catalog(),"PageLabels")[0]!="null"
        if pypdf_declared!=mupdf_declared:raise ValueError("declaration disagreement")
        a=r.page_labels
        b=[page.get_label() for page in doc]
    def validate(labels):
        if len(labels)!=count or any(not isinstance(v,str) or len(v)>4096 for v in labels):
            raise ValueError("unsupported label inventory")
    validate(a);validate(b)
    mupdf_disagreements=[i+1 for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    if reader_pair=="pypdf-pdfium":
        import pypdfium2
        with pypdfium2.PdfDocument(raw) as doc:
            if len(doc)!=count:raise ValueError("PDFium page count disagreement")
            b=[doc.get_page_label(i) for i in range(count)]
        validate(b)
    disagreements=[i+1 for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    def duplicates(values):
        return sum(v>1 for v in Counter(values).values())
    return {"page_count":count,"declared":pypdf_declared,
            "native_disagreement_ordinals":disagreements,
            "pymupdf_disagreement_ordinals":mupdf_disagreements,
            "duplicate_groups":duplicates(a) if pypdf_declared and not disagreements else None,
            "blank_labels":sum(v=="" for v in a) if pypdf_declared and not disagreements else None,
            "labels":a if pypdf_declared and not disagreements else None}


def compare(reference,candidate,require_unique=False,reader_pair=READER_PAIRS[0]):
    a,b=inventory(reference,reader_pair),inventory(candidate,reader_pair)
    report={"reference":{k:v for k,v in a.items() if k!="labels"},
            "candidate":{k:v for k,v in b.items() if k!="labels"},
            "status":"unavailable","changed_physical_pages":None,
            "require_unique":require_unique,"reader_pair":reader_pair}
    # Absent reference declarations and native-reader disagreement cannot
    # certify approved explicit page labels. Absence on the candidate is a
    # confirmed declaration loss, even when a reader emits default numbers.
    if not a["declared"] or a["labels"] is None:return report
    if not b["declared"]:
        report["status"]="different";return report
    if b["labels"] is None:return report
    changed=[i+1 for i in range(max(a["page_count"],b["page_count"]))
             if i>=len(a["labels"]) or i>=len(b["labels"]) or a["labels"][i]!=b["labels"][i]]
    report["changed_physical_pages"]=changed
    unique=not(a["duplicate_groups"] or b["duplicate_groups"] or a["blank_labels"] or b["blank_labels"])
    report["status"]="different" if changed or (require_unique and not unique) else "matches"
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference",type=Path);parser.add_argument("candidate",type=Path)
    parser.add_argument("--require-unique",action="store_true")
    parser.add_argument("--reader-pair",choices=READER_PAIRS,default=READER_PAIRS[0])
    args=parser.parse_args()
    try:r=compare(args.reference,args.candidate,args.require_unique,args.reader_pair)
    except Exception:
        parser.exit(2,"page label evidence unavailable\n")
    print(json.dumps(r,indent=2))
    return {"matches":0,"different":1,"unavailable":2}[r["status"]]


if __name__=="__main__":raise SystemExit(main())
