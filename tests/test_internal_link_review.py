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

    def test_native_same_target_page_different_destination_view(self):
        import pymupdf
        from pypdf import PdfReader
        from pypdf.generic import NameObject, NullObject, NumberObject
        from examples.internal_link_review import view_signature
        self.assertEqual(view_signature([None,NameObject("/XYZ"),NullObject(),
                                         NumberObject(0),NullObject()]),
                         {"mode":"/XYZ","parameters":[None,0.0,None]})
        for bad in ([None,NameObject("/NoSuchMode")],
                    [None,NameObject("/XYZ"),NumberObject(1)],
                    [None,NameObject("/FitR"),NullObject(),NumberObject(0),NumberObject(1),NumberObject(1)]):
            with self.assertRaises(ValueError):view_signature(bad)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            cases=[("approved",(10,20),1.5),("position",(30,40),1.5),
                   ("zoom",(10,20),2)]
            paths={}
            for name,point,zoom in cases:
                path=paths[name]=root/(name+".pdf")
                with pymupdf.open() as doc:
                    for label in ("INDEX","DETAIL"):
                        doc.new_page(width=240,height=150).insert_text((20,30),label)
                    doc[0].insert_link({"kind":pymupdf.LINK_GOTO,
                                       "from":pymupdf.Rect(20,10,100,40),"page":1,
                                       "to":pymupdf.Point(*point),"zoom":zoom})
                    doc.save(path)
                reader=PdfReader(path)
                dest=reader.pages[0]["/Annots"][0].get_object()["/A"]["/D"]
                self.assertEqual([str(dest[1]),*[float(x) for x in dest[2:]]],
                                 ["/XYZ",float(point[0]),150-point[1],zoom])
                with pymupdf.open(path) as doc, pymupdf.open(paths["approved"]) as approved:
                    self.assertTrue(all(a.get_pixmap().samples==b.get_pixmap().samples
                                        for a,b in zip(approved,doc)))
                    actual=doc[0].get_links()[0]
                    self.assertEqual(actual["page"],1)
                    self.assertEqual(tuple(actual["to"]),point)
                self.assertTrue(compare(paths["approved"],path,1)["matches"])
                proc=subprocess.run([sys.executable,"-m","examples.internal_link_review",
                                     str(paths["approved"]),str(path),"--source-page","1","--compare-view"],
                                    capture_output=True,text=True)
                self.assertEqual(proc.returncode,int(name!="approved"),proc.stderr)
                row=json.loads(proc.stdout)["links"][0]
                self.assertEqual(row["after_view"]["parameters"],[float(point[0]),150-point[1],zoom])
                self.assertEqual(row["status"],"same" if name=="approved" else "changed_destination_view")

    def test_native_reordered_pages_use_independently_approved_mapping(self):
        import pymupdf
        with TemporaryDirectory() as folder:
            root=Path(folder);approved=root/'approved.pdf';correct=root/'correct.pdf';wrong=root/'wrong.pdf'
            # Independently authored identities: original INDEX/A/B, delivered B/INDEX/A.
            mapping=[2,3,1]
            for path,labels,source,target in (
                (approved,['INDEX','SHEET A','SHEET B'],0,1),
                (correct,['SHEET B','INDEX','SHEET A'],1,2),
                (wrong,['SHEET B','INDEX','SHEET A'],1,1),
            ):
                with pymupdf.open() as doc:
                    for label in labels:doc.new_page(width=240,height=150).insert_text((20,30),label)
                    doc[source].insert_link({'kind':pymupdf.LINK_GOTO,'from':pymupdf.Rect(20,10,100,40),
                                             'page':target,'to':pymupdf.Point(0,0)})
                    doc.save(path)
            plan=root/'map.json';plan.write_text(json.dumps(mapping),encoding='utf-8')
            snapshot={p:p.read_bytes() for p in (approved,correct,wrong,plan)}
            am,av=read_pdf(approved)
            for path,code,target in [(correct,0,3),(wrong,1,2)]:
                m,v=read_pdf(path)
                self.assertTrue(all(np.array_equal(am[i],m[j-1]) and np.array_equal(av[i],v[j-1])
                                    for i,j in enumerate(mapping)))
                with pymupdf.open(path) as doc:
                    self.assertEqual(doc[1].get_links()[0]['page']+1,target)
                    self.assertEqual(doc[target-1].get_text().strip(),'SHEET A' if code==0 else 'INDEX')
                run=subprocess.run([sys.executable,'-m','examples.internal_link_review',str(approved),str(path),
                                    '--source-page','1','--page-map',str(plan)],capture_output=True,text=True)
                self.assertEqual(run.returncode,code,run.stderr)
                received=json.loads(run.stdout)
                self.assertEqual(received,compare(approved,path,1,mapping))
                self.assertEqual(received['after_source_page'],2)
                self.assertEqual(received['links'][0]['expected_after_target_page'],3)
                self.assertEqual(received['links'][0]['after_target_page'],target)
            self.assertFalse(compare(approved,correct,1)['matches'])
            for bad in ([1,1,2],[1,2],[True,2,3],[1,2,4]):
                with self.assertRaises(ValueError):compare(approved,correct,1,bad)
            self.assertEqual(snapshot,{p:p.read_bytes() for p in snapshot})
