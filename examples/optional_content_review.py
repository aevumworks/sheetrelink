"""Flag PDF catalog optional-content declarations, not effective layer visibility."""
import argparse
import json
from pathlib import Path


def declarations(path):
    from pypdf import PdfReader
    from pypdf.generic import DictionaryObject, ArrayObject, NameObject
    if not path.is_file() or path.stat().st_size>32*1024*1024:
        raise ValueError('expected a small local PDF')
    with path.open('rb') as stream:
        reader=PdfReader(stream,strict=True)
        if reader.is_encrypted:
            raise ValueError('encrypted PDF review unavailable')
        root=reader.trailer['/Root']
        if not isinstance(root,DictionaryObject):
            raise ValueError('invalid PDF catalog')
        if '/OCProperties' not in root:
            return {'catalog_has_ocproperties':False,'review_required':False,
                    'declared_group_entries':None,'default_on_entries':None,
                    'default_off_entries':None,'declared_base_state':None}
        properties=root['/OCProperties']
        if not isinstance(properties,DictionaryObject):
            raise ValueError('invalid optional-content declaration')
        def count(obj,key):
            if key not in obj:return None
            entries=obj[key]
            if not isinstance(entries,ArrayObject) or len(entries)>10000:
                raise ValueError('invalid or excessive optional-content array')
            return len(entries)
        default=properties['/D'] if '/D' in properties else DictionaryObject()
        if not isinstance(default,DictionaryObject):
            raise ValueError('invalid default optional-content configuration')
        base=default['/BaseState'] if '/BaseState' in default else None
        if base is not None and not isinstance(base,NameObject):
            raise ValueError('invalid declared BaseState')
        return {'catalog_has_ocproperties':True,'review_required':True,
                'declared_group_entries':count(properties,'/OCGs'),
                'default_on_entries':count(default,'/ON'),
                'default_off_entries':count(default,'/OFF'),
                'declared_base_state':str(base) if base is not None else None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf',nargs='+',type=Path,help='trusted local PDF(s) in review order')
    args=p.parse_args()
    try:
        from pypdf.errors import PdfReadError
    except ImportError as exc:
        p.error(str(exc))
    try:
        if len(args.pdf)>16:raise ValueError('up to 16 documents')
        result=[{'document_index':i+1,**declarations(path)} for i,path in enumerate(args.pdf)]
    except (OSError,ValueError,KeyError,TypeError,ImportError,PdfReadError,RecursionError) as exc:
        p.error(str(exc))
    print(json.dumps({'documents':result},indent=2))
    return int(any(r['review_required'] for r in result))


if __name__=='__main__':raise SystemExit(main())
