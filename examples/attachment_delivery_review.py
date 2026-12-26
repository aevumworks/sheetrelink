"""Compare explicitly elected catalog and page attachment scopes on fixed PDF bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

from examples import catalog_attachment_review, page_attachment_review

CHECKS = {"catalog": catalog_attachment_review.compare,
          "page": page_attachment_review.compare}
MAX_FILE = 32 * 1024 * 1024


def snapshot(path, dest):
    path = Path(path)
    if not path.is_file():
        raise ValueError("expected regular local PDF")
    with path.open("rb") as f:
        start = os.fstat(f.fileno())
        if not stat.S_ISREG(start.st_mode) or start.st_size > MAX_FILE:
            raise ValueError("PDF exceeds review scope")
        data = f.read(MAX_FILE + 1)
        end = os.fstat(f.fileno())
    if (len(data) != start.st_size or len(data) > MAX_FILE
            or (start.st_size, start.st_mtime_ns, start.st_ctime_ns)
            != (end.st_size, end.st_mtime_ns, end.st_ctime_ns)):
        raise ValueError("unstable PDF snapshot")
    dest.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def compare(before, after, checks):
    import pymupdf
    if not checks or len(checks) != len(set(checks)) or set(checks)-CHECKS.keys():
        raise ValueError("explicit unique attachment scopes required")
    errors = (OSError, ValueError, RuntimeError, KeyError, TypeError,
              pymupdf.FileDataError)
    with TemporaryDirectory(prefix="pdf-attachment-review-") as td:
        root = Path(td); a = root/"before.pdf"; b = root/"after.pdf"
        sha_a,sha_b = snapshot(before,a),snapshot(after,b)
        results = {}
        for name in checks:
            try:
                detail = CHECKS[name](a,b)
            except errors:
                results[name] = {"status":"unavailable"}
            else:
                results[name] = {"status":"match" if detail["matches"] else "different",
                                 "detail":detail}
    statuses = {r["status"] for r in results.values()}
    code = 2 if "unavailable" in statuses else int("different" in statuses)
    return {"scope":"explicit_pdf_attachment_delivery_scopes",
            "matches":None if code==2 else code==0,
            "review":"unavailable" if code==2 else "different" if code else "match",
            "before_sha256":sha_a,"after_sha256":sha_b,
            "checks":results,"not_checked":sorted(CHECKS.keys()-results.keys())},code


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path)
    p.add_argument("--check",action="append",required=True,choices=CHECKS)
    a=p.parse_args()
    try:
        r,code=compare(a.before,a.after,a.check)
    except (ImportError,OSError,ValueError,RuntimeError,KeyError,TypeError):
        p.error("attachment delivery review unavailable")
    print(json.dumps(r,ensure_ascii=True,sort_keys=True))
    return code


if __name__=="__main__":
    raise SystemExit(main())
