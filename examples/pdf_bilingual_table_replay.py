"""Actual PyMuPDF line-based tables; compare literal grid against independent fictional source."""
import json
import io
from contextlib import redirect_stdout
from pathlib import Path
from examples.pdf_table_export_receipt import review,sha

def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()

def replay():
    import pymupdf
    root=Path(__file__).resolve().parent/"bilingual-table";rows=[]
    for mode in ("ltr","rtl"):
        pdf=(root/(mode+".pdf")).read_bytes()
        # Physical column order is explicitly selected from the synthetic design,
        # not inferred by the same table extractor that supplies the result.
        expected=[["ID","Description","Amount"]]+[[f"{i:04d}","VALUE "+word,"12.34"] for i,word in enumerate(("قيمة","مبلغ","نص"),1)]
        if mode=="rtl":expected=[r[::-1] for r in expected]
        approved=enc({"pdf_sha256":sha(pdf),"rows":expected})
        with pymupdf.open(stream=pdf,filetype="pdf") as doc:
            page=doc[0]
            opts={"use_layout":False} if pymupdf.VersionBind=="2.3" else {}
            with redirect_stdout(io.StringIO()):
                tables=page.find_tables(**opts).tables
            if len(tables)!=1:raise ValueError("expected one table")
            t=tables[0]
            actual=t.extract()
            # This is a controlled alternative route, not a general fix for bidi.
            clip=[[page.get_textbox(c).strip(" \t\r\n") if c is not None else None for c in row.cells] for row in t.rows]
        a=review(pdf,approved,enc({"pdf_sha256":sha(pdf),"rows":actual}),sha(approved))
        b=review(pdf,approved,enc({"pdf_sha256":sha(pdf),"rows":clip}),sha(approved))
        if a["matched"] or a["different_cells"]!=[{"row":i,"column":2} for i in (2,3,4)] or not b["matched"]:
            raise ValueError("unexpected fixture result")
        rows.append({"direction":mode,"pdf_sha256":sha(pdf),"cells":12,"table_differences":a["different_cells"],
                     "clip_matched":b["matched"],"table_words":[actual[i][1] for i in range(1,4)],
                     "clip_words":[clip[i][1] for i in range(1,4)]})
    return {"pymupdf":pymupdf.VersionBind,"cases":rows}

if __name__=="__main__":print(json.dumps(replay(),ensure_ascii=True,sort_keys=True,indent=2))
