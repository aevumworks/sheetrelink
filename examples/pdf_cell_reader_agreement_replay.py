"""Native PDF reader comparison with unchanged, wrong and stale literal plans."""
import json
from pathlib import Path
from examples.pdf_cell_reader_agreement import verify
from examples.pdf_cell_grid_export import enc
from examples.pdf_table_export_receipt import sha

def replay():
    root=Path(__file__).resolve().parent/"bilingual-table"
    results=[]
    for direction in ("ltr","rtl"):
        pdf=(root/(direction+".pdf")).read_bytes()
        plan=(root/(direction+"-grid.json")).read_bytes()
        ok=verify(pdf,plan,sha(plan))
        wrong=json.loads(plan)
        wrong["rows"][1][1]="VALUE ةميق"
        raw=enc(wrong)
        mismatch=verify(pdf,raw,sha(raw))
        if not ok["matched"] or ok["counts"]["both_match"]!=12:
            raise ValueError("native reader mismatch")
        if mismatch["matched"] or mismatch["different_cells"]!=[
            {"row":2,"column":2,"status":"agree_wrong"}
        ]:raise ValueError("reader agreement accepted wrong literal")
        try:verify(pdf,raw,sha(plan))
        except ValueError:pass
        else:raise ValueError("stale plan accepted")
        results.append({"direction":direction,"both_match":12,"wrong_plan_agree_wrong":1,
                        "stale_plan_refused":True})
    return {"cases":results}

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
