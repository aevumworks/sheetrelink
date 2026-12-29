"""Run real export and independent readback on the two fictional PDFs."""
import csv,io,json,subprocess,sys,tempfile
from pathlib import Path
from examples.pdf_table_export_receipt import sha

def replay():
    import pymupdf
    root=Path(__file__).resolve().parent/"bilingual-table";rows=[]
    with tempfile.TemporaryDirectory(prefix="fictional-grid-export-") as d:
        for mode in ("ltr","rtl"):
            pdf=root/(mode+".pdf");plan=root/(mode+"-grid.json");before=pdf.read_bytes();approved=plan.read_bytes()
            values=json.loads(approved)["rows"]
            for fmt in ("json","csv"):
                output=Path(d)/(mode+"."+fmt);cmd=[sys.executable,"-B","-m","examples.pdf_cell_grid_export"]
                args=[str(pdf),str(plan),str(output),"--format",fmt,"--require-plan-sha256",sha(approved)]
                def call(action,status):
                    r=subprocess.run(cmd+[action,*args],capture_output=True,timeout=20)
                    if r.returncode!=status:raise ValueError("unexpected export receipt: "+str(r.returncode))
                    return json.loads(r.stdout) if r.returncode in (0,1) else None
                result=call("extract",0);candidate=output.read_bytes()
                decoded=json.loads(candidate)["rows"] if fmt=="json" else list(csv.reader(io.StringIO(candidate.decode("utf8"),newline=""),strict=True))
                if decoded!=values or not result["matched"]:raise ValueError("literal grid mismatch")
                call("verify",0);call("extract",2)
                if output.read_bytes()!=candidate:raise ValueError("candidate overwrite")
                # Preserve row count but replace one Arabic word with its reverse.
                wrong=[list(row) for row in decoded];wrong[1][1]="VALUE ةميق"
                if fmt=="json":
                    obj=json.loads(candidate);obj["rows"]=wrong;output.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf8")
                else:
                    f=io.StringIO(newline="");csv.writer(f,lineterminator="\r\n").writerows(wrong);output.write_bytes(f.getvalue().encode("utf8"))
                rejected=call("verify",1)
                if rejected["different_cells"]!=[{"row":2,"column":2}]:raise ValueError("unexpected wrong-value grid")
                rows.append({"direction":mode,"format":fmt,"cells":12,"candidate_sha256":sha(candidate),
                             "verified":True,"existing_output_refused":True,"wrong_value_refused":True})
            if before!=pdf.read_bytes() or approved!=plan.read_bytes():raise ValueError("source or plan changed")
    return {"pymupdf":pymupdf.VersionBind,"cases":rows}

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
