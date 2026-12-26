"""Compare ordered PDF bookmark titles, hierarchy levels, and local target pages."""
import argparse
import json
from pathlib import Path
import sys


def inventory(path):
    import pymupdf
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("expected trusted local PDF no larger than 32 MiB")
    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= 1000:
            raise ValueError("accessible bounded PDF required")
        outline = doc.get_toc(simple=False)
        if len(outline) > 10000:
            raise ValueError("outline entry budget exceeded")
        result = []
        previous = 0
        for row in outline:
            if len(row) != 4:
                raise ValueError("unsupported outline entry")
            level, title, page, destination = row
            if (type(level) is not int or not 1 <= level <= previous + 1
                    or not isinstance(title, str) or not isinstance(destination, dict)
                    or destination.get("kind") != pymupdf.LINK_GOTO
                    or type(page) is not int or not 1 <= page <= len(doc)
                    or destination.get("page") != page - 1):
                raise ValueError("unsupported or unresolved local bookmark")
            previous = level
            result.append({"level": level, "title": title, "page": page})
        return result, len(doc)


def compare(before, after, page_map=None):
    left, n = inventory(before)
    right, m = inventory(after)
    if not left or n != m:
        raise ValueError("nonempty approved outline and equal page counts required")
    if page_map is not None:
        if (not isinstance(page_map, list) or len(page_map) != n
                or any(type(p) is not int for p in page_map)
                or set(page_map) != set(range(1, n + 1))):
            raise ValueError("page map must be a complete one-based bijection")
    else:
        page_map = list(range(1, n + 1))
    rows = []
    for index in range(max(len(left), len(right))):
        a = left[index] if index < len(left) else None
        b = right[index] if index < len(right) else None
        expected = dict(a, page=page_map[a["page"]-1]) if a else None
        status = ("missing" if b is None else "extra" if a is None
                  else "matched" if expected == b else "changed")
        rows.append({"outline_ordinal": index + 1, "before": a,
                     "expected_after": expected, "after": b, "status": status})
    return {"scope": "ordered_local_bookmark_titles_levels_and_target_pages",
            "matches": all(row["status"] == "matched" for row in rows),
            "entries": rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--page-map", type=Path, help="independently approved JSON array, source ordinal to target ordinal")
    args = p.parse_args(argv)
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
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(f"review unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
