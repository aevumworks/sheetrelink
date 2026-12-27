"""Fictional three-page native PDF fixtures; no user files are read."""
from io import BytesIO

def make_source(label,target,name,style):
    import pymupdf
    from pypdf import PdfReader,PdfWriter
    from pypdf.generic import DictionaryObject,NameObject,TextStringObject
    with pymupdf.open() as doc:
        for i in range(3):
            doc.new_page(width=200,height=150).insert_text((20,40),f"{label} page {i}")
        data=doc.tobytes()
    w=PdfWriter()
    for p in PdfReader(BytesIO(data)).pages:w.add_page(p)
    w.add_named_destination(name,page_number=target)
    dest=TextStringObject(name)
    def attach(obj):
        if style=="action":
            obj[NameObject("/A")]=DictionaryObject({NameObject("/S"):NameObject("/GoTo"),NameObject("/D"):dest})
            obj.pop(NameObject("/Dest"),None)
        else:
            obj[NameObject("/Dest")]=dest
            obj.pop(NameObject("/A"),None)
    bookmark=w.add_outline_item(title=f"{label} heading",page_number=0)
    attach(bookmark.get_object())
    link=DictionaryObject({NameObject("/Type"):NameObject("/Annot"),NameObject("/Subtype"):NameObject("/Link"),
                           NameObject("/Rect"):w.pages[0].mediabox})
    attach(link)
    w.add_annotation(page_number=0,annotation=link)
    out=BytesIO();w.write(out)
    return out.getvalue()
