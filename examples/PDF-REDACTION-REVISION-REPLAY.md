# Equal render and current text extraction do not prove old PDF bytes were removed

This replay is a small, invented document-delivery experiment, not a general
redaction validator. It creates one PDF containing a fictional case marker and
a public title. There is no user document or sensitive data.

In PyMuPDF 1.26.6, pypdf 6.21.4 and PDFium 153.0.7999.0, two independent
text extractors and two independent renderers were used. The original was
retained before all edits:

| Candidate | Marker in both current text extracts | Pixels equal to collected rewrite (both renderers) | Exact entire original PDF retained as prefix | Known synthetic marker's hex spelling retained |
|---|---|---|---|---|
| Original | Yes | No | Yes | Yes |
| Black cover rectangle | Yes | No | No | Yes |
| Unapplied redaction annotation | Yes | No | No | Yes |
| Applied redaction + incremental save | No | Yes | Yes | Yes |
| Applied redaction + full save, garbage=0 | No | Yes | No | Yes |
| Applied redaction + full save, garbage=4 | No | Yes | No | No |

The public title survives both text extractors in all six files; the original
is unchanged. In this controlled fixture, absence from current text extraction
and equal current pixels are insufficient: the incremental file still contains
the complete original PDF as a prefix, and the uncollected full rewrite still
contains the known fictional marker spelling despite not preserving that prefix.
The collected rewrite differs at these two byte-history checks.

## Reproduce only the synthetic fixture

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4 pypdfium2==5.13.0
python -B -m examples.pdf_redaction_revision_replay
python -B -m unittest discover -s tests -p test_pdf_redaction_revision_replay.py -v
```

See the [retained observations](pdf-redaction-revision-observed.json).
The module creates and cleans its own temporary directory, does not accept input
filenames, and never extracts historical text or copies a real document.

**Limits:** the byte spelling control is deliberately restricted to this
uncompressed fixture's known ASCII token representation; a negative result
does not establish absence of data in other encodings or copies, images, fonts,
content streams, annotations, attachments, forms, metadata, previous revisions,
or other hidden information. Do not use these checks as release clearance for
a real confidential PDF. Review and sanitize the actual deliverable with
appropriate redaction tooling and independently verify the required scope.
The PyMuPDF [redaction documentation](https://pymupdf.readthedocs.io/en/latest/classes/page/redaction.html)
distinguishes applying text removal and saving with suitable garbage collection.
Adobe's [redaction and sanitization guidance](https://helpx.adobe.com/acrobat/desktop/protect-documents/redact-pdfs/redacting-sanitizing.html)
also treats hidden content separately. This is a bounded scientific comparison,
not a security certification or a claim that a particular save option sanitizes
all PDF data.
