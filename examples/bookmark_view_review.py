"""Compare explicit local PDF bookmark view operands, after cross-checking targets."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

MAX_PDF = 32 * 1024 * 1024
ARITY = {"/XYZ": 3, "/Fit": 0, "/FitH": 1, "/FitV": 1,
         "/FitR": 4, "/FitB": 0, "/FitBH": 1, "/FitBV": 1}


def operand(value, *, nullable):
    from pypdf.generic import FloatObject, NullObject, NumberObject
    if isinstance(value, NullObject) and nullable:
        return None
    if not isinstance(value, (NumberObject, FloatObject)):
        raise ValueError("unsupported destination operand")
    number = Decimal(str(value))
    if not number.is_finite() or abs(number) > 10**9:
        raise ValueError("destination operand outside supported range")
    text = format(number, "f")
    if len(text) > 128:
        raise ValueError("destination operand precision budget exceeded")
    return "0" if number == 0 else text.rstrip("0").rstrip(".") if "." in text else text


def inventory(path):
    import pymupdf
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject, TextStringObject

    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_PDF:
        raise ValueError("expected local PDF no larger than 32 MiB")
    with path.open("rb") as stream:
        reader = PdfReader(stream, strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 1000:
            raise ValueError("accessible bounded PDF required")
        def key(ref):
            if not isinstance(ref, IndirectObject):
                raise ValueError("expected indirect PDF reference")
            return ref.idnum, ref.generation

        pages = {key(page.indirect_reference): i + 1 for i, page in enumerate(reader.pages)}
        if len(pages) != len(reader.pages):
            raise ValueError("ambiguous page references")
        root = reader.trailer["/Root"]
        outline = root.get("/Outlines")
        if outline is None:
            rows = []
        else:
            outline = outline.get_object()
            if not isinstance(outline, DictionaryObject):
                raise ValueError("unsupported outline root")
            pending = [(outline.get("/First"), 1)]
            seen, rows = set(), []
            while pending:
                ref, level = pending.pop()
                if ref is None:
                    continue
                identity = key(ref)
                if identity in seen or len(seen) >= 10000 or level > 128:
                    raise ValueError("cyclic or oversized outline")
                seen.add(identity)
                entry = ref.get_object()
                if not isinstance(entry, DictionaryObject) or not isinstance(entry.get("/Title"), TextStringObject):
                    raise ValueError("unsupported outline entry")
                if ("/A" in entry) == ("/Dest" in entry):
                    raise ValueError("exactly one explicit destination required")
                if "/A" in entry:
                    action = entry["/A"]
                    if (not isinstance(action, DictionaryObject) or action.get("/S") != "/GoTo"
                            or "/Next" in action or "/D" not in action):
                        raise ValueError("unsupported bookmark action")
                    dest = action["/D"]
                else:
                    dest = entry["/Dest"]
                if not isinstance(dest, ArrayObject) or len(dest) < 2 or not isinstance(dest[1], NameObject):
                    raise ValueError("explicit array destination required")
                page = pages.get(key(dest[0]))
                fit = str(dest[1])
                if page is None or fit not in ARITY or len(dest) != ARITY[fit] + 2:
                    raise ValueError("unresolved or unsupported destination")
                rows.append({"level": level, "title": str(entry["/Title"]), "page": page,
                             "view": fit, "operands": [operand(v, nullable=fit != "/FitR") for v in dest[2:]]})
                pending.append((entry.get("/Next"), level))
                pending.append((entry.get("/First"), level + 1))
        page_count = len(reader.pages)

    # Only cross-check the identity and page, not viewer coordinate transforms.
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or len(doc) != page_count:
            raise ValueError("reader page counts differ")
        native = doc.get_toc(simple=False)
        if len(native) != len(rows):
            raise ValueError("reader outline counts differ")
        for parsed, row in zip(rows, native):
            if len(row) != 4 or row[:3] != [parsed["level"], parsed["title"], parsed["page"]]:
                raise ValueError("reader outline targets differ")
            info = row[3]
            if not isinstance(info, dict):
                raise ValueError("unsupported reader destination")
            if info.get("kind") == pymupdf.LINK_GOTO:
                if info.get("page") != parsed["page"] - 1:
                    raise ValueError("reader destination mismatch")
            elif info.get("kind") == pymupdf.LINK_NAMED:
                # PyMuPDF can represent explicit local arrays as a named
                # view. The raw array above binds an actual page ref.
                if info.get("page") != str(parsed["page"]):
                    raise ValueError("unsupported reader view")
            else:
                raise ValueError("unsupported reader action")
    return rows, page_count


def compare(before, after, page_map=None):
    left, n = inventory(before)
    right, m = inventory(after)
    if not left or n != m:
        raise ValueError("nonempty approved outline and equal page counts required")
    if page_map is None:
        page_map = list(range(1, n + 1))
    if (not isinstance(page_map, list) or len(page_map) != n
            or any(type(p) is not int for p in page_map)
            or set(page_map) != set(range(1, n + 1))):
        raise ValueError("page map must be a complete one-based bijection")
    rows = []
    for index in range(max(len(left), len(right))):
        a = left[index] if index < len(left) else None
        b = right[index] if index < len(right) else None
        expected = dict(a, page=page_map[a["page"] - 1]) if a else None
        status = "missing" if b is None else "extra" if a is None else "matched" if expected == b else "changed"
        rows.append({"outline_ordinal": index + 1, "before": a, "expected_after": expected,
                     "after": b, "status": status})
    return {"scope": "ordered_explicit_local_bookmark_view_operands",
            "matches": all(row["status"] == "matched" for row in rows), "entries": rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--page-map", type=Path)
    args = p.parse_args(argv)
    try:
        from pypdf.errors import PyPdfError
    except ImportError as exc:
        print(f"view review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    try:
        mapping = None
        if args.page_map is not None:
            with args.page_map.open("rb") as stream:
                raw = stream.read(16385)
            if len(raw) > 16384:
                raise ValueError("page map too large")
            mapping = json.loads(raw)
            if mapping is None:
                raise ValueError("explicit page map cannot be null")
        report = compare(args.before, args.after, mapping)
    except (ImportError, OSError, ValueError, RuntimeError, InvalidOperation, RecursionError, KeyError, PyPdfError) as exc:
        print(f"view review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
