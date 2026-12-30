"""Compare explicit PDF page Tabs and catalog Direction declarations, not actual navigation."""
import argparse, hashlib, json, re
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import NameObject, DictionaryObject, ArrayObject
from examples.pdf_catalog_language_review import read

def declaration(obj,key,allowed):
    if key not in obj:return None
    v=obj[key]
    if not isinstance(v,NameObject) or str(v) not in allowed:raise ValueError('unsupported explicit name declaration')
    return str(v)

def inspect(raw,page):
    r=PdfReader(BytesIO(raw),strict=True)
    if r.is_encrypted or not 1<=len(r.pages)<=1000 or type(page) is not int or not 0<=page<len(r.pages):raise ValueError('bounded selected page required')
    p=r.pages[page]
    tabs=declaration(p,'/Tabs',('/R','/C','/S'))
    root=r.root_object
    prefs=root['/ViewerPreferences'] if '/ViewerPreferences' in root else DictionaryObject()
    if not isinstance(prefs,DictionaryObject):raise ValueError('unsupported viewer preferences')
    direction=declaration(prefs,'/Direction',('/L2R','/R2L'))
    anns=p['/Annots'] if '/Annots' in p else ArrayObject()
    if not isinstance(anns,ArrayObject) or len(anns)>10000:raise ValueError('unsupported annotation inventory')
    return {'tabs':tabs,'direction':direction,'annotation_count':len(anns)}

def compare(approved,delivered,pin,approved_page,delivered_page):
    a,b=read(approved),read(delivered);da,db=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{64}',pin) or da!=pin:raise ValueError('approved source digest mismatch')
    x,y=inspect(a,approved_page),inspect(b,delivered_page)
    if x['tabs'] not in ('/R','/C') or not x['annotation_count']:raise ValueError('approved explicit row/column tab declaration and annotations required')
    changed=[k for k in ('tabs','direction','annotation_count') if x[k]!=y[k]]
    return {'scope':'explicit_page_tabs_catalog_direction_and_annotation_count_not_navigation',
            'matches':not changed,'changed':changed,'approved':x,'delivered':y,
            'approved_sha256':da,'delivered_sha256':db,'approved_page_zero_based':approved_page,'delivered_page_zero_based':delivered_page,'keyboard_navigation_checked':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('--approved-page',type=int,required=True);p.add_argument('--delivered-page',type=int,required=True);p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.require_approved_sha256,a.approved_page,a.delivered_page)
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,PdfReadError,RecursionError):p.exit(2,'PDF tab declaration evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
