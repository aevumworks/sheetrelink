from io import BytesIO
import json,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.pdf_choice_flag_review import review
from examples.pdf_choice_flag_prepare import prepare
from pypdf import PdfReader,PdfWriter,__version__
from pypdf.generic import DictionaryObject,NameObject,NumberObject,TextStringObject
import pymupdf
def make(value,mode):
    w=PdfWriter()
    p=w.add_blank_page(180,100)
    field={"/Subtype":"/Widget","/FT":"/Ch","/T":"Option","/Rect":[12,20,160,75],"/Opt":["Alpha","Beta"]}
    if mode!="omitted":field["/Ff"]=NumberObject(value) if mode=="typed" else float(value) if mode=="real" else value
    if mode=="prepared":
        original=field.copy()
        field=prepare(field,expected_name="Option",expected_flags=value)
        if type(original["/Ff"]) is not int or original["/Ff"]!=value:
            raise ValueError("original field changed")
    w.add_annotation(p,field);w.reattach_fields(p)
    form=w.root_object["/AcroForm"]
    form[NameObject("/DA")]=TextStringObject("/Helvetica 10 Tf 0 g")
    form[NameObject("/DR")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/Helvetica"):DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})})})
    out=BytesIO();w.write(out);return w,out.getvalue()
def fill(w):
    try:
        w.update_page_form_field_values(w.pages[0],{"Option":"Beta"},auto_regenerate=False)
        return "matched" if w.get_fields()["Option"]["/V"]=="Beta" else "wrong"
    except Exception as e:return type(e).__name__
def replay():
    rows=[]
    for value in (0,1,2,4,131072,2097152):
        for mode in ("plain","typed","real")+(("omitted",) if value==0 else ()):
            w,raw=make(value,mode)
            field=PdfReader(BytesIO(raw)).get_fields()["Option"]
            with pymupdf.open(stream=raw,filetype="pdf") as doc:
                page=doc[0];widget=next(page.widgets())
                key,lex=doc.xref_get_key(widget.xref,"Ff")
                reported=widget.field_flags
            with TemporaryDirectory() as tmp:
                root=Path(tmp); pdf=root/"synthetic.pdf"; pdf.write_bytes(raw)
                contract=root/"approval.json"; approved=json.dumps({"Option":value}).encode()
                contract.write_bytes(approved)
                checked=review(pdf,contract,hashlib.sha256(approved).hexdigest())
                if pdf.read_bytes()!=raw or contract.read_bytes()!=approved:raise ValueError("input changed")
            rows.append(dict(review=checked["fields"][0]["status"],value=value,mode=mode,pdf_type=type(field.get("/Ff")).__name__,raw_kind=key,raw_value=lex,reported=reported,memory=fill(w),reopened=fill(PdfWriter(clone_from=PdfReader(BytesIO(raw))))))
    return {"version":__version__,"rows":rows}
if __name__=="__main__":print(json.dumps(replay(),indent=2))
