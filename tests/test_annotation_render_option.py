"""Real PDF annotation render controls; no customer documents."""
import json
import importlib.util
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


    @unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PyMuPDF bake replay")
    def test_baked_annotations_are_ordinary_painted_content(self):
        import fitz
        if getattr(fitz, "VersionBind", None) != "1.26.6":
            self.skipTest("optional replay pinned to PyMuPDF 1.26.6")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            base=root/"base.pdf"
            write_set(base,[1,1])
            boxes=[(20,40,290,335),(310,40,580,335)]
            for side,sequence in (("old",boxes),("new",boxes[::-1])):
                live,baked=root/f"{side}.pdf",root/f"{side}-baked.pdf"
                with fitz.open(base) as doc:
                    for i,rect in enumerate(sequence):
                        annot=doc[i].add_rect_annot(fitz.Rect(rect))
                        annot.set_colors(stroke=(1,0,0),fill=(1,0,0))
                        annot.update()
                    doc.save(live)
                with fitz.open(live) as doc:
                    doc.bake(annots=True,widgets=False)
                    doc.save(baked)
                self.assertEqual([len(p.get("/Annots",[])) for p in PdfReader(live).pages],[1,1])
                self.assertEqual([len(p.get("/Annots",[])) for p in PdfReader(baked).pages],[0,0])
                base_maps,base_views=read_pdf(base,draw_annots=False)
                live_clean,live_clean_views=read_pdf(live,draw_annots=False)
                live_full,live_full_views=read_pdf(live,draw_annots=True)
                baked_clean,baked_clean_views=read_pdf(baked,draw_annots=False)
                baked_full,baked_full_views=read_pdf(baked,draw_annots=True)
                for i in range(2):
                    np.testing.assert_array_equal(live_clean[i],base_maps[i])
                    np.testing.assert_array_equal(live_clean_views[i],base_views[i])
                    np.testing.assert_array_equal(baked_clean[i],baked_full[i])
                    np.testing.assert_array_equal(baked_clean_views[i],baked_full_views[i])
                    self.assertFalse(np.array_equal(baked_clean[i],base_maps[i]))
                    # Equality is specific to this pinned bake/render control.
                    np.testing.assert_array_equal(baked_clean_views[i],live_full_views[i])
            paths=[root/f"{side}{suffix}.pdf" for side in ("old","new") for suffix in ("","-baked")]
            before=[p.read_bytes() for p in paths]
            def run(suffix):
                out=root/("report"+suffix)
                subprocess.run([sys.executable,"-m","sheetrelink","match",
                                str(root/f"old{suffix}.pdf"),str(root/f"new{suffix}.pdf"),
                                "--out",str(out),"--min-gap",".06","--ignore-pdf-annotations"],
                               check=True,capture_output=True)
                return json.loads((out/"pairs.json").read_text())["before"]
            self.assertEqual([r["state"] for r in run("")],["review","review"])
            self.assertEqual([(r["state"],r.get("partner")) for r in run("-baked")],
                             [("paired",2),("paired",1)])
            self.assertEqual(before,[p.read_bytes() for p in paths])
