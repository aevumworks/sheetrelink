# Keep logical page labels when concatenating PDFs

Rendered page identity and correct local link targets do not establish preservation of logical page labels. A PDF viewer may allow users to navigate by these labels independently of the physical page number.

In an original synthetic six-page experiment, two three-page source PDFs declare labels `A-ii`, `A-iii`, `A-iv` and `B-2`, `B-3`, `B-4`. Actual pypdf 6.21.4 and 7.4.2 `append` and `merge` both return six correctly rendered pages but omit the explicit label declaration. A control explicitly restoring both ranges passes. An incorrect starting number changes exactly three pages and fails. A control using per-page literal labels passes the same logical-label contract; it does not require retaining identical number-tree encoding. All eight rendered sequences per version (four per method) agree within each method. The independent pypdf and MuPDF 1.26.6 readers must agree on the selected labels; this is not a claim about every viewer or PDF library.

Use the same [pinned ordered source manifest](PDF-MERGE-NAVIGATION-REVIEW.md#verify-your-own-independently-approved-ordered-inputs) as the existing navigation receipt:

```sh
python -B -m examples.pdf_merge_label_review manifest.json approved-directory merged.pdf --require-manifest-sha256 HEX
python -B -m unittest discover -s tests -p test_pdf_merge_label_review.py -v
```

The label receipt uses independent original source bytes, verifies each source digest, and compares the actual delivered labels by one-based physical page ordinal. Duplicate and blank labels may be intentional; neither is assumed unique. It reports changed ordinals and source IDs, not label strings. Exit 0 checks the explicit labels, 1 means known loss/difference, 2 means unsupported/unavailable (including an undeclared source or reader disagreement). Supports trusted local documents, up to 32 source entries, 512 total pages, and 32 MiB per source or candidate. No PDF is edited, and no external links are opened. The command does not check pixel identity or bookmark/link destinations; run the navigation receipt separately for those properties.
