"""Compare declared PDF MediaBox sizes of already accepted pairs, not drawing scale."""
import argparse
import json
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path


def sizes(path):
    from pypdf import PdfReader
    from pypdf.generic import NumberObject, FloatObject
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError('input exceeds 32 MiB example limit')
    result = []
    with path.open('rb') as stream:
        reader = PdfReader(stream, strict=True)
        if len(reader.pages) > 200:
            raise ValueError('input exceeds 200-page example limit')
        for page in reader.pages:
            try:
                raw = (page.user_unit, *page.mediabox)
                if not all(isinstance(n, (NumberObject, FloatObject, int)) and not isinstance(n, bool) for n in raw):
                    raise ValueError('non-numeric geometry')
                unit, x0, y0, x1, y1 = map(lambda n: Decimal(str(n)), raw)
                if not all(v.is_finite() and len(v.as_tuple().digits) <= 20
                           and abs(v.as_tuple().exponent) <= 20 and abs(v) <= 10**12
                           for v in (unit, x0, y0, x1, y1)):
                    raise ValueError('unsupported declared size')
                if unit <= 0 or x1 <= x0 or y1 <= y0:
                    raise ValueError('nonpositive declared size')
                # Sort to ignore orientation; this is the MediaBox, not CropBox.
                with localcontext() as ctx:
                    ctx.prec = 80
                    result.append(tuple(sorted(((x1-x0)*unit, (y1-y0)*unit))))
            except (InvalidOperation, TypeError, ValueError, KeyError):
                result.append(None)
    return result


def compare(report, before, after):
    for side, dimensions in (('before', before), ('after', after)):
        rows = report[side]
        if (len(rows) != len(dimensions) or any(type(r['page']) is not int for r in rows)
                or [r['page'] for r in rows] != list(range(1, len(rows)+1))):
            raise ValueError('report does not match input page indexes')
    result = []
    pairs = {r['page']: r.get('partner') for r in report['before'] if r['state']=='paired'}
    reverse = {r['page']: r.get('partner') for r in report['after'] if r['state']=='paired'}
    if (any(type(j) is not int or not 1 <= j <= len(after) or reverse.get(j) != i
            for i,j in pairs.items())
            or any(type(i) is not int for i in reverse.values())
            or len(pairs) != len(reverse)):
        raise ValueError('nonreciprocal pair')
    for i,j in pairs.items():
        a,b = before[i-1], after[j-1]
        result.append({'before':i,'after':j,
                       'before_declared_pt': None if a is None else [str(v) for v in a],
                       'after_declared_pt': None if b is None else [str(v) for v in b],
                       'status': 'unavailable' if a is None or b is None else ('same' if a == b else 'changed')})
    return {'pairs': result, 'review_count': sum(r['status']!='same' for r in result)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('before','after','pairs'):
        p.add_argument(arg,type=Path)
    args=p.parse_args()
    try:
        if args.pairs.stat().st_size > 1024*1024:
            raise ValueError('report exceeds 1 MiB example limit')
        result=compare(json.loads(args.pairs.read_text(encoding='utf-8')), sizes(args.before), sizes(args.after))
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        p.error(str(exc))
    return int(bool(result['review_count']))


if __name__=='__main__':
    raise SystemExit(main())
