"""Compare explicitly declared default PDF catalog language, not document accessibility."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import TextStringObject

LIMIT=32*1024*1024


def read(path):
    p=Path(path)
    if not p.is_file():raise ValueError('trusted local PDF required')
    with p.open('rb') as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('PDF exceeds review budget')
    return raw


def language(raw):
    r=PdfReader(BytesIO(raw),strict=True)
    if r.is_encrypted or not 1<=len(r.pages)<=1000:raise ValueError('bounded readable PDF required')
    root=r.root_object
    if '/Lang' not in root:return None
    v=root['/Lang']
    # A deliberately limited spelling check, not a complete BCP 47 registry validator.
    if not isinstance(v,TextStringObject) or not re.fullmatch(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,7}',str(v)):
        raise ValueError('unsupported explicit catalog language')
    return str(v).lower()


def compare(approved,delivered,pin):
    a,b=read(approved),read(delivered);da,db=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    if not isinstance(pin,str) or not re.fullmatch(r'[0-9a-f]{64}',pin) or da!=pin:raise ValueError('approved source digest mismatch')
    x,y=language(a),language(b)
    if x is None:raise ValueError('approved explicit language required')
    return {'scope':'explicit_default_pdf_catalog_language_literal_case_insensitive','matches':x==y,
            'status':'missing' if y is None else 'same' if x==y else 'changed','approved_language':x,'delivered_language':y,
            'approved_sha256':da,'delivered_sha256':db,'accessibility_checked':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.require_approved_sha256)
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,PdfReadError):p.exit(2,'catalog language evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
