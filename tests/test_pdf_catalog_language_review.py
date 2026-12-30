import hashlib,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,TextStringObject
from reportlab.pdfgen.canvas import Canvas
from examples.pdf_catalog_language_review import compare

class CatalogLanguage(unittest.TestCase):
 def test_literal_declaration_and_cli(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);a=root/'a.pdf';b=root/'b.pdf';buf=io.BytesIO();c=Canvas(buf);c.drawString(20,80,'Hello');c.save();raw=buf.getvalue()
   def save(path,lang):
    w=PdfWriter(clone_from=PdfReader(io.BytesIO(raw)))
    if lang is not None:w.root_object[NameObject('/Lang')]=lang
    w.write(path)
   save(a,TextStringObject('en-US'));original=a.read_bytes();pin=hashlib.sha256(original).hexdigest();args=[sys.executable,'-B','-m','examples.pdf_catalog_language_review',str(a),str(b),'--require-approved-sha256',pin]
   for v,status,code in ((TextStringObject('EN-us'),'same',0),(TextStringObject('fr-FR'),'changed',1),(None,'missing',1)):
    save(b,v);r=compare(a,b,pin);self.assertEqual(r['status'],status);self.assertEqual(subprocess.run(args,capture_output=True).returncode,code);self.assertFalse(r['accessibility_checked'])
   save(b,NameObject('/en'));self.assertEqual(subprocess.run(args,capture_output=True).returncode,2);self.assertEqual(a.read_bytes(),original)
   with self.assertRaises(ValueError):compare(a,b,'0'*64)
if __name__=='__main__':unittest.main()
