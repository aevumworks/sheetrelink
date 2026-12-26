import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.pdf_annotation_print_review import compare,render


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional native fixture dependencies")
class PDFAnnotationPrintTests(unittest.TestCase):
    def test_native_flag_only_changes_screen_and_printing_rasters_independently(self):
        import pymupdf
        from pypdf import PdfReader
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            paths={}
            for flags in (0,4,32,36):
                path=root/f"flag-{flags}.pdf"
                with pymupdf.open() as doc:
                    page=doc.new_page(width=100,height=100)
                    page.insert_text((10,20),"Page")
                    annot=page.add_rect_annot(pymupdf.Rect(30,35,70,65))
                    annot.set_colors(stroke=(1,0,0),fill=(1,0,0))
                    annot.update()
                    annot.set_flags(flags)
                    doc.save(path)
                paths[flags]=path
                p=PdfReader(path).pages[0]
                self.assertEqual(p["/Annots"][0].get_object()["/F"],flags)
            contents=[PdfReader(path).pages[0].get_contents().get_data() for path in paths.values()]
            self.assertTrue(all(c==contents[0] for c in contents))
            original={flag:p.read_bytes() for flag,p in paths.items()}
            expected={0:(True,False),4:(True,True),32:(False,False),36:(False,True)}
            for flag,path in paths.items():
                modes=render(path,1)
                self.assertEqual(tuple(modes["screen_base"][50,50]),(255,255,255))
                self.assertEqual(tuple(modes["printing_base"][50,50]),(255,255,255))
                actual=tuple(tuple(modes[k][50,50])==(255,0,0) for k in ("screen","printing"))
                self.assertEqual(actual,expected[flag])
            for a,b,screen,printing in ((0,4,True,False),(32,36,True,False),(4,36,False,True)):
                for scope,code in (("screen",int(not screen)),("printing",int(not printing)),("both",1)):
                    result=compare(paths[a],paths[b],1,1,scope)
                    self.assertEqual(result["modes"]["screen"]["matches"],screen)
                    self.assertEqual(result["modes"]["printing"]["matches"],printing)
                    self.assertTrue(result["modes"]["screen_base"]["matches"])
                    self.assertTrue(result["modes"]["printing_base"]["matches"])
                    self.assertEqual(result["matches"],code==0)
            cli=subprocess.run([sys.executable,"-m","examples.pdf_annotation_print_review",
                                str(paths[0]),str(paths[4]),"--reference-page","1",
                                "--delivered-page","1","--scope","both"],capture_output=True,text=True)
            self.assertEqual(cli.returncode,1,cli.stderr)
            self.assertFalse(json.loads(cli.stdout)["matches"])
            self.assertEqual({flag:p.read_bytes() for flag,p in paths.items()},original)
