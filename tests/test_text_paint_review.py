from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.text_paint_review import review, span_modes


class TextPaintReviewTests(unittest.TestCase):
    def test_classification_is_not_visibility(self):
        spans=[{"type":mode,"opacity":opacity,"chars":[(65,)]}
               for mode,opacity in [(0,1),(1,.5),(3,1),(0,0),(0,None),(5,1)]]
        r=span_modes(spans,"A")
        self.assertEqual([r[k] for k in ("exact_span_count","ignored_text","zero_opacity","paint_mode_candidate","unclassified")],[6,1,1,2,2])
        self.assertFalse(r["visibility_certified"])
        self.assertEqual(span_modes(spans,"B")["exact_span_count"],0)
        with self.assertRaises(ValueError):span_modes(spans,"")

    @unittest.skipUnless(find_spec("pymupdf"),"optional PyMuPDF unavailable")
    def test_actual_hidden_and_occluded_text_same_rasters(self):
        import pymupdf
        import pypdfium2 as pdfium
        from reportlab.pdfgen.canvas import Canvas
        with TemporaryDirectory() as tmp:
            root=Path(tmp);previous=None
            for mode in ("base","ignore","occluded"):
                f=root/(mode+".pdf");c=Canvas(str(f),pagesize=(240,160),invariant=1)
                c.rect(160,35,70,25);c.setFont("Helvetica",12);c.drawString(165,40,"S-101")
                if mode=="ignore":
                    t=c.beginText(165,12);t.setFont("Helvetica",9);t.setTextRenderMode(3);t.textOut("S-999");c.drawText(t)
                if mode=="occluded":
                    c.setFont("Helvetica",9);c.drawString(165,12,"S-999");c.setFillColorRGB(1,1,1);c.rect(160,5,70,20,stroke=0,fill=1)
                c.save()
                source=f.read_bytes()
                with pymupdf.open(f) as doc:
                    page=doc[0];mupix=page.get_pixmap().samples
                    self.assertEqual("S-999" in page.get_text(),mode!="base")
                with pdfium.PdfDocument(f) as doc,closing(doc[0]) as page,closing(page.get_textpage()) as tp:
                    self.assertEqual("S-999" in tp.get_text_range(),mode!="base")
                    with closing(page.render(scale=1)) as bitmap:
                        pdpix=bitmap.to_pil().convert("RGB").tobytes()
                if previous is None:previous=(mupix,pdpix)
                else:self.assertEqual((mupix,pdpix),previous)
                self.assertEqual(review(f,1,"S-101")["paint_mode_candidate"],1)
                result=review(f,1,"S-999")
                self.assertEqual(result["ignored_text"],int(mode=="ignore"))
                self.assertEqual(result["paint_mode_candidate"],int(mode=="occluded"))
                self.assertFalse(result["visibility_certified"])
                self.assertEqual(f.read_bytes(),source)


    @unittest.skipUnless(find_spec("pymupdf") and find_spec("pypdf"),"optional PDF native dependencies unavailable")
    def test_actual_font_mapping_changes_extracted_label_not_raster(self):
        import pymupdf
        import pypdfium2 as pdfium
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DecodedStreamObject, NameObject
        from reportlab.pdfgen.canvas import Canvas
        with TemporaryDirectory() as tmp:
            root=Path(tmp);original=root/"original.pdf"
            c=Canvas(str(original),pagesize=(240,160),invariant=1)
            c.setFont("Helvetica",20);c.drawString(55,70,"S-101");c.save()
            source_stream=PdfReader(original).pages[0].get_contents().get_data()
            for variant,values in (("correct",("0053","002D","0031","0030")),
                                   ("different",("0053","002D","0039","0039"))):
                writer=PdfWriter(clone_from=original)
                font=writer.pages[0]["/Resources"]["/Font"]["/F1"].get_object()
                mapping="\n".join(f"<{src}> <{dst}>" for src,dst in zip(("53","2D","31","30"),values))
                cmap=("/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
                      "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def "
                      "/CMapName /Custom def /CMapType 2 def 1 begincodespacerange <00> <FF> "
                      "endcodespacerange 4 beginbfchar\n"+mapping+
                      "\nendbfchar endcmap CMapName currentdict /CMap defineresource pop end end\n")
                stream=DecodedStreamObject();stream.set_data(cmap.encode("ascii"))
                font[NameObject("/ToUnicode")]=writer._add_object(stream)
                writer.write(root/(variant+".pdf"))
            reference=None
            for name,label in (("original","S-101"),("correct","S-101"),("different","S-999")):
                file=root/(name+".pdf");raw=file.read_bytes()
                page=PdfReader(file).pages[0]
                self.assertEqual(page.get_contents().get_data(),source_stream)
                self.assertEqual(page.extract_text().strip(),label)
                with pymupdf.open(file) as doc:
                    mpage=doc[0];mu=mpage.get_pixmap().samples
                    self.assertEqual(mpage.get_text().strip(),label)
                with pdfium.PdfDocument(file) as doc,closing(doc[0]) as page,closing(page.get_textpage()) as tp:
                    self.assertEqual(tp.get_text_range().strip(),label)
                    with closing(page.render(scale=1)) as bitmap:
                        pd=bitmap.to_pil().convert("RGB").tobytes()
                if reference is None:reference=(mu,pd)
                else:self.assertEqual((mu,pd),reference)
                positive=review(file,1,label)
                self.assertEqual(positive["paint_mode_candidate"],1)
                self.assertFalse(positive["visibility_certified"])
                other="S-101" if label=="S-999" else "S-999"
                self.assertEqual(review(file,1,other)["exact_span_count"],0)
                self.assertEqual(file.read_bytes(),raw)
