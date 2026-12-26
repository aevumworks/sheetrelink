"""Compare page-local FileAttachment annotation positions and decoded payloads."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

LIMIT = 16 * 1024 * 1024


def inventory(path):
    import pymupdf
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 2 * LIMIT:
        raise ValueError("expected a trusted PDF of at most 32 MiB")
    entries = Counter()
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or doc.page_count > 256:
            raise ValueError("expected accessible bounded PDF")
        total = count = 0
        for i, page in enumerate(doc, 1):
            for annot in page.annots() or ():
                if annot.type[0] != pymupdf.PDF_ANNOT_FILE_ATTACHMENT:
                    continue
                count += 1
                info = annot.file_info
                size = info.get("size")
                filename = info.get("filename")
                rect = tuple(annot.rect)
                if (count > 32 or type(size) is not int or size < 0
                        or total + size > LIMIT or not isinstance(filename, str)
                        or not filename or len(filename) > 1024
                        or len(rect) != 4 or not all(math.isfinite(x) for x in rect)):
                    raise ValueError("attachment declaration unavailable or exceeds budget")
                payload = annot.get_file()
                if len(payload) != size or total + len(payload) > LIMIT:
                    raise ValueError("decoded attachment size mismatch")
                total += len(payload)
                entries[(i, rect, filename, size, hashlib.sha256(payload).hexdigest())] += 1
        return doc.page_count, entries


def records(counts):
    return [{"page": p, "rect": list(r), "filename": n, "size": size,
             "sha256": digest, "count": count}
            for (p, r, n, size, digest), count in sorted(counts.items())]


def compare(before, after):
    pages_a, a = inventory(before)
    pages_b, b = inventory(after)
    return {"scope": "pymupdf_page_file_attachment_annotations",
            "matches": pages_a == pages_b and a == b,
            "before_pages": pages_a, "after_pages": pages_b,
            "before_count": sum(a.values()), "after_count": sum(b.values()),
            "missing": records(a-b), "unexpected": records(b-a)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    a = p.parse_args()
    try:
        import pymupdf
    except ImportError:
        p.error("PyMuPDF unavailable")
    try:
        result = compare(a.before, a.after)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, pymupdf.FileDataError):
        p.error("page attachment review unavailable")
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
