"""Actual numeric CJK table extraction: whole-page versus explicit cells."""
import io
import json
from examples.pdf_cell_text_receipt import SCHEMA,sha,review


def plan():
    return json.dumps({"schema":SCHEMA,"cells":[{"id":str(i),"page":1,"box":[a,80,b,100],"expected":e}
        for i,(a,b,e) in enumerate(((80,108.5,"8,800"),(108.5,142,"11,000"),(142,153,"1")))]},sort_keys=True).encode()


def fixture(values,font="HeiseiMin-W3",rotate=False):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Table
    if font=="HeiseiMin-W3":pdfmetrics.registerFont(UnicodeCIDFont(font))
    b=io.BytesIO();c=canvas.Canvas(b,pagesize=(300,300))
    if rotate:c.setPageRotation(90)
    t=Table([values],colWidths=[28.5,33.5,11],rowHeights=[20])
    t.setStyle([("FONT",(0,0),(-1,-1),font,10),("LEFTPADDING",(0,0),(-1,-1),3),("RIGHTPADDING",(0,0),(-1,-1),3)])
    t.wrapOn(c,300,300);t.drawOn(c,80,200);c.save()
    return b.getvalue()



def replay():
    from pypdf import PdfReader,__version__
    cases=[]
    for font in ("HeiseiMin-W3","Helvetica"):
        data=fixture(["8,800","11,000","1"],font=font)
        observed=PdfReader(io.BytesIO(data)).pages[0].extract_text()
        row={"font":font,"pypdf_page_text":observed}
        if font=="HeiseiMin-W3":
            p=plan()
            result=review(data,p,sha(p))
            assert result["matched"] is True
            row["dual_reader_cells"]=[c["status"] for c in result["cells"]]
        cases.append(row)
    expected={"6.21.4":["8,800\n11,000\n1\n"]*2,"7.4.2":["8,80011,0001","8,800 11,000 1"]}
    assert [c["pypdf_page_text"] for c in cases]==expected[__version__]
    return {"pypdf":__version__,"cases":cases}

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
