"""Review explicitly declared TrimBox edges of accepted PDF pairs, read-only."""
import argparse
import json
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

if __package__:
    from .declared_paper_review import compare
    from .pair_receipt import unique_json_object
else:
    from declared_paper_review import compare
    from pair_receipt import unique_json_object

def edges(path):
    from pypdf import PdfReader
    from pypdf.generic import NumberObject, FloatObject, NameObject
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("input exceeds 32 MiB example limit")
    result = []
    with path.open("rb") as stream:
        reader = PdfReader(stream, strict=True)
        if len(reader.pages) > 200:
            raise ValueError("input exceeds 200-page example limit")
        for page in reader.pages:
            try:
                # Do not silently turn an absent optional declaration into a default.
                if NameObject("/TrimBox") not in page:
                    result.append(None)
                    continue
                raw = (page.user_unit, *page.mediabox, *page[NameObject("/TrimBox")])
                if len(raw) != 9 or not all(isinstance(n, (NumberObject, FloatObject, int))
                      and not isinstance(n, bool) for n in raw):
                    raise ValueError("non-numeric box")
                vals = [Decimal(str(n)) for n in raw]
                if not all(v.is_finite() and len(v.as_tuple().digits) <= 20
                           and abs(v.as_tuple().exponent) <= 20 and abs(v) <= 10**12
                           for v in vals):
                    raise ValueError("unsupported box")
                u,mx0,my0,mx1,my1,x0,y0,x1,y1 = vals
                if not (u > 0 and mx0 <= x0 < x1 <= mx1 and my0 <= y0 < y1 <= my1):
                    raise ValueError("unsupported box extent")
                with localcontext() as ctx:
                    ctx.prec = 80
                    # Ordered native-coordinate margins, not display orientation.
                    result.append(tuple(v*u for v in (x0-mx0,y0-my0,mx1-x1,my1-y1)))
            except (InvalidOperation, TypeError, ValueError, KeyError):
                result.append(None)
    return result

def review(report, before, after):
    result = compare(report, before, after)
    for row in result["pairs"]:
        row["before_native_edge_margins_pt"] = row.pop("before_declared_pt")
        row["after_native_edge_margins_pt"] = row.pop("after_declared_pt")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("before", "after", "pairs"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    try:
        if args.pairs.stat().st_size > 1024 * 1024:
            raise ValueError("report exceeds 1 MiB example limit")
        result = review(json.loads(args.pairs.read_text(encoding="utf-8"),
                                    object_pairs_hook=unique_json_object),
                        edges(args.before), edges(args.after))
        print(json.dumps(result, indent=2))
    except (OSError, KeyError, TypeError, ValueError, ImportError) as exc:
        p.error(str(exc))
    return int(bool(result["review_count"]))

if __name__ == "__main__":
    raise SystemExit(main())
