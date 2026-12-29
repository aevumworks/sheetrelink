# Verify the actual replacement bytes, including zero-byte payloads

[PyMuPDF #5398](https://github.com/pymupdf/PyMuPDF/issues/5398)
reports an exception updating embedded content. We independently tested
actual PyMuPDF 1.26.6 and 2.3 with fictional PDFs and pypdf 6.21.4 as
an independent decoder. Nonempty bytes, bytearray and BytesIO raise
AttributeError. Empty BytesIO also raises. More importantly, empty bytes
and empty bytearray return with no exception and update the description
but retain the old payload. A metadata-only update is a valid distinct
control. Separate delete/add in a synthetic in-memory copy delivers
the intended nonempty or empty content in these fixtures; it is not
recommended as general repair and may affect other PDF semantics.

The read-only replacement checker takes the exact pinned original PDF,
the candidate PDF, independently pinned replacement bytes (including
an explicitly empty file), target catalog entry and desired description.

```sh
python -m examples.catalog_attachment_replacement_review original.pdf candidate.pdf replacement.bin --source-sha256 SOURCE_HEX --replacement-sha256 PAYLOAD_HEX --name record --description after
```

Both PDF readers must agree on catalog name, decoded bytes, declared
length, Unicode alternative filename and description. The intended
target keeps its original filename/Unicode filename while replacing
only content/description; all other catalog entries must remain exact.
Missing, unexpected, and changed other entries are rejected. Exit 0
agrees with the declared replacement, 1 differs, 2 unavailable.
The tool is limited to trusted small PDFs, does not execute attachments,
modify files, certify removal of old bytes, review page appearance, or
validate arbitrary PDF document semantics. Actual tests include
collateral deletion even when the target is correct, wrong payload,
and the empty-payload case that silently retained old content.
