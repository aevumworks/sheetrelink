"""Compare selected explicit PDF catalog print-preference declarations.

Trusted local files only; does not predict actual printer/reader behavior.
"""
import argparse
import json
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import BooleanObject, DictionaryObject, NameObject, NumberObject, ArrayObject


FIELDS = ("/PrintScaling", "/Duplex", "/PickTrayByPDFSize", "/NumCopies", "/PrintPageRange")


def _value(key, value, pages):
    if key == "/PrintScaling":
        if isinstance(value, NameObject) and value in ("/None", "/AppDefault"):
            return str(value)
    elif key == "/Duplex":
        if isinstance(value, NameObject) and value in (
            "/Simplex", "/DuplexFlipShortEdge", "/DuplexFlipLongEdge"
        ):
            return str(value)
    elif key == "/PickTrayByPDFSize":
        if isinstance(value, BooleanObject):
            return value.value
    elif key == "/NumCopies":
        if isinstance(value, NumberObject) and 1 <= value <= 999:
            return int(value)
    elif key == "/PrintPageRange":
        if isinstance(value, ArrayObject) and 2 <= len(value) <= 128 and len(value) % 2 == 0:
            values = [item.get_object() for item in value]
            if all(isinstance(item, NumberObject) and 0 <= item < pages for item in values) and all(
                values[i] <= values[i + 1] for i in range(0, len(values), 2)
            ):
                return [int(item) for item in values]
    raise ValueError("unsupported explicit declaration: " + key)


def inventory(path, fields):
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("trusted local PDF up to 32 MiB required")
    with path.open("rb") as stream:
        reader = PdfReader(stream, strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 1000:
            raise ValueError("accessible bounded PDF required")
        root = reader.trailer["/Root"]
        if "/ViewerPreferences" not in root:
            return {}
        prefs = root["/ViewerPreferences"]
        if not isinstance(prefs, DictionaryObject):
            raise ValueError("unsupported ViewerPreferences declaration")
        return {key: _value(key, prefs[key], len(reader.pages)) for key in fields if key in prefs}


def compare(before, after, fields):
    if not fields or len(fields) != len(set(fields)) or not set(fields) <= set(FIELDS):
        raise ValueError("select distinct supported declarations")
    a, b = inventory(before, fields), inventory(after, fields)
    rows = []
    for key in fields:
        if key not in a:
            raise ValueError("selected reference declaration absent: " + key)
        status = "missing" if key not in b else "same" if a[key] == b[key] else "changed"
        rows.append({"field": key, "status": status})
    return {"scope": "selected_explicit_catalog_print_declarations",
            "matches": all(row["status"] == "same" for row in rows), "fields": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--field", action="append", choices=FIELDS, required=True)
    args = parser.parse_args()
    try:
        result = compare(args.before, args.after, args.field)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, PdfReadError) as exc:
        parser.error("print-preference receipt unavailable (" + type(exc).__name__ + ")")
    print(json.dumps(result, indent=2))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
