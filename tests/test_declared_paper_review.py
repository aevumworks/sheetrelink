import importlib.util
from pathlib import Path
import tempfile
import unittest
from examples.declared_paper_review import compare, sizes

PAIR={'before':[{'page':1,'state':'paired','partner':1}], 'after':[{'page':1,'state':'paired','partner':1}]}


class DeclaredPaperReviewTests(unittest.TestCase):
    def test_reciprocal_and_unavailable(self):
        self.assertEqual(compare(PAIR, [None], [(1,2)])['pairs'][0]['status'], 'unavailable')
        with self.assertRaises(ValueError):
            compare({'before':PAIR['before'],'after':[{'page':1,'state':'review'}]}, [(1,2)],[(1,2)])

    @unittest.skipUnless(importlib.util.find_spec('pypdf'), 'optional pypdf dependency')
    def test_real_pdf_userunit(self):
        import pypdf
        from pypdf.generic import NameObject, NumberObject
        from reportlab.pdfgen.canvas import Canvas
        from sheetrelink.documents import read_pdf
        from sheetrelink.model import match
        from examples.page_geometry_review import review, page_sizes
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'a.pdf'; b=Path(tmp)/'b.pdf'
            c=Canvas(str(a), pagesize=(600,360), pdfVersion=(1,6))
            c.rect(40,40,190,240); c.line(90,60,400,300); c.drawString(400,90,'FICTIONAL SHEET 1'); c.showPage(); c.save()
            x,_=read_pdf(a)
            for unit in (1,2,3):
                with self.subTest(unit=unit):
                    w=pypdf.PdfWriter(clone_from=a); w.pdf_header='%PDF-1.6'
                    w.pages[0][NameObject('/UserUnit')]=NumberObject(unit); w.write(b)
                    original=(a.read_bytes(),b.read_bytes())
                    y,_=read_pdf(b); self.assertTrue(np.array_equal(x[0],y[0]))
                    r=match(x,y); self.assertEqual(r['before'][0]['state'],'paired')
                    self.assertEqual(review(r,page_sizes(a),page_sizes(b))['warning_count'],0)
                    result=compare(r,sizes(a),sizes(b))
                    self.assertEqual(result['review_count'],int(unit!=1))
                    self.assertEqual(result['pairs'][0]['after_declared_pt'],[str(360*unit),str(600*unit)])
                    self.assertEqual((a.read_bytes(),b.read_bytes()),original)
