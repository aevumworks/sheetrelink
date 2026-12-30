import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from examples.pdf_merge_label_review import review

@unittest.skipUnless(importlib.util.find_spec('pypdf') and importlib.util.find_spec('pymupdf'),'optional PDF readers')
class MergeLabels(unittest.TestCase):
    def test_native_merge_and_append(self):
        from pypdf import PdfWriter
        from pypdf.constants import PageLabelStyle as S
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for label,style in [('A',S.LOWERCASE_ROMAN),('B',S.DECIMAL)]:
                base=root/(label+'-base.pdf');out=root/(label+'.pdf')
                with pymupdf.open() as doc:
                    for i in range(3):doc.new_page(width=144,height=144).insert_text((20,40),f'{label} page {i+1}')
                    doc.save(base)
                w=PdfWriter(clone_from=base);w.set_page_label(0,2,style=style,prefix=label+'-',start=2);w.write(out)
            sources=[root/'A.pdf',root/'B.pdf'];plan=[{'id':x.stem,'path':x.name,'sha256':hashlib.sha256(x.read_bytes()).hexdigest()} for x in sources]
            p=root/'plan.json';p.write_text(json.dumps(plan));pin=hashlib.sha256(p.read_bytes()).hexdigest();saved={x:x.read_bytes() for x in sources+[p]}
            for engine in ('append','merge'):
                rendered=[]
                for variant,rc in [('default',1),('restored',0),('wrong_start',1),('static_labels',0)]:
                    w=PdfWriter();w.append(sources[0])
                    if engine=='append':w.append(sources[1])
                    else:w.merge(3,sources[1])
                    if variant in ('restored','wrong_start'):
                        w.set_page_label(0,2,style=S.LOWERCASE_ROMAN,prefix='A-',start=2);w.set_page_label(3,5,style=S.DECIMAL,prefix='B-',start=2 if variant=='restored' else 3)
                    if variant=='static_labels':
                        for i,l in enumerate(['A-ii','A-iii','A-iv','B-2','B-3','B-4']):w.set_page_label(i,i,prefix=l)
                    f=root/(engine+variant+'.pdf');w.write(f);before=f.read_bytes()
                    with pymupdf.open(f) as doc:rendered.append([pg.get_pixmap().samples for pg in doc])
                    r=review(plan,root,f);self.assertEqual(r['matches'],rc==0)
                    self.assertEqual(len(r['changed_pages']),6 if variant=='default' else 3 if variant=='wrong_start' else 0)
                    run=subprocess.run([sys.executable,'-m','examples.pdf_merge_label_review',str(p),str(root),str(f),'--require-manifest-sha256',pin],capture_output=True,text=True);self.assertEqual(run.returncode,rc,run.stderr);self.assertEqual(json.loads(run.stdout),r)
                    self.assertEqual(f.read_bytes(),before)
                self.assertTrue(all(r==rendered[0] for r in rendered))
            self.assertEqual(saved,{x:x.read_bytes() for x in saved})
            with self.assertRaises(ValueError):review([dict(plan[0],sha256='0'*64)],root,f)
