import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from examples.internal_link_review import compare
from sheetrelink.documents import read_pdf


@unittest.skipUnless(importlib.util.find_spec('pymupdf') and importlib.util.find_spec('pypdf'),
                     'optional native PDF link fixture dependencies')
class InternalLinkReviewTests(unittest.TestCase):
    def test_same_render_different_explicit_internal_destination(self):
        import pymupdf
        with TemporaryDirectory() as folder:
            root=Path(folder)
            cases=[('approved',1),('changed',2),('missing',None),('unsupported','uri')]
            paths={name:root/(name+'.pdf') for name,_ in cases}
            for name,target in cases:
                with pymupdf.open() as doc:
                    for label in ('INDEX','SHEET A','SHEET B'):
                        doc.new_page(width=240,height=150).insert_text((20,30),label)
                    pg=doc[0];rect=pymupdf.Rect(20,10,100,40)
                    if target=='uri':
                        pg.insert_link({'kind':pymupdf.LINK_URI,'from':rect,'uri':'https://example.invalid/'})
                    elif target is not None:
                        pg.insert_link({'kind':pymupdf.LINK_GOTO,'from':rect,'page':target,'to':pymupdf.Point(0,0)})
                    doc.save(paths[name])
            snapshot={n:p.read_bytes() for n,p in paths.items()}
            am,av=read_pdf(paths['approved'])
            for name,target in cases:
                m,v=read_pdf(paths[name])
                self.assertEqual(len(m),len(am))
                self.assertTrue(all(np.array_equal(x,y) for x,y in zip(am,m)))
                self.assertTrue(all(np.array_equal(x,y) for x,y in zip(av,v)))
                with pymupdf.open(paths[name]) as doc, pymupdf.open(paths['approved']) as ref:
                    self.assertTrue(all(a.get_pixmap().samples==b.get_pixmap().samples for a,b in zip(doc,ref)))
                    if isinstance(target,int): self.assertEqual(doc[0].get_links()[0]['page'],target)
                    if target is None: self.assertEqual(doc[0].get_links(),[])
                proc=subprocess.run([sys.executable,'-m','examples.internal_link_review',str(paths['approved']),str(paths[name]),
                                     '--source-page','1'],capture_output=True,text=True)
                self.assertEqual(proc.returncode,0 if name=='approved' else 2 if name=='unsupported' else 1,proc.stderr)
                if name!='unsupported':
                    result=json.loads(proc.stdout)
                    self.assertEqual(result,compare(paths['approved'],paths[name],1))
                    self.assertEqual(result['links'][0]['before_target_page'],2)
                    self.assertEqual(result['links'][0]['after_target_page'],None if target is None else target+1)
                self.assertNotIn('example.invalid',proc.stdout+proc.stderr)
            self.assertEqual(snapshot,{n:p.read_bytes() for n,p in paths.items()})
            with self.assertRaises(ValueError): compare(paths['approved'],paths['changed'],2)
