# A page-local PDF dictionary edit must not change another page

[PyMuPDF #5394](https://github.com/pymupdf/PyMuPDF/issues/5394) describes
an indirect dictionary path that returns normally yet stores a
placeholder. We independently replayed actual PyMuPDF 1.26.6 and 2.3
and checked saved bytes using pypdf 6.21.4, not the producer's in-memory
getter. The synthetic two-page PDFs have a flat `/Example` dictionary
on both pages, with `/Choice` and an untouched `/Keep` string.

Three layouts (direct page dictionaries, distinct indirect dictionaries,
shared indirect dictionary), four replacement strings (including
CJK/emoji, parentheses and empty), and three edit strategies = 36
actual saved results per version. Both versions agree:

| Layout | Nested path setter | Edit owning object directly | Page-local copy when shared |
|---|---:|---:|---:|
| Direct | 4/4 | 4/4 | 4/4 |
| Separate indirect | 0/4 | 4/4 | 4/4 |
| Shared indirect | 0/4 | 0/4 | 4/4 |

Nested paths through indirect objects silently replace the value with
`fitz: replace me!` in all eight indirect cases per version.
Direct owner editing is not enough when the same object belongs to
multiple pages: both pages then receive the new value. The page-local
control copies the flat shared object, retargets only the selected page,
and edits the newly owned object. All twelve page-local controls match.

`examples/pdf_page_dictionary_edit.py` checks independently pinned
original bytes, explicit page/dictionary/field and changed text. It
compares the entire selected flat dictionary on every page and direct
versus indirect representation, and the alias groups between the pages
regardless of object numbering. It reports differing page positions
without copying values. The intended shared object is separated only
for the selected page. This is a narrow flat string dictionary contract,
not a full-document or signature-preservation guarantee, not validation
of arbitrary PDF form dictionaries, and not an editor for private PDFs.

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4
python -B examples/pdf_page_dictionary_edit_replay.py
python -B -m unittest tests.test_pdf_page_dictionary_edit
```

Repeat with `pymupdf==2.3` for the separate saved-observation report.

## Use the read-only page-local acceptance CLI

Provide the original PDF, the delivered PDF, and a separately approved
JSON plan (page indices are zero-based):

```json
{"source_sha256":"<original PDF SHA-256>","dictionary":"/Example","field":"/Choice","page_index":1,"new_value":"中<&😀"}
```

Retain the plan's SHA-256 before the edit and invoke the independent
reader (pypdf required, not PyMuPDF):

```sh
python -B examples/pdf_page_dictionary_edit.py approved.pdf delivered.pdf plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

Exit 0 = selected flat dictionary and alias topology present as expected,
1 = differs, 2 = invalid/unavailable. It rejects stale pins, duplicate
plan keys, malformed or unsupported PDFs, and bool masquerading as a
page index. Reports disclose digests, counts and positions, not values.
No files are written. This is not a full-document integrity check or
an authenticated editor provenance record.

`python -B examples/pdf_page_dictionary_cli_replay.py` exercises 19
actual three-page saved variants per PyMuPDF version and 24 subprocess
checks including five invalid-evidence controls. Seven valid outputs
pass, twelve differ, and five are unavailable per version. An especially
useful negative control has **exactly identical flat dictionary strings
on every page** to the correct copy-on-write result, but detaches an
unrelated pair of shared page dictionaries. The text comparison has zero
differences; the alias receipt independently detects pages 0 and 2.
This is a contract for preserving the selected dictionary's sharing
relationships, not a statement that every PDF edit must preserve all
indirect references in a document.
