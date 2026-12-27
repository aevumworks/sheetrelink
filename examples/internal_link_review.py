"""Review explicit internal PDF link target page ordinals on a selected source page."""
import argparse
import json
import math
from pathlib import Path


def view_signature(dest):
    from pypdf.generic import NameObject, NumberObject, FloatObject, NullObject
    modes={"/XYZ":3,"/Fit":0,"/FitB":0,"/FitH":1,"/FitBH":1,
           "/FitV":1,"/FitBV":1,"/FitR":4}
    if len(dest)<2 or not isinstance(dest[1],NameObject):
        raise ValueError('explicit destination view mode required')
    mode=str(dest[1])
    if mode not in modes or len(dest)!=2+modes[mode]:
        raise ValueError('unsupported destination view')
    values=[]
    for x in dest[2:]:
        if isinstance(x,NullObject) and mode!="/FitR":
            values.append(None)
        elif isinstance(x,(NumberObject,FloatObject)) and math.isfinite(float(x)):
            values.append(float(x))
        else:
            raise ValueError('unsupported destination view parameter')
    return {"mode":mode,"parameters":values}


def quad_signature(ann):
    from pypdf.generic import ArrayObject, NumberObject, FloatObject
    if "/QuadPoints" not in ann:
        return None
    values = ann["/QuadPoints"]
    if (not isinstance(values, ArrayObject) or not 8 <= len(values) <= 2048
            or len(values) % 8):
        raise ValueError("unsupported link quadrilateral declaration")
    if any(not isinstance(v, (NumberObject, FloatObject)) or not math.isfinite(float(v)) for v in values):
        raise ValueError("unsupported link quadrilateral coordinate")
    return [[float(v) for v in values[i:i + 8]] for i in range(0, len(values), 8)]


def inventory(path, number, *, with_count=False, include_view=False, include_quad_points=False):
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, IndirectObject
    if not path.is_file() or path.stat().st_size > 32*1024*1024:
        raise ValueError('expected a trusted PDF of at most 32 MiB')
    with path.open('rb') as f:
        reader=PdfReader(f,strict=True)
        if reader.is_encrypted or not 1<=len(reader.pages)<=1000 or not 1<=number<=len(reader.pages):
            raise ValueError('accessible bounded PDF and valid source page required')
        pages={}
        for i,page in enumerate(reader.pages,1):
            ref=page.indirect_reference
            if not isinstance(ref,IndirectObject) or (ref.idnum,ref.generation) in pages:
                raise ValueError('page identity unavailable or ambiguous')
            pages[ref.idnum,ref.generation]=i
        annotations=reader.pages[number-1].get('/Annots',[])
        annotations=annotations.get_object() if hasattr(annotations,'get_object') else annotations
        if len(annotations)>10000:
            raise ValueError('annotation count exceeds review budget')
        result={}
        for ref in annotations:
            ann=ref.get_object()
            if ann.get('/Subtype')!='/Link':
                continue
            rect=ann.get('/Rect');rect=rect.get_object() if rect is not None else None
            if not isinstance(rect,ArrayObject) or len(rect)!=4:
                raise ValueError('link rectangle unavailable')
            key=tuple(float(x) for x in rect)
            if not all(math.isfinite(x) for x in key) or key in result or key[0]>=key[2] or key[1]>=key[3]:
                raise ValueError('unsupported or ambiguous link region')
            if '/Dest' in ann and '/A' not in ann:
                dest=ann['/Dest']
            elif '/A' in ann and '/Dest' not in ann and ann['/A'].get('/S')=='/GoTo':
                dest=ann['/A'].get('/D')
            else:
                raise ValueError('selected page includes unsupported link action')
            if not isinstance(dest,ArrayObject) or len(dest)<2 or not isinstance(dest[0],IndirectObject):
                raise ValueError('explicit local page destination required')
            destination=pages.get((dest[0].idnum,dest[0].generation))
            if destination is None:
                raise ValueError('destination page reference unresolved')
            if include_quad_points:
                result[key] = (destination, view_signature(dest) if include_view else None, quad_signature(ann))
            else:
                result[key]=(destination,view_signature(dest)) if include_view else destination
        return (result,len(pages)) if with_count else result


def verify_map(value):
    if (not isinstance(value,list) or not 1<=len(value)<=1000
            or any(type(n) is not int for n in value) or set(value)!=set(range(1,len(value)+1))):
        raise ValueError('page map must be a complete one-based bijection')
    return value


def compare(before,after,number,page_map=None,*,compare_view=False,compare_quad_points=False):
    if page_map is None:
        a,b=inventory(before,number,include_view=compare_view,include_quad_points=compare_quad_points),inventory(after,number,include_view=compare_view,include_quad_points=compare_quad_points)
        after_number=number
    else:
        mapping=verify_map(page_map)
        if not 1<=number<=len(mapping):raise ValueError('source page outside page map')
        after_number=mapping[number-1]
        a,ac=inventory(before,number,with_count=True,include_view=compare_view,include_quad_points=compare_quad_points)
        b,bc=inventory(after,after_number,with_count=True,include_view=compare_view,include_quad_points=compare_quad_points)
        if ac!=len(mapping) or bc!=len(mapping):raise ValueError('page map does not span both documents')
    if not a:
        raise ValueError('reference has no explicit internal links on selected page')
    rows=[]
    for rect in sorted(a.keys()|b.keys()):
        old,new=a.get(rect),b.get(rect)
        before_view=after_view=None
        before_quad = after_quad = None
        if compare_quad_points:
            if old is not None: old, before_view, before_quad = old
            if new is not None: new, after_view, after_quad = new
        elif compare_view:
            if old is not None:old,before_view=old
            if new is not None:new,after_view=new
        wanted=old if page_map is None or old is None else mapping[old-1]
        status='extra' if old is None else 'missing' if new is None else 'same' if wanted==new else 'changed_target_page'
        row={'rect_pdf_user_space':list(rect),'before_target_page':old,'after_target_page':new,'status':status}
        if compare_view:
            row.update(before_view=before_view,after_view=after_view)
        if compare_quad_points:
            row.update(before_quad_points=before_quad, after_quad_points=after_quad)
        if status == "same":
            view_changed = compare_view and before_view != after_view
            quad_changed = compare_quad_points and before_quad != after_quad
            if view_changed and quad_changed:
                row["status"] = "changed_destination_view_and_quad_points"
            elif view_changed:
                row["status"] = "changed_destination_view"
            elif quad_changed:
                row["status"] = "changed_quad_points"
        if page_map is not None:row['expected_after_target_page']=wanted
        rows.append(row)
    result={'scope':'selected_page_explicit_internal_link_target_ordinals','source_page':number,
            'matches':all(row['status']=='same' for row in rows),'links':rows}
    if page_map is not None:result.update(scope='selected_page_internal_links_under_declared_page_map',after_source_page=after_number)
    if compare_view:
        result["scope"]+="_and_explicit_view_parameters"
    if compare_quad_points:
        result["scope"] += "_and_explicit_quad_points"
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',type=Path);p.add_argument('after',type=Path)
    p.add_argument('--source-page',type=int,required=True,help='one-based reference PDF page ordinal')
    p.add_argument('--page-map',type=Path,help='independently approved complete JSON permutation; entry i maps reference page i+1 to received page')
    p.add_argument('--compare-view',action='store_true',help='also compare explicit mode and numeric/null destination parameters')
    p.add_argument('--compare-quad-points',action='store_true',help='also compare stored quadrilateral coordinate groups and absence')
    args=p.parse_args()
    try:
        from pypdf.errors import PdfReadError
    except ImportError:
        p.error('pypdf is required')
    try:
        mapping=None
        if args.page_map is not None:
            with args.page_map.open('rb') as stream:raw=stream.read(16385)
            if len(raw)>16384:raise ValueError('page map exceeds byte budget')
            mapping=verify_map(json.loads(raw.decode('utf-8')))
        result=compare(args.before,args.after,args.source_page,mapping,compare_view=args.compare_view,compare_quad_points=args.compare_quad_points)
    except (OSError,ValueError,TypeError,AttributeError,KeyError,OverflowError,PdfReadError,RecursionError) as e:
        p.error('internal link review unavailable ('+type(e).__name__+')')
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return int(not result['matches'])


if __name__=='__main__':
    raise SystemExit(main())
