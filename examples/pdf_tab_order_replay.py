"""Actual native page transfer with explicit tab-order and viewer direction."""
import hashlib,io,json,tempfile
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject
import pymupdf
from examples.pdf_tab_order_review import compare,inspect

def set_declarations(w,tabs,direction):
    w.pages[0][NameObject('/Tabs')]=NameObject(tabs)
    w.root_object[NameObject('/ViewerPreferences')]=DictionaryObject({NameObject('/Direction'):NameObject(direction)})

def pdf(tabs,direction):
    b=io.BytesIO();c=Canvas(b,pagesize=(300,300));c.drawString(20,270,'Fictional form')
    for i,(x,y) in enumerate(((30,200),(150,200),(30,150),(150,150))):
        c.acroForm.textfield(name=f'field{i}',x=x,y=y,width=70,height=20,value=f'item {i}')
    c.showPage();c.save()
    w=PdfWriter(clone_from=PdfReader(io.BytesIO(b.getvalue())));set_declarations(w,tabs,direction);o=io.BytesIO();w.write(o);return o.getvalue()

def project(raw):
    expected=inspect(raw,0)
    with pymupdf.open(stream=raw,filetype='pdf') as d:
        page=d[0];key=d.xref_get_key(page.xref,'Tabs');val=key[1] if key[0]=='name' else None
        # Independent native page dictionary, widget/text/pixel observation.
        direction_key=d.xref_get_key(d.pdf_catalog(),'ViewerPreferences/Direction')
        direction=direction_key[1] if direction_key[0]=='name' else None
        if val!=expected['tabs'] or direction!=expected['direction']:raise ValueError('independent declaration readers disagree')
        return {'declared':expected,'pixel':hashlib.sha256(page.get_pixmap().samples).hexdigest(),'text':page.get_text(),'widgets':len(list(page.widgets()))}

def run():
    rows=[]
    with tempfile.TemporaryDirectory(prefix='pdf-tabs-') as td:
        p=Path(td);source=p/'source.pdf';delivery=p/'delivery.pdf'
        for tabs in ('/R','/C'):
            for direction in ('/L2R','/R2L'):
                raw=pdf(tabs,direction);source.write_bytes(raw);a=project(raw)
                for mode in ('clone','append','insert','restore_declarations','wrong_tabs','wrong_direction'):
                    if mode=='insert':
                        with pymupdf.open(stream=raw,filetype='pdf') as doc,pymupdf.open() as out:out.insert_pdf(doc);payload=out.tobytes()
                    else:
                        w=PdfWriter(clone_from=PdfReader(io.BytesIO(raw))) if mode=='clone' else PdfWriter()
                        if mode!='clone':w.append(PdfReader(io.BytesIO(raw)))
                        if mode in ('restore_declarations','wrong_tabs','wrong_direction'):
                            set_declarations(w,('/C' if tabs=='/R' else '/R') if mode=='wrong_tabs' else tabs,('/R2L' if direction=='/L2R' else '/L2R') if mode=='wrong_direction' else direction)
                        o=io.BytesIO();w.write(o);payload=o.getvalue()
                    delivery.write_bytes(payload);b=project(payload);r=compare(source,delivery,hashlib.sha256(raw).hexdigest(),0,0)
                    if source.read_bytes()!=raw or r['matches']!=(a['declared']==b['declared']):raise ValueError('receipt disagreement')
                    rows.append({'tabs':tabs,'direction':direction,'mode':mode,'declared':b['declared'],'matched':r['matches'],'changed':r['changed'],'pixels_equal':a['pixel']==b['pixel'],'text_equal':a['text']==b['text'],'widgets_equal':a['widgets']==b['widgets']})
    return {'cases':rows}
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
