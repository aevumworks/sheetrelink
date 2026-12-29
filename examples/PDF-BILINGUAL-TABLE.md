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

## Produce a verified literal grid instead of relying on table order

For an explicitly approved ordinary unrotated page, the companion
extractor takes the pinned PDF, an independent physical grid of
nonoverlapping top-left-coordinate rectangles, the literal expected
Unicode cells and a stated edge-trimming policy. It never automatically
discovers or reverses a table. It reads each approved rectangle and
withholds a candidate if any cell disagrees with the approved values.

```sh
python -B -m examples.pdf_cell_grid_export extract document.pdf grid.json new.csv \
  --format csv --require-plan-sha256 <approved-grid-plan-digest>
python -S -B -m examples.pdf_cell_grid_export verify document.pdf grid.json new.csv \
  --format csv --require-plan-sha256 <approved-grid-plan-digest>
```

The format can be JSON or CSV. The receiver checks the literal parsed
grid, not the way a spreadsheet may infer numbers, dates or formulas;
CSV alone has no embedded source identity. JSON carries the PDF digest.
The plan is explicit about trimming either no whitespace or ASCII
spaces/tabs/CR/LF at cell edges. No Unicode normalization, reversal,
or numeric conversion is done. Use a new candidate pathname; existing
files are refused. A failed disk write may leave an incomplete new file.
No publication, measurement certification, geometry inference, or
general OCR/Arabic correctness is claimed.

The [LTR grid](bilingual-table/ltr-grid.json) and [RTL grid](bilingual-table/rtl-grid.json)
are explicit rectangle plans for the included fictional source PDFs.
The independent literal expected cells come from the generated document
design, not the extractor. Both versions produce exact approved CSV
and JSON (four cases per version); wrong Arabic text and overwriting
existing outputs are refused. The original PDFs and plans are unchanged.

[1.26.6 output receipts](bilingual-table/export-1266.json) ·
[2.3 output receipts](bilingual-table/export-23.json).

## Independently check both reader outputs

For a higher-confidence **read-only** check, supply the same independently approved
grid and literal source values. PDFium 5.13.0 reads the same physical rectangles by
converting the top-origin grid to a bottom-origin page. It is not a vote on which
string is correct: even matching engines can agree on an incorrect value.

```sh
python -m pip install pypdfium2==5.13.0
plan=examples/bilingual-table/ltr-grid.json
python -m examples.pdf_cell_reader_agreement examples/bilingual-table/ltr.pdf "$plan" \
  --require-plan-sha256 919853b91f5f3a679b104f18a6c08ac3dab18826d14365cac57294e6ebd1524f
```

Both engines match all 24 approved cells across the two fictional PDFs, with each
of PyMuPDF 1.26.6 and 2.3. A separately changed literal plan is rejected even
though both readers agree with each other; a stale plan digest is also rejected.
The report identifies disagreement by cell coordinates, without printing text.
Exit 0 means both readers matched the supplied grid; 1 means mismatch; 2 means
evidence unavailable. This is scoped to explicit unrotated full-page rectangles,
not automatic table discovery, arbitrary RTL normalization, OCR, or proof of
the correctness of the external approved plan. No files are created or changed.

Replay: `python -m examples.pdf_cell_reader_agreement_replay`.
