"""Inspect direct PDF page Tf selections against effective page Font resources."""
import argparse
import hashlib
import io
import json
from pathlib import Path

MAX_BYTES = 64 * 1024 * 1024
MAX_OPERATORS = 1000000


def audit(pdf_bytes):
    from pypdf import PdfReader
    from pypdf.generic import DictionaryObject, NameObject
    if not 0 < len(pdf_bytes) <= MAX_BYTES:
        raise ValueError("file budget")
    reader = PdfReader(io.BytesIO(pdf_bytes), strict=True)
    if reader.is_encrypted or not 0 < len(reader.pages) <= 2000:
        raise ValueError("unsupported encrypted or oversized page tree")
    total = missing = ops = 0
    first = None
    for page_no, page in enumerate(reader.pages, 1):
        resources = page.get("/Resources")
        fonts = None
        if resources is not None:
            resources = resources.get_object()
            if not isinstance(resources, DictionaryObject):
                raise ValueError("invalid Resources dictionary")
            fonts = resources.get("/Font")
            if fonts is not None:
                fonts = fonts.get_object()
                if not isinstance(fonts, DictionaryObject):
                    raise ValueError("invalid Font dictionary")
        content = page.get_contents()
        if content is None:
            continue
        for ordinal, (args, operator) in enumerate(content.operations, 1):
            ops += 1
            if ops > MAX_OPERATORS:
                raise ValueError("operator budget")
            if operator != b"Tf":
                continue
            if len(args) != 2 or not isinstance(args[0], NameObject):
                raise ValueError("invalid Tf")
            total += 1
            font = fonts.get(args[0]) if fonts is not None else None
            if font is None or not isinstance(font.get_object(), DictionaryObject):
                missing += 1
                if first is None:
                    first = {"page": page_no, "operator": ordinal}
    return {"pages": len(reader.pages), "page_font_selections": total,
            "missing_or_nondictionary": missing, "first_missing": first,
            "accepted": missing == 0, "form_streams_checked": False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    a=p.parse_args()
    try:
        from pypdf.errors import PyPdfError
    except ImportError:
        p.exit(2,"pypdf required\n")
    try:
        with a.pdf.open("rb") as f:
            b=f.read(MAX_BYTES+1)
        r=audit(b)
        print(json.dumps(dict(r,sha256=hashlib.sha256(b).hexdigest()),sort_keys=True))
        return 0 if r["accepted"] else 1
    except (ImportError, ValueError, OSError, KeyError, RuntimeError, TypeError, IndexError, PyPdfError):
        p.exit(2,"unsupported or unreadable PDF; no acceptance finding\n")


if __name__ == "__main__":
    raise SystemExit(main())
