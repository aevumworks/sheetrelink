# Exact four-corner containment receipt (integer-grid synthetic geometry)

For crop/overlay QA, bounding-corner membership is not sufficient to establish
that a rectangle is inside a rotated convex region. This example complements
the public report [PyMuPDF #5400](https://github.com/pymupdf/PyMuPDF/issues/5400);
it is not an upstream patch, a PDF security test, or a measurement/signoff tool.

Two released PyMuPDF versions, 1.26.6 and 2.3, were run independently on
16 ordinary parallelograms, each with 676 axis-aligned positive-area rectangles.
The exact integer edge-side predicate checks all four rectangle corners and is
cross-checked against a separately derived inverse-affine coordinate criterion.

| Version | Compared | Truly inside | Rect membership disagreement | Equivalent Quad membership disagreement |
|---|---:|---:|---:|---:|
| 1.26.6 | 10,816 | 962 | 282 | 0 |
| 2.3 | 10,816 | 962 | 282 | 0 |

Run `python -m examples.quad_containment_replay` in an environment with the
desired native version installed; the stored JSON captures are in examples/.
Run the dependency-free exact-predicate and fixture checks with
`python -m unittest discover -s tests -p test_quad_containment_replay.py`.
The predicate accepts strictly convex quadrilaterals in perimeter order and
positive-area rectangles, integer coordinates only, closed edges included.
Degenerate and nonconvex shapes are rejected, rather than silently assigned
membership. Floating coordinates, curved boundaries and full PDF page frame
conversion are outside this demonstration. No actual drawing or private file
is required.
