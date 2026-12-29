"""Independent page-local edit receipt for one flat PDF string dictionary."""
import hashlib,re
from io import BytesIO
from pypdf import PdfReader
from pypdf.generic import DictionaryObject,IndirectObject,TextStringObject


def inspect(raw,dict_name):
    if type(raw) is not bytes or not 1<=len(raw)<=8*1024*1024:raise ValueError('bounded PDF bytes')
    if type(dict_name) is not str or not re.fullmatch(r'/[A-Za-z0-9_]{1,64}',dict_name):raise ValueError('simple PDF dictionary name')
    reader=PdfReader(BytesIO(raw),strict=True)
    if reader.is_encrypted or not 1<=len(reader.pages)<=64:raise ValueError('bounded unencrypted page roster')
    rows=[];refs=[]
    for page in reader.pages:
        obj=page.raw_get(dict_name);ref=(obj.idnum,obj.generation) if isinstance(obj,IndirectObject) else None
        d=obj.get_object()
        if not isinstance(d,DictionaryObject) or len(d)>64:raise ValueError('flat bounded dictionary')
        values={}
        for key,v in d.items():
            if not isinstance(v,TextStringObject) or len(v.encode('utf8'))>4096:raise ValueError('literal PDF string values only')
            values[str(key)]=str(v)
        rows.append({'indirect':ref is not None,'values':values});refs.append(ref)
    groups=[sorted(i for i,x in enumerate(refs) if x==r) if r is not None else [j] for j,r in enumerate(refs)]
    return rows,groups


def review(approved,delivered,pin,dict_name,field,page_index,new_value):
    if type(approved) is not bytes or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError('approved source digest')
    if type(field) is not str or not re.fullmatch(r'/[A-Za-z0-9_]{1,64}',field) or type(new_value) is not str or len(new_value.encode('utf8'))>4096:raise ValueError('explicit edit field and text')
    expected,alias=inspect(approved,dict_name);observed,actual_alias=inspect(delivered,dict_name)
    if type(page_index) is not int or not 0<=page_index<len(expected) or field not in expected[page_index]['values']:raise ValueError('approved page/field identity')
    if expected[page_index]['values'][field]==new_value:raise ValueError('explicit changed value required')
    expected[page_index]['values'][field]=new_value
    # Scope is the selected page, not all pages sharing the indirect object.
    alias=[[i for i in group if i!=page_index] if j!=page_index else [page_index] for j,group in enumerate(alias)]
    fields=[i for i,(a,b) in enumerate(zip(expected,observed)) if a!=b]
    topology=[i for i,(a,b) in enumerate(zip(alias,actual_alias)) if a!=b]
    return {'matched':expected==observed and alias==actual_alias,'expected_pages':len(expected),'observed_pages':len(observed),'different_pages':fields,'different_alias_pages':topology,'source_sha256':pin,'delivered_sha256':hashlib.sha256(delivered).hexdigest()}


def verify_plan(approved,delivered,plan_bytes,pin):
    import json
    if type(plan_bytes) is not bytes or not 1<=len(plan_bytes)<=65536 or hashlib.sha256(plan_bytes).hexdigest()!=pin:raise ValueError('approved plan digest')
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    def invalid(_):raise ValueError('nonfinite plan field')
    plan=json.loads(plan_bytes.decode('utf8'),object_pairs_hook=unique,parse_constant=invalid)
    if type(plan) is not dict or set(plan)!={'source_sha256','dictionary','field','page_index','new_value'} or type(plan['source_sha256']) is not str or not re.fullmatch('[0-9a-f]{64}',plan['source_sha256']):
        raise ValueError('explicit bound edit plan')
    return review(approved,delivered,plan['source_sha256'],plan['dictionary'],plan['field'],plan['page_index'],plan['new_value'])|{'plan_sha256':pin}


def main():
    import argparse,json,logging
    from pathlib import Path
    from pypdf.errors import PdfReadError
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('plan',type=Path);p.add_argument('--require-plan-sha256',required=True);a=p.parse_args()
    # CLI emits only its explicit receipt or an unavailable diagnostic.
    logging.getLogger('pypdf').setLevel(logging.CRITICAL)
    def read(path,limit):
        with path.open('rb') as f:return f.read(limit+1)
    try:result=verify_plan(read(a.approved,8*1024*1024),read(a.delivered,8*1024*1024),read(a.plan,65536),a.require_plan_sha256)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,PdfReadError,RecursionError,OverflowError):p.exit(2,'PDF dictionary evidence unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
