"""Compare document-level embedded file names and payloads in trusted small PDFs."""
import argparse
import hashlib
import json
from pathlib import Path

LIMIT = 16 * 1024 * 1024


def inventory(path):
    import pymupdf
    if not path.is_file() or path.stat().st_size > 2 * LIMIT:
        raise ValueError("expected a trusted local PDF of at most 32 MiB")
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("expected an accessible PDF not requiring a password")
        names = doc.embfile_names()
        if doc.embfile_count() != len(names) or len(names) > 32 or len(set(names)) != len(names):
            raise ValueError("ambiguous or excessive embedded file inventory")
        result = {}
        total = 0
        for i, name in enumerate(names):
            info = doc.embfile_info(i)
            if info.get("name") != name or not isinstance(info.get("size"), int) or info["size"] < 0:
                raise ValueError("embedded file identity or declared size unavailable")
            if total + info["size"] > LIMIT:
                raise ValueError("declared embedded payload budget exceeded")
            payload = doc.embfile_get(i)
            if len(payload) != info["size"] or total + len(payload) > LIMIT:
                raise ValueError("embedded file byte size mismatch or budget exceeded")
            total += len(payload)
            result[name] = {
                "filename": info.get("filename"),
                "ufilename": info.get("ufilename"),
                "size": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        return result


def compare(before, after):
    left, right = inventory(before), inventory(after)
    rows = [{"entry": name, "before": left.get(name), "after": right.get(name),
             "status": ("unchanged" if left[name] == right[name] else "changed")
             if name in left and name in right else "missing" if name in left else "added"}
            for name in sorted(left.keys() | right.keys())]
    return {"scope": "pymupdf_document_embedded_files", "matches": all(r["status"] == "unchanged" for r in rows),
            "entries": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    args = p.parse_args()
    try:
        import pymupdf
    except ImportError as exc:
        p.error(str(exc))
    try:
        result = compare(args.before, args.after)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, pymupdf.FileDataError) as exc:
        p.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
