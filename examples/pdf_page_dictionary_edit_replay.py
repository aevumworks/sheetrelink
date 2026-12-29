"""Actual PyMuPDF nested dictionary update and page-local alias controls."""
import hashlib,json
from collections import Counter
import pymupdf as fitz
import pypdf
from pdf_page_dictionary_edit import review

def replay():
    counts=Counter();samples={}
    for layout in ('direct','separate','shared'):
        for new in ('second','(nested) \\ string','中é😀',''):
            source=fitz.open()
            source.new_page();source.new_page();pages=[p.xref for p in source]
            definition='<< /Choice (first) /Keep (unchanged) >>'
            shared=None
            for i,p in enumerate(pages):
                if layout=='direct':source.xref_set_key(p,'Example',definition)
                else:
                    if shared is None or layout=='separate':shared=source.get_new_xref();source.update_object(shared,definition)
                    source.xref_set_key(p,'Example',f'{shared} 0 R')
            approved=source.tobytes();source.close();pin=hashlib.sha256(approved).hexdigest()
            for mode in ('nested','owner','page_local'):
                doc=fitz.open(stream=approved,filetype='pdf');page=doc[0].xref;content=fitz.get_pdf_str(new)
                try:
                    if mode=='nested' or layout=='direct':doc.xref_set_key(page,'Example/Choice',content)
                    else:
                        kind,val=doc.xref_get_key(page,'Example');assert kind=='xref';child=int(val.split()[0])
                        if mode=='page_local' and layout=='shared':
                            copied=doc.get_new_xref();doc.update_object(copied,doc.xref_object(child));doc.xref_set_key(page,'Example',f'{copied} 0 R');child=copied
                        doc.xref_set_key(child,'Choice',content)
                    delivered=doc.tobytes();result=review(approved,delivered,pin,'/Example','/Choice',0,new)
                    state='match' if result['matched'] else 'different'
                    if state!='match':
                        from pdf_page_dictionary_edit import inspect
                        rows,alias=inspect(delivered,'/Example');samples.setdefault(layout+'/'+mode,{'expected_first':new,'observed_choices':[x['values'].get('/Choice') for x in rows],'different_pages':result['different_pages'],'different_alias_pages':result['different_alias_pages']})
                except (ValueError,RuntimeError,AttributeError,KeyError) as e:state='rejected';samples.setdefault(layout+'/'+mode,{'exception_type':type(e).__name__})
                finally:doc.close()
                counts[layout+'/'+mode+'/'+state]+=1
    return {'pymupdf':fitz.__version__,'pypdf':pypdf.__version__,'trials':sum(counts.values()),'counts':dict(counts),'examples':samples}
if __name__=='__main__':print(json.dumps(replay(),ensure_ascii=False,sort_keys=True,indent=2))
