"""Read-only review leads for simple PDF text highlights and a receipted match.

No annotations are copied. A matching quote is not proof of semantic identity.
"""
import argparse
from collections import Counter
from contextlib import closing
import json
import math
from pathlib import Path
import sys

import pypdfium2 as pdfium
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pair_receipt import verify


def rect_for_highlight(page, annotation):
    if annotation.get("/Subtype") != "/Highlight":
        return None
    media = tuple(map(float, page.mediabox))
    crop = tuple(map(float, page.cropbox))
    if page.rotation % 360 or media != crop or media[:2] != (0, 0):
        return None
    if float(page.get("/UserUnit", 1)) != 1:
        return None
    raw = annotation["/QuadPoints"].get_object() if "/QuadPoints" in annotation else []
    if len(raw) != 8:
        return None
    points = [(float(raw[i]), float(raw[i + 1])) for i in range(0, 8, 2)]
    if not all(math.isfinite(x) and math.isfinite(y) for x, y in points):
        return None
    xs, ys = sorted(set(x for x, _ in points)), sorted(set(y for _, y in points))
    if len(xs) != 2 or len(ys) != 2 or len(set(points)) != 4:
        return None
    rect = (xs[0], ys[0], xs[1], ys[1])
    if not (0 <= rect[0] < rect[2] <= media[2] and 0 <= rect[1] < rect[3] <= media[3]):
        return None
    return rect


def hits(textpage, quote):
    matches = []
    with closing(textpage.search(quote, match_case=True, match_whole_word=True)) as search:
        while (hit := search.get_next()) is not None:
            # PDFium may normalize whitespace internally; require exact readback.
            if textpage.get_text_range(*hit, errors="strict") != quote:
                return None
            matches.append(hit)
            if len(matches) > 1:
                break
    return matches


def paired_page(before_row, after_rows):
    if before_row.get("state") != "paired":
        return None
    partner = before_row.get("partner")
    if type(partner) is not int or not 1 <= partner <= len(after_rows):
        raise ValueError("Invalid paired-page index")
    other = after_rows[partner - 1]
    if other.get("state") != "paired" or other.get("partner") != before_row["page"]:
        raise ValueError("Nonreciprocal paired-page record")
    return partner


def review(before, after, folder):
    if verify(before, after, folder):
        raise ValueError("Inputs or match reports differ from the saved receipt")
    data = json.loads((folder / "pairs.json").read_text(encoding="utf-8"))
    reader = PdfReader(before)
    rows = []
    with pdfium.PdfDocument(before) as old, pdfium.PdfDocument(after) as new:
        if len(reader.pages) != len(old):
            raise ValueError("PDF readers disagree on old page count")
        for records, size in ((data["before"], len(old)), (data["after"], len(new))):
            if len(records) != size or [r.get("page") for r in records] != list(range(1, size + 1)):
                raise ValueError("Match report page inventory differs from PDFs")
        for i, page in enumerate(reader.pages):
            before_row = data["before"][i]
            partner = paired_page(before_row, data["after"])
            for j, ref in enumerate(page["/Annots"] if "/Annots" in page else [], 1):
                annot = ref.get_object()
                if annot.get("/Subtype") == "/Widget":
                    continue
                row = {"old_page": i + 1, "annotation_index": j, "candidate_page": None}
                rows.append(row)
                rect = rect_for_highlight(page, annot)
                if rect is None:
                    row["status"] = "unsupported_annotation"
                    continue
                if partner is None:
                    row["status"] = "page_not_paired"
                    continue
                with closing(old[i]) as op, closing(op.get_textpage()) as ot:
                    quote = ot.get_text_bounded(*rect, errors="strict")
                    # Deliberately narrow, no OCR or multi-line reconstruction.
                    if not (quote and quote.isascii() and quote.isprintable()
                            and quote == quote.strip() and len(quote) <= 512):
                        row["status"] = "unsupported_quote"
                        continue
                    source_hits = hits(ot, quote)
                    if source_hits is None or len(source_hits) != 1:
                        row["status"] = "ambiguous_source_quote"
                        continue
                with closing(new[partner - 1]) as np, closing(np.get_textpage()) as nt:
                    target_hits = hits(nt, quote)
                    candidate_rects = None
                    if target_hits is not None and len(target_hits) == 1:
                        count = nt.count_rects(*target_hits[0])
                        if 0 < count <= 32:
                            rects = [nt.get_rect(k) for k in range(count)]
                            if all(all(math.isfinite(v) for v in box)
                                   and box[0] < box[2] and box[1] < box[3] for box in rects):
                                candidate_rects = rects
                if target_hits is None:
                    row["status"] = "unsupported_target_quote"
                elif not target_hits:
                    row["status"] = "missing_quote"
                elif len(target_hits) > 1:
                    row["status"] = "ambiguous_quote"
                elif candidate_rects is None:
                    row["status"] = "unsupported_target_geometry"
                else:
                    row.update(status="review_candidate", candidate_page=partner,
                               candidate_rects_pdfium=candidate_rects,
                               candidate_text_index=target_hits[0][0],
                               candidate_text_length=target_hits[0][1])
    if verify(before, after, folder):
        raise ValueError("Inputs or match reports changed during review")
    return {"schema": 1, "status_counts": dict(Counter(r["status"] for r in rows)), "annotations": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("receipted_match", type=Path)
    args = p.parse_args()
    try:
        result = review(args.before, args.after, args.receipted_match)
    except (OSError, ValueError, TypeError, KeyError, PdfReadError, pdfium.PdfiumError) as exc:
        p.exit(2, f"Review could not be completed: {type(exc).__name__}\n")
    print(json.dumps(result, indent=2))
    # Candidates still require human review, as do all unresolved annotations.
    return int(bool(result["annotations"]))


if __name__ == "__main__":
    raise SystemExit(main())
