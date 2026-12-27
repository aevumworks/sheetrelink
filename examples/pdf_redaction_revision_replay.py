"""Invented PDF only: rendered redaction and retained original bytes are separate evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

TOKEN = "FICTIONAL-CASE-7831"
PUBLIC = "VISIBLE TITLE"


def replay():
    import pymupdf
    import pypdf
    import pypdfium2 as pdfium

    with tempfile.TemporaryDirectory(prefix="sheetrelink-redaction-") as tmp:
        root = Path(tmp)
        original = root / "original.pdf"
        with pymupdf.open() as document:
            page = document.new_page(width=300, height=140)
            page.insert_text((25, 25), PUBLIC, fontsize=12)
            page.insert_text((25, 80), TOKEN, fontsize=14)
            box = page.search_for(TOKEN)[0] + (-3, -3, 3, 3)
            document.save(original, deflate=False)
        source = original.read_bytes()
        cases = ("cover", "unapplied", "incremental", "rewrite_without_garbage", "rewrite_with_garbage")
        for name in cases:
            path = root / (name + ".pdf")
            if name == "incremental":
                shutil.copyfile(original, path)
                with pymupdf.open(path) as document:
                    page = document[0]
                    page.add_redact_annot(box, fill=(0, 0, 0), cross_out=False)
                    page.apply_redactions()
                    document.saveIncr()
            else:
                with pymupdf.open(original) as document:
                    page = document[0]
                    if name == "cover":
                        page.draw_rect(box, color=None, fill=(0, 0, 0), overlay=True)
                    else:
                        page.add_redact_annot(box, fill=(0, 0, 0), cross_out=False)
                        if name != "unapplied":
                            page.apply_redactions()
                    document.save(path, garbage=0 if name == "rewrite_without_garbage" else 4,
                                  deflate=False)
        # Only the fixed, invented marker's known spelling in this generator's
        # uncompressed PDF streams is checked. This is NOT a general leak scan.
        known_hex = TOKEN.encode("ascii").hex().encode("ascii")
        assert known_hex in source
        rows = {}
        pixels = {}
        for name in ("original", *cases):
            path = root / (name + ".pdf")
            raw = path.read_bytes()
            with pymupdf.open(path) as document:
                text_mupdf = document[0].get_text()
                pixmap = document[0].get_pixmap(alpha=False)
                pixels_mupdf = hashlib.sha256(pixmap.samples).hexdigest()
            text_pypdf = pypdf.PdfReader(path).pages[0].extract_text()
            pdf = pdfium.PdfDocument(path)
            page = pdf[0]
            bitmap = page.render(scale=1)
            try:
                pixels_pdfium = hashlib.sha256(bitmap.to_pil().tobytes()).hexdigest()
            finally:
                bitmap.close()
                page.close()
                pdf.close()
            rows[name] = {
                "marker_in_current_pymupdf_text": TOKEN in text_mupdf,
                "marker_in_current_pypdf_text": TOKEN in text_pypdf,
                "public_title_retained_by_both_extractors": PUBLIC in text_mupdf and PUBLIC in text_pypdf,
                "contains_exact_original_pdf_prefix": raw.startswith(source),
                "contains_known_fixture_hex_spelling": known_hex in raw,
            }
            pixels[name] = (pixels_mupdf, pixels_pdfium)
        for name in rows:
            rows[name]["same_render_as_collected_rewrite"] = [
                value == expected for value, expected in zip(pixels[name], pixels["rewrite_with_garbage"])
            ]
        assert original.read_bytes() == source
        return {"pymupdf": pymupdf.VersionBind, "pypdf": pypdf.__version__,
                "pdfium": str(pdfium.PDFIUM_INFO), "source_unchanged": True, "cases": rows}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
