"""Real PDF annotation render controls; no customer documents."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
try:
    from pypdf import PdfReader, PdfWriter
    from pypdf.annotations import Rectangle
except ImportError as exc:
    raise unittest.SkipTest("Optional pypdf annotation fixture dependency is not installed") from exc

from sheetrelink.demo import write_set
from sheetrelink.documents import read_pdf


class AnnotationRenderOptionTest(unittest.TestCase):
    def test_annotation_only_uniqueness_is_not_drawing_uniqueness(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base, old, new = (root / x for x in ("base.pdf", "before.pdf", "after.pdf"))
            write_set(base, [1, 1])
            boxes = [(20, 40, 290, 335), (310, 40, 580, 335)]
            for path, sequence in [(old, boxes), (new, boxes[::-1])]:
                writer = PdfWriter(clone_from=base)
                for i, rect in enumerate(sequence):
                    writer.add_annotation(i, Rectangle(rect=rect, interior_color="ff0000"))
                writer.write(path)
            original_bytes = [p.read_bytes() for p in (old, new)]
            base_maps, base_views = read_pdf(base)
            maps, views = read_pdf(old, draw_annots=False)
            for i in range(2):
                np.testing.assert_array_equal(maps[i], base_maps[i])
                np.testing.assert_array_equal(np.asarray(views[i]), np.asarray(base_views[i]))
            default_maps, _ = read_pdf(old)
            self.assertFalse(np.array_equal(default_maps[0], default_maps[1]))

            def run(out, *flags):
                subprocess.run([sys.executable, "-m", "sheetrelink", "match", str(old),
                                str(new), "--out", str(out), "--min-gap", ".06", *flags], check=True,
                               capture_output=True)
                return json.loads((out / "pairs.json").read_text())
            full = run(root / "default")
            self.assertEqual([(r["state"], r.get("partner")) for r in full["before"]],
                             [("paired", 2), ("paired", 1)])
            clean = run(root / "clean", "--ignore-pdf-annotations")
            self.assertEqual(clean["render_options"], {"draw_annots": False})
            self.assertEqual([r["state"] for r in clean["before"]], ["review", "review"])
            self.assertNotIn("render_options", full)
            self.assertIn("PDF annotations excluded", PdfReader(root / "clean/review.pdf").pages[0].extract_text())
            self.assertEqual(original_bytes, [p.read_bytes() for p in (old, new)])
