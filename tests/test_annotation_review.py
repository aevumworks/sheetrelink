from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pypdfium2 as pdfium
try:
    from pypdf import PdfReader, PdfWriter, PageObject
    from pypdf.annotations import Highlight, Text
    from pypdf.generic import ArrayObject, FloatObject, NameObject, NumberObject
except ImportError as exc:
    raise unittest.SkipTest("Optional pypdf annotation review dependency is not installed") from exc
from reportlab.pdfgen.canvas import Canvas
from sheetrelink.demo import example

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from annotation_review import rect_for_highlight, paired_page

def add_text(source, dest, labels):
    writer = PdfWriter(clone_from=source)
    for i, lines in labels.items():
        page = writer.pages[i]
        overlay = BytesIO()
        c = Canvas(overlay, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
        for j, label in enumerate(lines):
            c.setFont("Helvetica", 7)
            c.drawString(30, float(page.mediabox.height) - 13 - 10*j, label)
        c.save()
        page.merge_page(PdfReader(overlay).pages[0])
    writer.write(dest)

def add_notes(source, dest, labels):
    writer = PdfWriter(clone_from=source)
    with pdfium.PdfDocument(source) as doc:
        for i, lines in labels.items():
            with closing(doc[i]) as page, closing(page.get_textpage()) as tp:
                for label in lines:
                    with closing(tp.search(label, match_case=True)) as search:
                        index, count = search.get_next()
                        assert search.get_next() is None
                    boxes = [tp.get_charbox(k, loose=True) for k in range(index, index+count)]
                    l,b,r,t = min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)
                    q = ArrayObject([FloatObject(v) for v in (l,t,r,t,l,b,r,b)])
                    writer.add_annotation(i, Highlight(rect=(l,b,r,t),quad_points=q))
    writer.add_annotation(0, Text(rect=(30,30,50,50), text="private note"))
    writer.write(dest)

class AnnotationReviewTest(unittest.TestCase):
    def test_geometry_abstention(self):
        page=PageObject.create_blank_page(width=600,height=360)
        valid=Highlight(rect=(10,20,30,40),quad_points=ArrayObject(
            [FloatObject(n) for n in (10,40,30,40,10,20,30,20)]))
        self.assertEqual(rect_for_highlight(page,valid),(10,20,30,40))
        page.rotate(90)
        self.assertEqual(rect_for_highlight(page,valid),(10,20,30,40))
        page.rotate(270)
        page[NameObject("/Rotate")]=NumberObject(45)
        self.assertIsNone(rect_for_highlight(page,valid))
        page[NameObject("/Rotate")]=NumberObject(0)
        page.cropbox.lower_left=(1,1)
        self.assertIsNone(rect_for_highlight(page,valid))
        page.cropbox.lower_left=(0,0)
        multi=Highlight(rect=(10,20,30,40),quad_points=ArrayObject(
            [FloatObject(n) for n in (10,40,30,40,10,20,30,20)*2]))
        self.assertIsNone(rect_for_highlight(page,multi))

    def test_actual_pdfium_quarter_turn_source_coordinates(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/"source.pdf"
            canvas=Canvas(str(source),pagesize=(300,200))
            canvas.drawString(30,150,"TARGET")
            canvas.drawString(150,50,"OTHER")
            canvas.save()
            with pdfium.PdfDocument(source) as doc, closing(doc[0]) as page, closing(page.get_textpage()) as text:
                with closing(text.search("TARGET")) as search:
                    index,count=search.get_next()
                boxes=[text.get_charbox(k,loose=True) for k in range(index,index+count)]
                l,b,r,t=min(x[0] for x in boxes),min(x[1] for x in boxes),max(x[2] for x in boxes),max(x[3] for x in boxes)
            for rotation in (0,90,180,270):
                with self.subTest(rotation=rotation):
                    writer=PdfWriter(clone_from=source)
                    writer.pages[0].rotate(rotation)
                    q=ArrayObject([FloatObject(v) for v in (l,t,r,t,l,b,r,b)])
                    writer.add_annotation(0,Highlight(rect=(l,b,r,t),quad_points=q))
                    path=root/f"{rotation}.pdf"
                    writer.write(path)
                    reader=PdfReader(path)
                    page=reader.pages[0]
                    rect=rect_for_highlight(page,page["/Annots"][0].get_object())
                    self.assertIsNotNone(rect)
                    with pdfium.PdfDocument(path) as doc, closing(doc[0]) as pdf_page, closing(pdf_page.get_textpage()) as text:
                        self.assertEqual(pdf_page.get_size(),(200,300) if rotation%180 else (300,200))
                        self.assertEqual(text.get_text_bounded(*rect,errors="strict"),"TARGET")

    def test_reciprocal_guard(self):
        with self.assertRaises(ValueError):
            paired_page({"page":1,"state":"paired","partner":1},
                        [{"page":1,"state":"paired","partner":2}])
        self.assertIsNone(paired_page({"state":"review"},[]))


    def test_real_pdf_pipeline(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            raw_old, raw_new = example(d)
            old_labels={0:["Shared label","Deleted note"],1:["Repeat marker"],
                        2:["Rotated sheet marker"],3:["Removed sheet marker"],4:["Duplicate sheet marker"]}
            new_labels={0:["Rotated sheet marker"],1:["Shared label"],2:["Shared label"],
                        3:["Repeat marker","Repeat marker"],4:["Duplicate sheet marker"],5:["Duplicate sheet marker"]}
            plain, old, new = d/"plain.pdf", d/"old.pdf", d/"new.pdf"
            add_text(raw_old,plain,old_labels)
            add_notes(plain,old,old_labels)
            # Quarter-turn the original source page after annotations exist.
            rotated=PdfWriter(clone_from=old)
            rotated.pages[0].rotate(90)
            rotated_path=d/"old-rotated.pdf"
            rotated.write(rotated_path)
            old=rotated_path
            add_text(raw_new,new,new_labels)
            original=[x.read_bytes() for x in (old,new)]
            report=d/"report"
            subprocess.run([sys.executable,"examples/pair_receipt.py","run",str(old),str(new),str(report)],cwd=ROOT,check=True,capture_output=True)
            cmd=[sys.executable,"examples/annotation_review.py",str(old),str(new),str(report)]
            out=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(out.returncode,1,out.stderr)
            data=json.loads(out.stdout)
            self.assertEqual(data["status_counts"],{
                "review_candidate":2,"missing_quote":1,"ambiguous_quote":1,
                "page_not_paired":2,"unsupported_annotation":1})
            self.assertEqual([(x["old_page"],x["candidate_page"]) for x in data["annotations"]
                              if x["status"]=="review_candidate"],[(1,3),(3,1)])
            for row in data["annotations"]:
                if row["status"] == "review_candidate":
                    self.assertTrue(row["candidate_rects_pdfium"])
                    self.assertTrue(all(len(rect)==4 for rect in row["candidate_rects_pdfium"]))
            self.assertNotIn("Shared label",out.stdout)
            self.assertNotIn("private note",out.stdout)
            self.assertEqual(original,[x.read_bytes() for x in (old,new)])
            # A stale report must not silently bind to changed document bytes.
            with new.open("ab") as f: f.write(b"\n% test changed bytes\n")
            refused=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(refused.returncode,2)
            self.assertEqual(refused.stdout,"")

if __name__ == "__main__":
    unittest.main()
