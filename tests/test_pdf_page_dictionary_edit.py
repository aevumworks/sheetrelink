import hashlib,importlib.util,unittest
HAVE=all(importlib.util.find_spec(x) for x in ('pymupdf','pypdf'))

@unittest.skipUnless(HAVE,'requires both native and independent PDF reader')
class PageDictionaryEdit(unittest.TestCase):
    def test_shared_object_and_collateral(self):
        import pymupdf as fitz
        from examples.pdf_page_dictionary_edit import review
        with fitz.open() as d:
            d.new_page();d.new_page();child=d.get_new_xref();d.update_object(child,'<< /Choice (first) /Keep (same) >>')
            for page in d:d.xref_set_key(page.xref,'Example',f'{child} 0 R')
            raw=d.tobytes()
        pin=hashlib.sha256(raw).hexdigest()
        def check(out):return review(raw,out,pin,'/Example','/Choice',0,'second')
        with fitz.open(stream=raw,filetype='pdf') as d:
            d.xref_set_key(child,'Choice','(second)');r=check(d.tobytes());self.assertFalse(r['matched']);self.assertEqual(r['different_pages'],[1]);self.assertEqual(r['different_alias_pages'],[0,1])
        with fitz.open(stream=raw,filetype='pdf') as d:
            copy=d.get_new_xref();d.update_object(copy,d.xref_object(child));d.xref_set_key(d[0].xref,'Example',f'{copy} 0 R');d.xref_set_key(copy,'Choice','(second)');self.assertTrue(check(d.tobytes())['matched'])
            d.xref_set_key(copy,'Keep','(changed)');self.assertFalse(check(d.tobytes())['matched'])
        with self.assertRaises(ValueError):review(raw,raw,'0'*64,'/Example','/Choice',0,'second')
    def test_noop_and_missing_field_rejected(self):
        import pymupdf as fitz
        from examples.pdf_page_dictionary_edit import review
        with fitz.open() as d:
            p=d.new_page();d.xref_set_key(p.xref,'Example','<< /Choice (first) >>');raw=d.tobytes()
        pin=hashlib.sha256(raw).hexdigest()
        with self.assertRaises(ValueError):review(raw,raw,pin,'/Example','/Choice',0,'first')
        with self.assertRaises(ValueError):review(raw,raw,pin,'/Example','/Unknown',0,'second')
