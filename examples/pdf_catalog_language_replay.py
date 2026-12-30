"""Synthetic page transfer, independently inspected by pypdf and PyMuPDF."""
import hashlib,io,json,tempfile
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,TextStringObject
import pymupdf
from examples.pdf_catalog_language_review import compare

def pdf(lang):
    b=io.BytesIO();c=Canvas(b,pagesize=(240,160));c.drawString(20,80,'Fictional delivery report');c.save()
    w=PdfWriter(clone_from=PdfReader(io.BytesIO(b.getvalue())));w.root_object[NameObject('/Lang')]=TextStringObject(lang);o=io.BytesIO();w.write(o);return o.getvalue()

def project(raw):
    r=PdfReader(io.BytesIO(raw));v=r.root_object.get('/Lang');a=str(v) if v is not None else None
    with pymupdf.open(stream=raw,filetype='pdf') as d:
        typ,val=d.xref_get_key(d.pdf_catalog(),'Lang');lang=val if typ=='string' else None
        p=d[0];pixels=hashlib.sha256(p.get_pixmap().samples).hexdigest();text=p.get_text()
    if a!=lang:raise ValueError('independent declaration readers disagree')
    return {'lang':a,'pixel':pixels,'text':text}

def run():
    rows=[]
    with tempfile.TemporaryDirectory(prefix='catalog-language-') as td:
        p=Path(td);source=p/'source.pdf';delivered=p/'delivery.pdf'
        for lang in ('en-US','fr-FR','zh-CN'):
            raw=pdf(lang);source.write_bytes(raw);expected=project(raw)
            for mode in ('clone','append','insert','explicit_restore','changed_language'):
                if mode=='insert':
                    with pymupdf.open(stream=raw,filetype='pdf') as doc,pymupdf.open() as out:out.insert_pdf(doc);payload=out.tobytes()
                else:
                    w=PdfWriter(clone_from=PdfReader(io.BytesIO(raw))) if mode=='clone' else PdfWriter()
                    if mode!='clone':w.append(PdfReader(io.BytesIO(raw)))
                    if mode in ('explicit_restore','changed_language'):w.root_object[NameObject('/Lang')]=TextStringObject(lang if mode=='explicit_restore' else 'de-DE')
                    o=io.BytesIO();w.write(o);payload=o.getvalue()
                delivered.write_bytes(payload);result=project(payload);receipt=compare(source,delivered,hashlib.sha256(raw).hexdigest())
                if receipt['matches']!=(result['lang']==lang) or source.read_bytes()!=raw:raise ValueError('receipt disagreement')
                rows.append({'language':lang,'mode':mode,'observed':result['lang'],'pixels_equal':result['pixel']==expected['pixel'],'text_equal':result['text']==expected['text'],'declared_match':receipt['matches']})
    return {'cases':rows}
if __name__=='__main__':print(json.dumps(run(),indent=2))
