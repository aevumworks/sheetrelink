# A correct table geometry can hide reversed text

[PyMuPDF issue #5404](https://github.com/pymupdf/PyMuPDF/issues/5404)
reports reversed Arabic characters in bilingual table extraction.
Two fictional DOCX tables (left-to-right and right-to-left physical
column order) were generated using python-docx 1.2.0 with Noto Sans Arabic
and converted locally using LibreOfficeDev 26.8.0.0.alpha0. The resulting
two small PDF fixtures are included, not dependent on reproducing the
converter's timestamp or local font installation.

Actual PyMuPDF 1.26.6 and 2.3 each processed both pinned PDFs via the
line-based table finder (2.3 explicitly specifies use_layout=False;
no layout model is executed). Each version returns 6 wrong cells
out of 24. The table geometry, leading-zero IDs and amounts appear
correct while three bilingual words per table reverse. For example,
VALUE قيمة becomes VALUE ةميق. Explicit cell-rectangle text extraction
on the same files matches the independent literal synthetic grid
in all 48 tested cells. This is a narrow fixture control, not a
general solution to Arabic shaping, OCR or PDF text ordering.

The read-only table export receipt compares an independently approved
literal Unicode matrix, physical row/column orientation and exact
PDF digest with a captured export. No normalization, reversing or
number conversion occurs. Mismatches are reported by cell coordinate
without disclosing values. It checks a selected grid, not the accuracy
of table discovery, PDF rendering or geometric registration.

```sh
python -S -B -m examples.pdf_table_export_receipt document.pdf approved.json exported.json \
  --require-approved-sha256 <approved-plan-digest>
```

Both JSON documents have {"pdf_sha256":"<digest>","rows":[["ID","Amount"],["0007","12.34"]]}.
Exit 0 exact match, 1 discrepancy, 2 invalid/unavailable evidence.
The native replay retains original synthetic text as independent truth.

```sh
python -S -B -m unittest discover -s tests -p test_pdf_table_export_receipt.py
python -B -m examples.pdf_bilingual_table_replay
```

[1.26.6 observation](bilingual-table/observed-1266.json) ·
[2.3 observation](bilingual-table/observed-23.json) ·
[Fixture generator](bilingual-table/generate.py).
