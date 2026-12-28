"""Native page stamping experiment; all PDFs are synthetic."""
import json
import pymupdf
import pypdf
import pypdfium2 as pdfium
from examples.pdf_page_font_scope import audit

FOOTER="TEST: 80945"


def fixture(mode):
    with pymupdf.open() as form, pymupdf.open() as doc:
        f=form.new_page(width=240,height=110)
        font=pymupdf.Font("helv").buffer
        f.insert_font(fontname="NestedFont",fontbuffer=font)
        f.insert_text((20,30),"Nested form",fontname="NestedFont")
        p=doc.new_page(width=240,height=110)
        p.show_pdf_page(p.rect,form,0)
        if mode!="unstamped":
            name="DifferentFont" if mode=="distinct" else "NestedFont"
            xref=p.insert_font(fontname=name,fontbuffer=font)
            p.insert_text((20,75),FOOTER,fontname=name)
            if mode=="registered":
                typ,value=doc.xref_get_key(p.xref,"Resources")
                assert typ=="xref" and doc.xref_get_key(p.xref,"Resources/Font")[0]=="null"
                doc.xref_set_key(int(value.split()[0]),"Font",f"<< /NestedFont {xref} 0 R >>")
        return doc.tobytes()


def replay():
    cases=[]
    for mode in ("collision","distinct","registered","unstamped"):
        raw=fixture(mode)
        with pymupdf.open(stream=raw,filetype="pdf") as d:
            page=d[0]
            mupdf=FOOTER in page.get_text()
            page_resources= d.xref_get_key(page.xref,"Resources/Font")[0]!="null"
        with pdfium.PdfDocument(raw) as d:
            page=d[0]
            text=page.get_textpage()
            pdfium_has=FOOTER in text.get_text_range()
            text.close()
            page.close()
        cases.append({"mode":mode,"mupdf_footer":mupdf,"pdfium_footer":pdfium_has,
                      "mupdf_page_font_dictionary":page_resources,**audit(raw)})
    return {"pymupdf":pymupdf.__version__,"pypdf":pypdf.__version__,"pdfium":str(pdfium.PYPDFIUM_INFO),"cases":cases}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
