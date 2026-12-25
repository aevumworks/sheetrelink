import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from examples.optional_content_review import declarations
from sheetrelink.documents import read_pdf
from sheetrelink.demo import write_set


@unittest.skipUnless(importlib.util.find_spec('pymupdf') and importlib.util.find_spec('pypdf'),
                     'optional PDF layer fixture dependencies')
class OptionalContentReviewTests(unittest.TestCase):
    def test_actual_default_off_layer_can_hide_difference_from_two_renderers(self):
        import pymupdf as fitz
        with TemporaryDirectory() as td:
            root=Path(td)
            paths={}
            pixels={}
            for side,offset in [('old',0),('new',40)]:
                for visible in (False,True):
                    path=root/f'{side}-{visible}.pdf';paths[side,visible]=path
                    with fitz.open() as doc:
                        page=doc.new_page(width=200,height=150)
                        page.draw_rect(fitz.Rect(10,10,190,140),color=(0,0,0),width=2)
                        page.insert_text((20,25),'SHEET A-01')
                        oc=doc.add_ocg('Revision control',on=visible)
                        page.draw_rect(fitz.Rect(30+offset,55,60+offset,80),fill=(1,0,0),color=None,oc=oc)
                        doc.save(path)
                    with fitz.open(path) as doc:
                        self.assertEqual(list(doc.get_ocgs().values())[0]['on'],visible)
                        pixels[side,visible]=doc[0].get_pixmap().samples
                    info=declarations(path)
                    self.assertTrue(info['review_required'])
                    self.assertEqual(info['declared_group_entries'],1)
                    self.assertEqual((info['default_on_entries'],info['default_off_entries']),
                                     (int(visible),int(not visible)))
            before={k:p.read_bytes() for k,p in paths.items()}
            for visible in (False,True):
                a,b=paths['old',visible],paths['new',visible]
                maps_a,views_a=read_pdf(a);maps_b,views_b=read_pdf(b)
                self.assertEqual(np.array_equal(maps_a[0],maps_b[0]),not visible)
                self.assertEqual(np.array_equal(views_a[0],views_b[0]),not visible)
                self.assertEqual(pixels['old',visible]==pixels['new',visible],not visible)
            baseline=root/'plain.pdf';write_set(baseline,[1])
            self.assertFalse(declarations(baseline)['catalog_has_ocproperties'])
            command=[sys.executable,'-m','examples.optional_content_review']
            clean=subprocess.run(command+[str(baseline)],capture_output=True,text=True)
            self.assertEqual(clean.returncode,0,clean.stderr)
            review=subprocess.run(command+[str(paths['old',False]),str(paths['new',False])],capture_output=True,text=True)
            self.assertEqual(review.returncode,1,review.stderr)
            self.assertTrue(all(x['review_required'] for x in json.loads(review.stdout)['documents']))
            malformed=root/'malformed.pdf';malformed.write_bytes(b'not a pdf')
            error=subprocess.run(command+[str(malformed)],capture_output=True,text=True)
            self.assertEqual(error.returncode,2,error.stderr)
            self.assertEqual(before,{k:p.read_bytes() for k,p in paths.items()})
